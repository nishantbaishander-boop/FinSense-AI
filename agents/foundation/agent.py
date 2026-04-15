"""
Memory-Aware Budget Behavior Analysis using LangGraph
----------------------------------------------------

Enhancement Added:
- Tracks actual vs suggested budget allocation
- Detects allocation red flags (e.g. under-saving)
- Detects deterministic habit reinforcement in real time
- Uses LLM with Pydantic schemas for behavioral explanation
- Maintains persistent habit memory across runs
- Provides immediate user nudges + structured LLM insights
- Designed for real-world fintech / personal finance apps.
- Flags ONLY non-essential categories
- Checks monthly frequency (more than 2 times/month)
- Logs total money spent in that category in that month
- Updates user_memory accordingly
"""

from collections import defaultdict
from datetime import datetime
import json
import os
import sys

from pydantic import ValidationError
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, HumanMessage

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from utils.database import user_memory, nudges, recommendations, memory_updates
from utils.llm_factory import get_llm
from agents.foundation.helper import create_input_payload
from agents.foundation.schemas import HabitLLMOutput, BudgetState
from agents.foundation.prompts import MEMORY_ANALYSIS_PROMPT


# =====================================================
# 1. CONSTANTS & BUCKET SEMANTICS
# =====================================================

GREEN_UNDERUTIL_BUCKETS = {
    "Essentials",
    "Discretionary",
    "Work & Growth",
}

RED_UNDERUTIL_BUCKETS = {
    "Financial Goals",
    "Goal Based Savings",
    "Savings",
    "Debt Repayment",
}

THRESHOLD = 3.0  # % deviation tolerance


# =====================================================
# 2. CATEGORY RULES (UNNECESSARY CATEGORIES)
# =====================================================

NON_ESSENTIAL_CATEGORIES = {
    "Dining & Socializing",
    "Entertainment & Subscriptions",
    "Travel & Leisure",
    "Shopping & Impulse",
}

ESSENTIAL_CATEGORIES = {
    "Housing & Utilities",
    "Household & Groceries",
    "Health & Wellness",
    "Commute & Transportation",
    "Professional Growth",
    "SaaS & Digital Infrastructure",
    "Tax-Deductible Business",
    "Debt Repayment",
    "EMI & Installments",
    "Insurance Premiums",
    "Goal-Based Savings",
    "Investments & Long-Term Savings",
    "Emergency Fund",
    "Gifts & Charity",
    "Other",
}


# =====================================================
# 3. FOUNDATION AGENT CLASS
# =====================================================


