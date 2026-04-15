import sys
import os
from typing import Dict, Any
import json

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from utils.database import monthly_budget_report
from agents.engine.helpers import get_expense_transactions


def clean_transaction(txn: Dict[str, Any]) -> Dict[str, Any]:
    """
    Keep ONLY the allowed keys in a transaction.
    """
    return {
        "category": txn.get("category"),
        "sub_category": txn.get("sub_category"),
        "amount": txn.get("amount"),
        "date": txn.get("date"),
    }


def transaction_signature(txn: Dict[str, Any]) -> tuple:
    """
    Signature for matching transactions without _id.
    """
    return (
        txn.get("category"),
        txn.get("sub_category"),
        float(txn.get("amount", 0)),
        str(txn.get("date")),
    )


def create_input_payload(
    user_id: str, new_transaction: Dict[str, Any]
) -> Dict[str, Any]:
    report_doc = monthly_budget_report.find_one({"user_id": user_id})
    expenses_list = get_expense_transactions(user_id)

    ## Clean new transaction (keep only required keys)
    new_transaction_cleaned = clean_transaction(new_transaction)

    # Clean all past transactions
    cleaned_expenses = [clean_transaction(txn) for txn in expenses_list]

    # Remove the new_transaction if it exists inside transactions list
    new_sig = transaction_signature(new_transaction_cleaned)

    filtered_expenses = []
    removed = False

    for txn in cleaned_expenses:
        if not removed and transaction_signature(txn) == new_sig:
            removed = True
            continue
        filtered_expenses.append(txn)

    cleaned_expenses = filtered_expenses

    # Handle if report_doc missing
    insights_raw = report_doc.get("insights", []) if report_doc else []

    # Convert insights schema
    formatted_insights = []
    for ins in insights_raw:
        formatted_insights.append(
            {
                "bucket": ins.get("bucket"),
                "suggested_percentage": ins.get("suggested_pct", 0),
                "actual_percentage": ins.get("actual_pct", 0),
                "status": ins.get("status", "Unknown"),
            }
        )

    payload = {
        "allocation_insights": {"insights": formatted_insights},
        "transactions": cleaned_expenses,
        "new_transaction": new_transaction_cleaned,
        # Required schema fields
        "user_memory": {"user_id": user_id, "habits": []},
        "memory_updates": [],
        "recommendations": {},
        "nudges": [],
        "diff_percentage": {},
        "allocation_flags": {},
        "overspent_categories": [],
        "overspent_transactions": {},
    }

    return payload


def read_json(filepath: str) -> Dict[str, Any]:
    with open(filepath, "r") as f:
        return json.load(f)


# ---------------- TEST RUN ---------------- #

# result = create_input_payload(
#     "u2",
#     {
#         "user_id": "u2",
#         "item": "dinner with friends",
#         "amount": 1200,
#         "date": "2026-02-03",
#         "category": "Dining & Socializing",
#         "payment_method": "Other",
#         "justification": "social expense",
#         "goal_name": None,
#         "broader_category": "Discretionary",
#     },
# )

# with open("temp.json", "w") as f:
#     f.write(json_util.dumps(result, indent=2))

# print("Output written to temp.json")
