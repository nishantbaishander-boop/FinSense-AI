import sys
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
from zoneinfo import ZoneInfo
from calendar import monthrange

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from utils.database import expense_txn, allocated_budget, user_profile
from agents.compass.schemas import BudgetAgentState


def get_month_range(month_str: str):
    """
    Returns the start and end datetime for a given month (YYYY-MM).
    """
    try:
        year, month = map(int, month_str.split("-"))
    except ValueError:
        raise ValueError("Month must be in YYYY-MM format")

    tz = ZoneInfo("Asia/Kolkata")

    start_of_month = datetime(year, month, 1, tzinfo=tz)
    last_day = monthrange(year, month)[1]

    end_of_month = datetime(year, month, last_day, 23, 59, 59, tzinfo=tz)

    return start_of_month, end_of_month


def fetch_user_income(user_id: str) -> float:
    """
    Fetches the average monthly income for the user.
    """
    profile = user_profile.find_one({"user_id": user_id})
    if profile and "average_income" in profile:
        return float(profile["average_income"])
    return 0.0


def fetch_user_savings(user_id: str) -> float:
    """
    Fetches the current savings balance.
    Assuming this might be stored in user profile or calculated.
    For now, return a placeholder or fetch from profile if exists.
    """
    profile = user_profile.find_one({"user_id": user_id})
    if profile and "total_money_in_savings_account" in profile:
        return float(profile["total_money_in_savings_account"])
    return 0.0


def fetch_budget_insights(user_id: str, month: str) -> Dict[str, Any]:
    """
    Fetches the allocated budget insights.
    If exact month not found, tries to find generic settings or returns empty structure.
    """
    REQUIRED_BUCKETS = [
        "Essentials",
        "Discretionary",
        "Work & Growth",
        "Debt Repayment",
        "Goal Based Savings",
        "Miscellaneous",
    ]

    # Try to find specific month allocation
    allocation = allocated_budget.find_one({"user_id": user_id, "month": month})

    if not allocation:
        # Fallback to most recent allocation or generic
        allocation = allocated_budget.find_one(
            {"user_id": user_id}, sort=[("created_at", -1)]
        )

    if not allocation:
        return {
            "user_id": user_id,
            "month": month,
            "insights": [
                {"bucket": b, "suggested_pct": 0, "spent": 0} for b in REQUIRED_BUCKETS
            ],
        }

    insights = []

    # Strategy 1: "allocated_budget" -> "category_percentage" (Structure seen in DB)
    if (
        "allocated_budget" in allocation
        and "category_percentage" in allocation["allocated_budget"]
    ):
        cat_pct = allocation["allocated_budget"]["category_percentage"]
        for bucket in REQUIRED_BUCKETS:
            # Get percentage, default to 0
            # Handle key variations if necessary, but assuming exact match based on schema
            pct = float(cat_pct.get(bucket, 0))
            insights.append(
                {
                    "bucket": bucket,
                    "suggested_pct": pct,
                    "spent": 0.0,  # Will be filled by calculator
                }
            )

    # Strategy 2: "budget_plan" list
    elif "budget_plan" in allocation:
        # Create a map first
        plan_map = {}
        for item in allocation["budget_plan"]:
            key = item.get("category") or item.get("bucket")
            if key:
                plan_map[key] = float(item.get("percentage", 0))

        for bucket in REQUIRED_BUCKETS:
            insights.append(
                {
                    "bucket": bucket,
                    "suggested_pct": plan_map.get(bucket, 0.0),
                    "spent": 0.0,
                }
            )

    # Strategy 3: "insights" list (legacy or direct usage)
    elif "insights" in allocation:
        # Create map
        insights_map = {}
        for item in allocation["insights"]:
            key = item.get("bucket")
            if key:
                insights_map[key] = float(item.get("suggested_pct", 0))

        for bucket in REQUIRED_BUCKETS:
            insights.append(
                {
                    "bucket": bucket,
                    "suggested_pct": insights_map.get(bucket, 0.0),
                    "spent": 0.0,
                }
            )

    else:
        # If structure is unrecognized, return defaults
        insights = [
            {"bucket": b, "suggested_pct": 0, "spent": 0} for b in REQUIRED_BUCKETS
        ]

    return {"user_id": user_id, "month": month, "insights": insights}


