from typing import Dict, Any, List
import json


def build_llm_prompt(
    graph_output: Dict[str, Any],
    allocated_budget: Dict[str, Any],
    past_llm_summaries: List[Dict[str, Any]],
) -> str:
    """
    Builds a structured prompt so the LLM can generate a consistent output.
    """

    schema_description = """
        Return STRICT JSON matching this structure:

        {
        "user_id": "...",
        "month": "YYYY-MM",
        "generated_at": "...",
        "income": number,
        "savings_balance": number,
        "current_month_total_expense": number,
        "current_month_transaction_count": number,

        "computed_deltas": [...],
        "bucket_redflags": [...],
        "recurring_transactions_all_time": [...],
        "active_recurring_this_month": [...],
        "subscriptions_detected": [...],
        "overspending_transaction_analysis": {...},
        "fraud_alerts": [...],
        "savings_impact": {...},
        "financial_score": number,
        "nudges": ["string", "string"],
        "summary": {...},

        "allocated_budget": {...},
        "past_llm_summaries": [...],

        "executive_summary": {
            "overall_health": "Excellent|Good|Average|Poor|Critical",
            "key_findings": [...],
            "month_highlight": "...",
            "major_risks": [...],
            "improvement_focus": [...]
        },

        "smart_reallocation_plan": [
            {
            "bucket": "Essentials|Discretionary|Work & Growth|Debt Repayment|Goal Based Savings|Miscellaneous",
            "current_pct": number,
            "suggested_pct": number,
            "reason": "...",
            "expected_monthly_savings": number
            }
        ],

        "action_items": [
            {
            "priority": "HIGH|MEDIUM|LOW",
            "action": "...",
            "impact": "..."
            }
        ],

        "final_narrative_report": "..."
        }

        STRICT RULES:
        - DO NOT change computed_deltas, fraud_alerts, overspending_transaction_analysis, bucket_redflags, savings_impact.
        - These values must be copied EXACTLY from the deterministic graph output.
        - Only enhance narrative, executive_summary, smart_reallocation_plan, action_items, nudges.
        - Nudges can be improved, but should align with detected overspending and risks. MUST be a list of STRINGS.
        - smart_reallocation_plan must sum suggested_pct to 100 (approximately, allow 0.01 error).
        - Use past_llm_summaries to highlight patterns (example: recurring overspending).
        - Mention recurring subscriptions clearly.
        - Make sure to Return the output in Indian Rupee Currency symbol **₹** Don't use any other currency symbol.
        - If any other currency symbol is found update it to Indian Rupee Currency symbol **₹**.
        """

    prompt = f"""
        You are an expert financial planning assistant.

        Your job:
        1) Take the deterministic graph output (already computed)
        2) Take the allocated budget configuration
        3) Take past LLM summaries (historical month context)
        4) Generate a consolidated high quality financial report in STRICT JSON

        {schema_description}

        ===============================
        DETERMINISTIC GRAPH OUTPUT JSON
        ===============================
        {json.dumps(graph_output, indent=2)}

        ===============================
        ALLOCATED BUDGET JSON
        ===============================
        {json.dumps(allocated_budget, indent=2)}

        ===============================
        PAST LLM SUMMARIES JSON
        ===============================
        {json.dumps(past_llm_summaries, indent=2)}

        Now generate the final JSON response.
        """
    return prompt