class FoundationAgent:
    """
    Class-based wrapper for the Foundation Agent LangGraph workflow.
    """

    def __init__(self):
        self.llm = get_llm("FOUNDATION")
        self.graph = self._build_budget_behavior_graph()

    def _allocation_diff_node(self, state: BudgetState) -> BudgetState:
        """
        Computes actual vs suggested allocation gaps
        using provided insight status.
        """
        diff = {}
        flags = {}

        for item in state["allocation_insights"]["insights"]:
            bucket = item["bucket"]
            actual = item["actual_percentage"]
            suggested = item["suggested_percentage"]
            status = item["status"]

            gap = round(actual - suggested, 2)

            diff[bucket] = gap
            flags[bucket] = {
                "status": status,
                "gap": gap,
                "severity": (
                    "high"
                    if abs(gap) > 2 * THRESHOLD
                    else "medium"
                    if abs(gap) > THRESHOLD
                    else "low"
                ),
            }

        state["diff_percentage"] = diff
        state["allocation_flags"] = flags
        return state

    def _allocation_health_node(self, state: BudgetState) -> BudgetState:
        """
        Detects allocation red/green flags and
        generates deterministic nudges.
        """
        nudges = []
        overspent = []

        for bucket, meta in state["allocation_flags"].items():
            status = meta["status"]
            gap = meta["gap"]

            if status == "Overspending" and gap > THRESHOLD:
                overspent.append(bucket)

            if status == "Underutilized":
                if bucket in RED_UNDERUTIL_BUCKETS:
                    nudges.append(
                        {
                            "type": "RED_FLAG",
                            "bucket": bucket,
                            "message": (
                                f"You are under-allocating to {bucket}. "
                                "This weakens long-term financial security. "
                                "Consider automating contributions."
                            ),
                        }
                    )
                elif bucket in GREEN_UNDERUTIL_BUCKETS:
                    nudges.append(
                        {
                            "type": "GREEN_FLAG",
                            "bucket": bucket,
                            "message": (
                                f"Spending in {bucket} is well controlled. "
                                "Good discipline 👍"
                            ),
                        }
                    )

        state["overspent_categories"] = overspent
        state["nudges"] = nudges
        return state

    @staticmethod
    def _habit_signature(txn: dict) -> str:
        """
        Generates deterministic habit signature
        for cross-run memory tracking.
        """
        category = txn.get("category", "unknown")
        sub = txn.get("sub_category", "general")
        return f"{category}::{sub}"

    @staticmethod
    def _extract_month_key(txn: dict) -> str:
        """
        Returns YYYY-MM string from txn["date"].
        If date not found, fallback to current month.
        """
        date_str = txn.get("date")
        if not date_str:
            return datetime.now().strftime("%Y-%m")

        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            return dt.strftime("%Y-%m")
        except Exception:
            return datetime.now().strftime("%Y-%m")

    def _monthly_category_pattern_node(self, state: BudgetState) -> BudgetState:
        """
        Detects if user is spending frequently in a category.

        Rules:
        - If NON-essential category AND txn count > 2 in month → RED_FLAG
        - If ESSENTIAL category AND txn count > 2 in month → NUDGE (soft warning)

        Also logs:
        - total money spent in that category in that month
        """

        new_txn = state.get("new_transaction", {})
        category = new_txn.get("category", "unknown")

        current_month = self._extract_month_key(new_txn)

        # Count monthly frequency + total spend
        count = 0
        total_spend = 0.0

        for txn in state.get("transactions", []):
            if (
                txn.get("category") == category
                and self._extract_month_key(txn) == current_month
            ):
                count += 1
                total_spend += float(txn.get("amount", 0))

        # Include new txn
        count += 1
        total_spend += float(new_txn.get("amount", 0))

        # Trigger only if more than 2 transactions in same month
        if count <= 2:
            return state

        # -------------------------------
        # NON-ESSENTIAL CATEGORY → RED FLAG
        # -------------------------------
        if category in NON_ESSENTIAL_CATEGORIES:
            state.setdefault("nudges", []).append(
                {
                    "type": "RED_FLAG",
                    "bucket": "Discretionary",
                    "message": (
                        f"High frequency spending detected in '{category}' this month. "
                        f"You have spent ₹{round(total_spend, 2)} across {count} transactions."
                    ),
                }
            )

            signature = f"{category}::MONTHLY_FREQUENCY::{current_month}"

            state.setdefault("memory_updates", []).append(
                {
                    "category": category,
                    "habit": signature,
                    "occurrences": count,
                    "severity": "high" if count >= 5 else "medium",
                    "last_seen": datetime.now().isoformat(),
                    "monthly_spend": round(total_spend, 2),
                }
            )

            state.setdefault("recommendations", {})[category] = (
                f"You are spending frequently in '{category}' this month "
                f"({count} transactions, total ₹{round(total_spend, 2)}). "
                "Try setting a monthly cap to avoid overspending."
            )

        # -------------------------------
        # ESSENTIAL CATEGORY → SOFT NUDGE
        # -------------------------------
        elif category in ESSENTIAL_CATEGORIES:
            state.setdefault("nudges", []).append(
                {
                    "type": "NUDGE",
                    "bucket": "Essentials",
                    "message": (
                        f"You have made {count} transactions in '{category}' this month "
                        f"and spent ₹{round(total_spend, 2)}. "
                        "Just ensure it stays within your essential budget plan."
                    ),
                }
            )

            signature = f"{category}::MONTHLY_TRACK::{current_month}"

            state.setdefault("memory_updates", []).append(
                {
                    "category": category,
                    "habit": signature,
                    "occurrences": count,
                    "severity": "low",  # essentials should not be escalated aggressively
                    "last_seen": datetime.now().isoformat(),
                    "monthly_spend": round(total_spend, 2),
                }
            )

            state.setdefault("recommendations", {})[category] = (
                f"Tracking: '{category}' has {count} transactions this month "
                f"with total spend ₹{round(total_spend, 2)}."
            )

        return state

    def _overspent_transaction_node(self, state: BudgetState) -> BudgetState:
        bucket = defaultdict(list)

        for txn in state["transactions"]:
            if txn["category"] in state["overspent_categories"]:
                bucket[txn["category"]].append(txn)

        state["overspent_transactions"] = dict(bucket)
        return state

    def _memory_analysis_node(self, state: BudgetState) -> BudgetState:
        """
        Analyzes spending habits and updates memory.
        """
        overspent_categories = state.get("overspent_categories", [])
        if not overspent_categories:
            return state

        memory_updates = state.get("memory_updates", [])

        eligible_habits = []
        for h in memory_updates:
            if h.get("severity") in ["medium", "high"]:
                eligible_habits.append(h)

        if not eligible_habits:
            return state

        habit_index = {h["habit"]: h for h in state["user_memory"]["habits"]}

        for category in overspent_categories:
            messages = [
                SystemMessage(content=MEMORY_ANALYSIS_PROMPT),
                HumanMessage(
                    content=json.dumps(
                        {
                            "known_habits": list(habit_index.keys()),
                            "detected_habits": eligible_habits,
                            "new_transaction": state["new_transaction"],
                            "required_schema": HabitLLMOutput.model_json_schema(),
                        },
                        indent=2,
                    )
                ),
            ]

            response = self.llm.invoke(messages)

            try:
                parsed = HabitLLMOutput.model_validate_json(response.content)
            except ValidationError:
                continue

            if parsed.habit in habit_index:
                habit = habit_index[parsed.habit]

                severity_rank = {"low": 1, "medium": 2, "high": 3}
                if severity_rank[parsed.severity] > severity_rank[habit["severity"]]:
                    habit["severity"] = parsed.severity

                state.setdefault("memory_updates", []).append(habit)
                state.setdefault("recommendations", {})[category] = parsed.user_message

        return state

    def _update_user_memory_node(self, state: BudgetState) -> BudgetState:
        severity_rank = {"low": 1, "medium": 2, "high": 3}

        existing_habits = state.get("user_memory", {}).get("habits", [])
        habit_index = {h["habit"]: h for h in existing_habits}

        updates = state.get("memory_updates", [])

        for upd in updates:
            habit_key = upd["habit"]

            if habit_key in habit_index:
                existing = habit_index[habit_key]

                existing["occurrences"] = max(
                    existing.get("occurrences", 0), upd["occurrences"]
                )

                if severity_rank[upd["severity"]] > severity_rank[existing["severity"]]:
                    existing["severity"] = upd["severity"]

                existing["last_seen"] = upd["last_seen"]

                # update monthly spend if present
                if "monthly_spend" in upd:
                    existing["monthly_spend"] = max(
                        existing.get("monthly_spend", 0), upd["monthly_spend"]
                    )

            else:
                habit_index[habit_key] = upd

        state["user_memory"]["habits"] = list(habit_index.values())
        return state

    def _persist_to_mongodb_node(self, state: BudgetState) -> BudgetState:
        user_memory_data = state.get("user_memory", {})
        user_id = user_memory_data.get("user_id")

        if not user_id:
            print("❌ No user_id found, skipping MongoDB persist")
            return state

        # ---- Save UserMemory (Upsert latest) ----
        user_memory_data["updated_at"] = datetime.utcnow()
        user_memory.update_one(
            {"user_id": user_id}, {"$set": user_memory_data}, upsert=True
        )

        # ---- Save Nudges (History insert) ----
        nudges_data = state.get("nudges", [])
        if nudges_data:
            nudges.insert_one(
                {
                    "user_id": user_id,
                    "nudges": nudges_data,
                    "created_at": datetime.utcnow(),
                }
            )

        # ---- Save Recommendations (Upsert latest) ----
        recommendations_data = state.get("recommendations", {})
        if recommendations_data:
            recommendations.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "user_id": user_id,
                        "recommendations": recommendations_data,
                        "updated_at": datetime.utcnow(),
                    }
                },
                upsert=True,
            )

        # ---- Save Memory Updates (History insert) ----
        memory_updates_data = state.get("memory_updates", [])
        if memory_updates_data:
            memory_updates.insert_one(
                {
                    "user_id": user_id,
                    "memory_updates": memory_updates_data,
                    "created_at": datetime.utcnow(),
                }
            )

        print(f"✅ MongoDB Persist Done for user_id={user_id}")
        return state

    def _build_budget_behavior_graph(self):
        graph = StateGraph(BudgetState)

        graph.add_node("allocation_diff", self._allocation_diff_node)
        graph.add_node("allocation_health", self._allocation_health_node)
        graph.add_node("monthly_category_pattern", self._monthly_category_pattern_node)
        graph.add_node("extract_txns", self._overspent_transaction_node)
        graph.add_node("memory_analysis", self._memory_analysis_node)
        graph.add_node("update_user_memory", self._update_user_memory_node)
        graph.add_node("persist_to_mongodb", self._persist_to_mongodb_node)

        graph.set_entry_point("allocation_diff")

        graph.add_edge("allocation_diff", "allocation_health")
        graph.add_edge("allocation_health", "monthly_category_pattern")
        graph.add_edge("monthly_category_pattern", "extract_txns")
        graph.add_edge("extract_txns", "memory_analysis")
        graph.add_edge("memory_analysis", "update_user_memory")
        graph.add_edge("update_user_memory", "persist_to_mongodb")
        graph.add_edge("persist_to_mongodb", END)

        return graph.compile()


# =====================================================
# 14. BACKWARD COMPATIBILITY
# =====================================================

_engine = FoundationAgent()


def build_budget_behavior_graph():
    return _engine.graph


def run_foundation_graph(user_id: str, new_transaction: dict):
    """
    Builds the budget behavior graph, creates payload, invokes the graph,
    prints all outputs, and returns result.
    """
    input_state = create_input_payload(user_id, new_transaction)
    result = _engine.graph.invoke(input_state)

    print("\n=== FULL GRAPH RESULT ===")
    print(json.dumps(result, indent=2, default=str))

    print("\n=== NUDGES ===")
    print(json.dumps(result.get("nudges", []), indent=2, default=str))

    print("\n=== REAL-TIME FEEDBACK ===")
    print(json.dumps(result.get("recommendations", {}), indent=2, default=str))

    print("\n=== MEMORY UPDATES (PERSIST TO DB) ===")
    print(json.dumps(result.get("memory_updates", []), indent=2, default=str))

    print("\n=== USER MEMORY (CURRENT) ===")
    print(json.dumps(result.get("user_memory", {}), indent=2, default=str))

    return result