def fetch_transactions(user_id: str) -> List[Dict[str, Any]]:
    """
    Fetches ALL transactions (history + current) to let the engine split them.
    """
    # Fetch all expense transactions
    expenses = list(expense_txn.find({"user_id": user_id}, {"_id": 0}))

    # Convert to schema expected by BudgetAgentState
    # list of dicts with: item, amount, date, category, payment_method, broader_category
    normalized = []
    for txn in expenses:
        normalized.append(
            {
                "user_id": user_id,
                "item": txn.get("item", "Unknown"),
                "amount": float(txn.get("amount", 0)),
                "date": str(txn.get("date")),  # Ensure string YYYY-MM-DD
                "category": txn.get("category", "Unknown"),
                "payment_method": txn.get("payment_method", "Other"),
                "broader_category": txn.get("broader_category", "Unknown"),
                "type": "expense",
            }
        )

    return normalized


def calculate_bucket_spending(
    transactions: List[Dict[str, Any]], month: str, insights: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Helper to fill 'spent' in insights based on current month transactions.
    """
    # Filter for target month
    current_month_txns = [t for t in transactions if t["date"].startswith(month)]

    # Map spending to buckets
    bucket_spend: Dict[str, float] = {}
    for t in current_month_txns:
        bucket = t.get("broader_category")
        if bucket:
            bucket_spend[bucket] = bucket_spend.get(bucket, 0) + t["amount"]

    # Update insights
    for item in insights:
        bucket = item["bucket"]
        item["spent"] = bucket_spend.get(bucket, 0.0)

    return insights


def create_payload(user_id: str, month: Optional[str] = None) -> BudgetAgentState:
    """
    Constructs the BudgetAgentState by fetching data from DB.
    """
    if not month:
        month = datetime.now().strftime("%Y-%m")

    income = fetch_user_income(user_id)
    savings = fetch_user_savings(user_id)

    # 1. Fetch Raw Data
    # Check if a report already exists for this month to get opening/baseline savings
    from utils.database import compass_reports

    existing_report = compass_reports.find_one({"user_id": user_id, "month": month})

    if existing_report and "savings_balance" in existing_report:
        savings = float(existing_report["savings_balance"])

    transactions = fetch_transactions(user_id)
    insights_doc = fetch_budget_insights(user_id, month)

    # 2. Pre-calculate spent for insights (since engine Node 3 expects 'spent' in insights_doc)
    if insights_doc.get("insights"):
        insights_doc["insights"] = calculate_bucket_spending(
            transactions, month, insights_doc["insights"]
        )

    # 3. Construct State
    state: BudgetAgentState = {
        "user_id": user_id,
        "month": month,
        "income": income,
        "savings_balance": savings,
        "insights_doc": insights_doc,
        "transactions": transactions,
        # Empty fields to be filled by the graph
        "current_month_transactions": [],
        "historical_transactions": [],
        "computed_deltas": [],
        "redflags": [],
        "recurring_transactions": [],
        "active_recurring_this_month": [],
        "subscriptions_detected": [],
        "overspending_transaction_analysis": {},
        "fraud_alerts": [],
        "savings_impact": {},
        "financial_score": 0,
        "nudges": [],
        "final_report": {},
    }

    return state


def fetch_compass_agent_payload(user_id: str) -> Dict[str, Any]:
    """
    Aggregates all data required for the Compass Agent (LLM Post-processor).
    Returns a dict with keys: graph_output, allocated_budget, past_llm_summaries
    """
    # Local import to avoid circular dependency
    from agents.compass.budget_insights_engine import run_budget_graph
    from utils.database import compass_summaries

    # 1. Run Dynamic Budget Graph
    # run_budget_graph returns the full state, we need 'final_report'
    graph_result = run_budget_graph(user_id)
    graph_output = graph_result.get("final_report", {})

    # 2. Fetch Allocated Budget Config
    # Fetch raw docs
    # Use sort to get latest if multiple exist
    alloc_doc = allocated_budget.find_one(
        {"user_id": user_id}, sort=[("created_at", -1)]
    )
    profile = user_profile.find_one({"user_id": user_id}) or {}

    income = float(profile.get("average_income", 0))
    financial_goal = profile.get("financial_goal", "Financial Freedom")

    # Construct CategoryInformationSchema structure
    cat_pct = {}
    if alloc_doc:
        if "budget_plan" in alloc_doc:
            for item in alloc_doc["budget_plan"]:
                # specific handling for item structure
                category = item.get("category") or item.get("bucket")
                if category:
                    cat_pct[category] = float(item.get("percentage", 0))
        elif "insights" in alloc_doc:  # fallback for generic legacy doc
            for item in alloc_doc.get("insights", []):
                bucket = item.get("bucket")
                if bucket:
                    cat_pct[bucket] = float(item.get("suggested_pct", 0))

    formatted_allocated_budget = {
        "user_id": user_id,
        "allocated_budget": {
            "user_id": user_id,
            "average_income": income,
            "financial_goal": financial_goal,
            "category_percentage": cat_pct,
        },
        "average_income": income,
        "financial_goal": financial_goal,
        "created_at": str(alloc_doc.get("created_at")) if alloc_doc else None,
        "updated_at": str(alloc_doc.get("updated_at")) if alloc_doc else None,
    }

    # 3. Fetch Past LLM Summaries
    # Fetch last 3 months
    past_reports = list(
        compass_summaries.find({"user_id": user_id}, sort=[("month", -1)], limit=3)
    )

    past_llm_summaries = []
    for r in past_reports:
        # Map DB fields to PastLLMSummarySchema
        # Assuming DB might have slightly different names or structure, we try to extract safely
        summary_item = {
            "month": r.get("month", "Unknown"),
            "financial_score": r.get("financial_score"),
            "overspending_buckets": r.get("overspending_buckets"),
            "subscriptions_detected": r.get("subscriptions_detected"),
            "net_cashflow": r.get("net_cashflow"),
            "key_takeaway": r.get("key_takeaway"),
        }
        # Filter None values if schema requires optional, but it's simpler to pass what we have
        past_llm_summaries.append(summary_item)

    return {
        "graph_output": graph_output,
        "allocated_budget": formatted_allocated_budget,
        "past_llm_summaries": past_llm_summaries,
    }


def save_compass_data(
    user_id: str, report_data: Dict[str, Any], update_savings: bool = False
):
    """
    Persists the Compass Agent output and updates user savings.
    1. Saves full report to 'compass_reports' (history).
    2. Saves summary to 'compass_summaries' (for next month context).
    3. Updates 'user_profile' savings balance IF update_savings=True OR report is for past month.
    """
    from utils.database import compass_reports, compass_summaries, user_profile
    from agents.compass.agents import (
        BudgetAnalysisGraphOutputSchema,
        generate_current_month_summary,
    )

    try:
        # 1. Validation & Schema Parse
        validated_report = BudgetAnalysisGraphOutputSchema(**report_data)

        # 2. Save Full Report (Upsert logic to keep only one per month)
        # Using update_one with upsert=True instead of insert_one
        compass_reports.update_one(
            {"user_id": user_id, "month": validated_report.month},
            {"$set": report_data},
            upsert=True,
        )

        # 3. Generate and Save Summary for Context
        summary_doc = generate_current_month_summary(validated_report)
        summary_doc["user_id"] = user_id  # Ensure user_id is in summary

        # Upsert summary for this month (replace if exists to avoid dupes if re-run)
        compass_summaries.update_one(
            {"user_id": user_id, "month": validated_report.month},
            {"$set": summary_doc},
            upsert=True,
        )

        # 4. Update User Savings Balance
        # Logic: Update total_money_in_savings_account in user_profile
        # Note: savings_impact.new_savings_balance contains the Updated Balance
        new_savings = validated_report.savings_impact.new_savings_balance

        current_month = datetime.now().strftime("%Y-%m")
        is_past_month = validated_report.month < current_month

        should_update = update_savings or is_past_month

        if new_savings is not None and should_update:
            user_profile.update_one(
                {"user_id": user_id},
                {"$set": {"total_money_in_savings_account": new_savings}},
            )
            print(
                f"✅ Data saved for {user_id}. Savings updated to {new_savings} (Flag: {should_update})"
            )
        else:
            print(
                f"✅ Data saved for {user_id}. No savings update (Flag: {should_update})."
            )

    except Exception as e:
        print(f"❌ Error saving compass data: {e}")
        # Reraising to ensure API knows something went wrong with persistence
        raise e
