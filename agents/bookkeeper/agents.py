from langgraph.graph import StateGraph, END
import sys
import os
from datetime import datetime, date
from zoneinfo import ZoneInfo

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from utils.llm_factory import get_llm
from agents.bookkeeper.prompts import EXPENSE_SYSTEM_PROMPT, INCOME_SYSTEM_PROMPT
from agents.bookkeeper.schema import ExpenseEntry, IncomeEntry, AgentState
from utils.database import users, income_txn, expense_txn

from agents.engine.agent import budget_graph
from agents.foundation.agent import build_budget_behavior_graph
from agents.engine.helpers import (
    get_user_financials,
    normalize_transactions,
    get_user_monthly_income,
)
from agents.engine.onboard_user import get_allocated_budget
from agents.foundation.helper import create_input_payload


class BookkeeperAgent:
    """
    Class-based wrapper for the Bookkeeper Agent LangGraph workflow.
    """

    def __init__(self):
        self.llm = get_llm("BOOKKEEPER")
        self.foundation_graph = build_budget_behavior_graph()
        self.graph = self._build_graph()

    # -------------------------------------------------
    # 5. GRAPH NODES
    # -------------------------------------------------

    def _transaction_type_node(self, state: AgentState):
        """
        Determines whether the transaction is an EXPENSE or INCOME.

        This routing step prevents schema confusion and improves accuracy.
        """
        prompt = f"""
                    Classify the transaction as:
                    - EXPENSE → money going out
                    - INCOME → money coming in

                    Examples:
                    "Salary credited" → INCOME
                    "Amazon refund received" → INCOME
                    "Paid rent" → EXPENSE
                    "Bought groceries" → EXPENSE

                    USER INPUT:
                    {state["raw_input"]}

                    Return only: EXPENSE or INCOME
                """

        result = self.llm.invoke(prompt).content.strip().upper()
        return {"transaction_type": result}

    def _expense_classifier_node(self, state: AgentState):
        """
        Extracts structured EXPENSE data using ExpenseEntry schema.
        """
        structured_llm = self.llm.with_structured_output(ExpenseEntry)
        reference_date = state.get("date") or date.today().isoformat()

        prompt = f"""{EXPENSE_SYSTEM_PROMPT}

                    Reference Date: {reference_date}

                    USER TRANSACTION:
                    {state["raw_input"]}
                """

        result = structured_llm.invoke(prompt)
        return {"structured_data": result}

    def _income_classifier_node(self, state: AgentState):
        """
        Extracts structured INCOME data using IncomeEntry schema.
        """
        structured_llm = self.llm.with_structured_output(IncomeEntry)
        reference_date = state.get("date") or date.today().isoformat()

        prompt = f"""{INCOME_SYSTEM_PROMPT}

                        Reference Date: {reference_date}

                        USER TRANSACTION:
                        {state["raw_input"]}
                    """

        result = structured_llm.invoke(prompt)
        return {"structured_data": result}

    def _route_transaction(self, state: AgentState):
        """
        Conditional router that sends the flow to the correct classifier node.
        """
        return (
            "income_classifier"
            if state["transaction_type"] == "INCOME"
            else "expense_classifier"
        )

    def _save_json_node(self, state: AgentState):
        """
        Save income / expense transactions using:
        - users
        - income_transactions
        - expense_transactions
        """
        user_id = state["user_id"]
        transaction_type = state["transaction_type"]
        entry = state["structured_data"].model_dump()

        now = datetime.now(ZoneInfo("Asia/Kolkata"))

        # --------------------------------------------------
        # 1️⃣ Ensure user exists (UPSERT)
        # --------------------------------------------------
        users.update_one(
            {"user_id": user_id},
            {
                "$setOnInsert": {
                    "user_id": user_id,
                    "created_at": now,
                },
                "$set": {"updated_at": now},
            },
            upsert=True,
        )

        # --------------------------------------------------
        # 2️⃣ Prepare transaction document
        # --------------------------------------------------
        transaction_doc = {
            "user_id": user_id,  # 🔑 LINK
            **entry,
            "logged_at": now,
            "created_at": now,
        }

        # --------------------------------------------------
        # 3️⃣ Insert into correct collection
        # --------------------------------------------------
        if transaction_type == "INCOME":
            income_txn.insert_one(transaction_doc)
        elif transaction_type == "EXPENSE":
            expense_txn.insert_one(transaction_doc)
        else:
            raise ValueError(f"Unknown transaction_type: {transaction_type}")

        return {"transaction_doc": transaction_doc}

    def _prepare_budget_node(self, state: AgentState):
        """
        Prepares data for the Budget Graph invocation.
        Fetches user financials, income, and normalizes transactions.
        """
        user_id = state["user_id"]
        avg_income = get_user_monthly_income(user_id)
        user_financials = get_user_financials(user_id)
        transactions, _ = normalize_transactions(user_financials)
        suggested_budget = get_allocated_budget(user_id)

        if suggested_budget and "allocated_budget" in suggested_budget:
            suggested_percentage = suggested_budget["allocated_budget"][
                "category_percentage"
            ]
        else:
            # Default fallback if user not onboarded
            suggested_percentage = {
                "Essentials": 50,
                "Discretionary": 30,
                "Savings": 20,
            }

        return {
            "transactions": transactions,
            "average_income": avg_income,
            "suggested_percentage": suggested_percentage,
        }

    def _prepare_foundation_node(self, state: AgentState):
        """
        Prepares data for the Foundation Graph invocation.
        Creates inputs payload including cleaning transactions and fetching report.
        """
        user_id = state["user_id"]
        new_transaction = state["transaction_doc"]

        if new_transaction is None:
            raise ValueError("Transaction document is missing in state.")

        # create_input_payload returns a dict containing all necessary keys for Foundation Graph
        payload = create_input_payload(user_id, new_transaction)
        return payload

    # -------------------------------------------------
    # 6. LANGGRAPH DEFINITION
    # -------------------------------------------------
    def _build_graph(self):
        workflow = StateGraph(AgentState)

        # Node registration
        workflow.add_node("txn_type", self._transaction_type_node)
        workflow.add_node("expense_classifier", self._expense_classifier_node)
        workflow.add_node("income_classifier", self._income_classifier_node)
        workflow.add_node("saver", self._save_json_node)
        workflow.add_node("prepare_budget", self._prepare_budget_node)
        workflow.add_node("budget_graph", budget_graph)
        workflow.add_node("prepare_foundation", self._prepare_foundation_node)
        workflow.add_node("foundation_graph", self.foundation_graph)

        # Entry point
        workflow.set_entry_point("txn_type")

        # Conditional routing
        workflow.add_conditional_edges(
            "txn_type",
            self._route_transaction,
            {
                "expense_classifier": "expense_classifier",
                "income_classifier": "income_classifier",
            },
        )

        # Terminal flow
        workflow.add_edge("expense_classifier", "saver")
        workflow.add_edge("income_classifier", "saver")

        # Orchestration flow: Saver -> Budget -> Foundation
        workflow.add_edge("saver", "prepare_budget")
        workflow.add_edge("prepare_budget", "budget_graph")
        workflow.add_edge("budget_graph", "prepare_foundation")
        workflow.add_edge("prepare_foundation", "foundation_graph")
        workflow.add_edge("foundation_graph", END)

        # Compile executable agent
        return workflow.compile()


# -------------------------------------------------
# BACKWARD COMPATIBILITY
# -------------------------------------------------
_engine = BookkeeperAgent()
bookkeeper_agent = _engine.graph
