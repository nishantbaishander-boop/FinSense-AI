"""
Budget Allocation & Behavior Analysis System using LangGraph

Features:
1. One-time onboarding to generate suggested budget allocation using LLM
2. Rule-based fallback for financial goals
3. Persistent suggested budget stored per user (JSON)
4. Runtime budget analysis reads suggested budget from JSON
5. Income-aware dynamic allocation
6. Pydantic-validated outputs (JSON safe)
"""

from typing import Dict, List, Any
import os
import sys

from langgraph.graph import StateGraph, END
from datetime import datetime
from dataclasses import asdict

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from agents.engine.schemas import (
    BudgetResult,
    Transaction,
    BudgetInsight,
)
from agents.engine.helpers import (
    get_user_financials,
    normalize_transactions,
    get_user_monthly_income,
)
from agents.engine.onboard_user import get_allocated_budget
from utils.database import monthly_budget_report


# -------------------------------------------------------------------
# LangGraph State
# -------------------------------------------------------------------


class BudgetState(dict):
    """
    Mutable LangGraph state.
    """

    pass


# -------------------------------------------------------------------
# Engine Agent Class
# -------------------------------------------------------------------


class EngineAgent:
    """
    Class-based wrapper for the Engine Agent LangGraph workflow.
    """

    def __init__(self):
        self.graph = self._build_graph()

    def _initialize_state(self, state: BudgetState) -> BudgetState:
        state.setdefault("bucket_spend", {})
        state.setdefault("total_expense", 0.0)
        state.setdefault("actual_percentage", {})
        state.setdefault("bucket_capacity", {})
        state.setdefault("insights", [])
        return state

    def _process_transactions(self, state: BudgetState) -> BudgetState:
        if "transactions" not in state:
            print("ERROR: 'transactions' key missing in state!")
            return state

        for txn in state["transactions"]:
            if txn.type == "debit":
                bucket = txn.broader_category

                if bucket not in state["bucket_spend"]:
                    state["bucket_spend"][bucket] = 0.0

                state["bucket_spend"][bucket] += txn.amount
                state["total_expense"] += txn.amount
        return state

    def _calculate_actual_percentages(self, state: BudgetState) -> BudgetState:
        total = state.get("average_income", 0.0) or 1
        state["actual_percentage"] = {
            k: round((v / total) * 100, 2)
            for k, v in state.get("bucket_spend", {}).items()
        }
        return state

    def _allocate_income(self, state: BudgetState) -> BudgetState:
        income = state["average_income"]
        for bucket, pct in state["suggested_percentage"].items():
            state["bucket_capacity"][bucket] = income * (pct / 100)
        return state

    def _generate_insights(self, state: BudgetState) -> BudgetState:
        for bucket in state["suggested_percentage"]:
            actual = state["actual_percentage"].get(bucket, 0)
            suggested = state["suggested_percentage"][bucket]

            if actual > suggested + 3:
                status = "Overspending"
            elif actual < suggested - 3:
                status = "Underutilized"
            else:
                status = "On Track"  # TODO: Need to review this

            state["insights"].append(
                BudgetInsight(
                    bucket=bucket,
                    suggested_pct=suggested,
                    actual_pct=actual,
                    spent=state.get("bucket_spend", {}).get(bucket, 0.0),
                    capacity=state["bucket_capacity"][bucket],
                    status=status,
                )
            )

        return state

    def _save_insights_database(self, state: BudgetState) -> BudgetState:
        """
        Save budget insights into MongoDB (monthly_budget_insights DB)
        One document per user per month.
        """
        user_id = state["user_id"]
        now = datetime.utcnow()
        month_key = now.strftime("%Y-%m")

        serialized_insights: List[Dict[str, Any]] = []

        for insight in state.get("insights", []):
            if hasattr(insight, "model_dump"):
                serialized_insights.append(insight.model_dump())
            else:
                serialized_insights.append(asdict(insight))

        document = {
            "user_id": user_id,
            "month": month_key,
            "generated_at": now,
            "total_expense": state["total_expense"],
            "bucket_spend": state["bucket_spend"],
            "actual_percentage": state["actual_percentage"],
            "insights": serialized_insights,
        }

        monthly_budget_report.update_one(
            {"user_id": user_id, "month": month_key},
            {"$set": document},
            upsert=True,
        )

        return state

    def _build_graph(self):
        graph = StateGraph(dict)

        graph.add_node("init", self._initialize_state)
        graph.add_node("process_txn", self._process_transactions)
        graph.add_node("actual_pct", self._calculate_actual_percentages)
        graph.add_node("allocate", self._allocate_income)
        graph.add_node("insights", self._generate_insights)
        graph.add_node("save_insights", self._save_insights_database)

        graph.set_entry_point("init")
        graph.add_edge("init", "process_txn")
        graph.add_edge("process_txn", "actual_pct")
        graph.add_edge("actual_pct", "allocate")
        graph.add_edge("allocate", "insights")
        graph.add_edge("insights", "save_insights")
        graph.add_edge("save_insights", END)

        return graph.compile()


# -------------------------------------------------------------------
# Backward Compatibility
# -------------------------------------------------------------------

_engine = EngineAgent()
budget_graph = _engine.graph


def run_budget_analysis(
    user_id: str,
    transactions: List[Transaction],
    average_income: float,
    suggested_budget: Dict[str, Any],
) -> BudgetResult:
    result_state = _engine.graph.invoke(
        {
            "user_id": user_id,
            "transactions": transactions,
            "average_income": average_income,
            "suggested_percentage": suggested_budget["allocated_budget"][
                "category_percentage"
            ],
        }
    )

    return BudgetResult(
        user_id=user_id,
        total_expense=result_state["total_expense"],
        bucket_spend=result_state["bucket_spend"],
        actual_percentage=result_state["actual_percentage"],
        insights=result_state["insights"],
    )


def run_user_budget_pipeline(user_id: str):
    """
    End-to-end budget pipeline:
    - Normalize transactions
    - Generate suggested budget (one-time onboarding)
    - Save suggested budget
    - Run runtime budget analysis
    """
    avg_income = get_user_monthly_income(user_id)
    user_financials = get_user_financials(user_id)
    transactions, _ = normalize_transactions(user_financials)
    suggested_budget = get_allocated_budget(user_id)

    result = run_budget_analysis(
        user_id=user_id,
        transactions=transactions,
        average_income=avg_income,
        suggested_budget=suggested_budget,
    )

    return result
