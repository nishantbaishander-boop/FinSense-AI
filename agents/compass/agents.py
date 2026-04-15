"""
LLM POST-PROCESSOR SCRIPT (Single File)

✅ Takes deterministic LangGraph output (your existing workflow output)
✅ Takes allocated_budget (category_information doc)
✅ Takes past_llm_summaries (previous months LLM reports)
✅ Uses an LLM to generate:
    - final report writing
    - smart reallocation suggestions
    - improved nudges & insights
    - executive summary
✅ Enforces strict output consistency using Pydantic schema

NOTE:
- This script DOES NOT MODIFY your existing graph code.
- It only consumes the output (final_report) and produces a structured LLM-enhanced report.
"""

from typing import Dict, Any, List
import json
import datetime
import os
import sys

from dotenv import load_dotenv

load_dotenv()

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))
from utils.llm_factory import get_llm  # noqa: E402

from .schemas import (  # noqa: E402
    BudgetAnalysisGraphOutputSchema,
    PastLLMSummarySchema,
)

from .prompts import build_llm_prompt  # noqa: E402


# ==========================================================
# 4) COMPASS AGENT CLASS
# ==========================================================
class CompassAgent:
    """
    Class-based wrapper for the Compass LLM processing workflow.
    """

    def __init__(self, model="gpt-4o-mini"):
        self.llm = get_llm("COMPASS")

    @staticmethod
    def extract_json(text) -> Dict[str, Any]:
        if hasattr(text, "content"):
            text = text.content

        text = str(text).strip()

        try:
            return json.loads(text)
        except Exception:
            pass

        start = text.find("{")
        end = text.rfind("}")

        if start == -1 or end == -1:
            raise ValueError("No JSON object found in LLM response")

        json_str = text[start : end + 1]
        return json.loads(json_str)

    def run_budget_analysis(
        self,
        graph_output: Dict[str, Any],
        allocated_budget: Dict[str, Any],
        past_llm_summaries: List[Dict[str, Any]],
    ) -> BudgetAnalysisGraphOutputSchema:
        """
        Calls the LLM and returns validated output using Pydantic schema.
        """

        prompt = build_llm_prompt(
            graph_output=graph_output,
            allocated_budget=allocated_budget,
            past_llm_summaries=past_llm_summaries,
        )

        raw = self.llm.invoke(prompt)
        parsed = self.extract_json(raw)

        # Ensure deterministic graph output is copied exactly
        # (hard override for safety)
        locked_fields = [
            "computed_deltas",
            "bucket_redflags",
            "recurring_transactions_all_time",
            "active_recurring_this_month",
            "subscriptions_detected",
            "overspending_transaction_analysis",
            "fraud_alerts",
            "savings_impact",
            "summary",
            "current_month_total_expense",
            "current_month_transaction_count",
            "income",
            "savings_balance",
            "user_id",
            "month",
        ]

        for field in locked_fields:
            parsed[field] = graph_output[field]

        # attach allocated_budget and past summaries exactly
        parsed["allocated_budget"] = allocated_budget
        parsed["past_llm_summaries"] = past_llm_summaries

        # auto fill generated_at if missing
        if "generated_at" not in parsed or not parsed["generated_at"]:
            parsed["generated_at"] = str(datetime.datetime.utcnow())

        validated = BudgetAnalysisGraphOutputSchema(**parsed)
        return validated

    @staticmethod
    def generate_summary(
        validated_output: BudgetAnalysisGraphOutputSchema,
    ) -> Dict[str, Any]:
        """
        Converts the validated LLM report into a PastLLMSummarySchema dict
        so it can be stored and reused next month.
        """

        summary = {
            "month": validated_output.month,
            "financial_score": validated_output.financial_score,
            "overspending_buckets": validated_output.summary.overspending_buckets,
            "subscriptions_detected": [
                sub.item for sub in validated_output.subscriptions_detected
            ],
            "net_cashflow": validated_output.savings_impact.net_cashflow,
            "key_takeaway": validated_output.executive_summary.month_highlight,
        }

        # Validate using schema
        validated_summary = PastLLMSummarySchema(**summary)
        return validated_summary.model_dump()


# ==========================================================
# 5) BACKWARD COMPATIBILITY
# ==========================================================
_engine = CompassAgent()


def run_llm_budget_agent(
    graph_output: Dict[str, Any],
    allocated_budget: Dict[str, Any],
    past_llm_summaries: List[Dict[str, Any]],
    model: str = "gpt-4o-mini",
) -> BudgetAnalysisGraphOutputSchema:
    return _engine.run_budget_analysis(
        graph_output=graph_output,
        allocated_budget=allocated_budget,
        past_llm_summaries=past_llm_summaries,
    )


def generate_current_month_summary(
    validated_output: BudgetAnalysisGraphOutputSchema,
) -> Dict[str, Any]:
    return CompassAgent.generate_summary(validated_output)
