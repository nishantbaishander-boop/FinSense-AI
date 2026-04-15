from pydantic import BaseModel, validator
from typing import Dict, List, Literal

# -------------------------------------------------------------------
# Pydantic Models (JSON-safe, storage-ready)
# -------------------------------------------------------------------


class Transaction(BaseModel):
    date: str
    amount: float
    type: Literal["credit", "debit"]
    broader_category: str | None = None
    description: str


class SuggestedBudget(BaseModel):
    user_id: str
    average_income: float
    financial_goal: str
    category_percentage: Dict[str, float]

    @validator("category_percentage")
    @classmethod
    def percentages_must_sum_to_100(cls, v):
        total = round(sum(v.values()), 2)
        if total != 100.0:
            raise ValueError(f"Suggested budget must sum to 100, got {total}")
        return v


class BudgetInsight(BaseModel):
    bucket: str
    suggested_pct: float
    actual_pct: float
    spent: float
    capacity: float
    status: str


class BudgetResult(BaseModel):
    user_id: str
    total_expense: float
    bucket_spend: Dict[str, float]
    actual_percentage: Dict[str, float]
    insights: List[BudgetInsight]
