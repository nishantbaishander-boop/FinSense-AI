from typing import List, Dict, Any, Tuple
from datetime import datetime
from zoneinfo import ZoneInfo
from calendar import monthrange
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from utils.database import users, income_txn, expense_txn, user_profile
from agents.engine.schemas import Transaction


def get_current_month_range_ist():
    tz = ZoneInfo("Asia/Kolkata")
    now = datetime.now(tz)

    start_of_month = datetime(
        year=now.year,
        month=now.month,
        day=1,
        tzinfo=tz,
    )

    last_day = monthrange(now.year, now.month)[1]
    end_of_month = datetime(
        year=now.year,
        month=now.month,
        day=last_day,
        hour=23,
        minute=59,
        second=59,
        tzinfo=tz,
    )

    return start_of_month, end_of_month


def get_user(user_id: str):
    return users.find_one(
        {"user_id": user_id},
        {"_id": 0},  # hide MongoDB _id (optional)
    )


def get_income_transactions(user_id: str):
    start, end = get_current_month_range_ist()

    return list(
        income_txn.find(
            {
                "user_id": user_id,
                "created_at": {
                    "$gte": start,
                    "$lte": end,
                },
            },
            {"_id": 0},
        ).sort("created_at", -1)
    )


def get_expense_transactions(user_id: str):
    start, end = get_current_month_range_ist()

    return list(
        expense_txn.find(
            {
                "user_id": user_id,
                "created_at": {
                    "$gte": start,
                    "$lte": end,
                },
            },
            {"_id": 0},
        ).sort("created_at", -1)
    )


def get_user_financials(user_id: str):
    user = get_user(user_id)

    if not user:
        # Return default structure to prevent crashes
        return {
            "user": {"user_id": user_id},
            "income_transactions": [],
            "expense_transactions": [],
        }

    income = get_income_transactions(user_id)
    expense = get_expense_transactions(user_id)

    return {
        "user": user,
        "income_transactions": income,
        "expense_transactions": expense,
    }


# -------------------------------------------------------------------
# Adapter: External schema → Internal Transaction model
# -------------------------------------------------------------------


def normalize_transactions(
    raw_transactions: Dict[str, Any],
) -> Tuple[List[Transaction], float]:
    """
    Converts raw user transaction schema into internal Transaction objects
    required by the budget graph.
    """
    normalized = []
    avg_monthly_income = 0
    for txn in raw_transactions["expense_transactions"]:
        normalized.append(
            Transaction(
                date=txn["date"],
                amount=txn["amount"],
                type="debit",  # deterministic for expense analysis
                broader_category=txn["broader_category"],
                description=txn["item"],
            )
        )
    for txn in raw_transactions["income_transactions"]:
        avg_monthly_income += txn["amount"]
    return normalized, avg_monthly_income


def get_user_monthly_income(user_id: str):
    profile = user_profile.find_one({"user_id": user_id}, {"_id": 0})
    if profile and "average_income" in profile:
        return profile["average_income"]
    return 50000.0  # Default fallback for testing
