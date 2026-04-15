from typing import Dict, List, Optional, Literal, TypedDict, Any
from pydantic import BaseModel, model_validator


class BudgetAgentState(TypedDict):
    user_id: str
    month: str  # YYYY-MM
    income: float
    savings_balance: float

    insights_doc: Dict[str, Any]
    transactions: List[Dict[str, Any]]

    current_month_transactions: List[Dict[str, Any]]
    historical_transactions: List[Dict[str, Any]]

    computed_deltas: List[Dict[str, Any]]
    redflags: List[Dict[str, Any]]

    recurring_transactions: List[Dict[str, Any]]
    active_recurring_this_month: List[Dict[str, Any]]
    subscriptions_detected: List[Dict[str, Any]]

    overspending_transaction_analysis: Dict[str, Any]
    fraud_alerts: List[Dict[str, Any]]

    savings_impact: Dict[str, Any]
    financial_score: float
    nudges: List[str]
    final_report: Dict[str, Any]


BudgetBucket = Literal[
    "Essentials",
    "Discretionary",
    "Work & Growth",
    "Debt Repayment",
    "Goal Based Savings",
    "Miscellaneous",
]

BucketStatus = Literal["Overspending", "Underutilized", "Balanced"]

RecurringType = Literal["DAILY", "WEEKLY", "BIWEEKLY", "MONTHLY", "YEARLY", "UNKNOWN"]

RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]

CashflowStatus = Literal["Positive Cashflow", "Negative Cashflow", "Neutral"]


class AllocatedBudgetSchema(BaseModel):
    user_id: str
    average_income: float
    financial_goal: str
    category_percentage: Dict[BudgetBucket, float]


class CategoryInformationSchema(BaseModel):
    user_id: str
    allocated_budget: AllocatedBudgetSchema
    average_income: float
    financial_goal: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class PastLLMSummarySchema(BaseModel):
    month: str
    financial_score: Optional[float] = None
    overspending_buckets: Optional[List[str]] = None
    subscriptions_detected: Optional[List[str]] = None
    net_cashflow: Optional[float] = None
    key_takeaway: Optional[str] = None


class ComputedDeltaSchema(BaseModel):
    bucket: BudgetBucket
    suggested_pct: float
    spent: float
    capacity: float
    delta: float
    status: BucketStatus
    overspent_amount: float
    underspent_amount: float


class BucketRedFlagSchema(BaseModel):
    type: str
    bucket: BudgetBucket
    message: str
    spent: Optional[float] = None
    capacity: Optional[float] = None
    income: Optional[float] = None


class RecurringTransactionSchema(BaseModel):
    item: str
    amount: float
    category: str
    count: int
    recurring_type: RecurringType
    dates: List[str]


class SubscriptionDetectedSchema(BaseModel):
    type: str
    item: str
    amount: float
    category: str
    recurring_type: RecurringType
    count: int
    recommendation: str


class TopTransactionSchema(BaseModel):
    item: str
    amount: float
    date: str
    category: str
    payment_method: Optional[str] = None


class OverspendingBucketTransactionAnalysisSchema(BaseModel):
    total_spent: float
    transaction_count: int
    top_transactions: List[TopTransactionSchema]


class FraudTransactionSchema(BaseModel):
    item: str
    amount: float
    date: str
    category: str


class FraudAlertSchema(BaseModel):
    type: str
    message: str
    transaction: FraudTransactionSchema


class SavingsImpactSchema(BaseModel):
    net_cashflow: float
    status: CashflowStatus
    savings_change: float
    new_savings_balance: float
    risk_level: RiskLevel


class SummarySchema(BaseModel):
    total_overspent_amount: float
    total_underspent_amount: float
    overspending_buckets: List[BudgetBucket]
    underspending_buckets: List[BudgetBucket]
    recurring_active_count: int
    fraud_alert_count: int
    subscriptions_count: int


# ------------------------------
# LLM ENHANCED ADDITIONS
# ------------------------------
class ReallocationSuggestionSchema(BaseModel):
    bucket: BudgetBucket
    current_pct: float
    suggested_pct: float
    reason: str
    expected_monthly_savings: float


class ActionItemSchema(BaseModel):
    priority: Literal["HIGH", "MEDIUM", "LOW"]
    action: str
    impact: str


class ExecutiveSummarySchema(BaseModel):
    overall_health: Literal["Excellent", "Good", "Average", "Poor", "Critical"]
    key_findings: List[str]
    month_highlight: str
    major_risks: List[str]
    improvement_focus: List[str]


class BudgetAnalysisGraphOutputSchema(BaseModel):
    # Basic identity
    user_id: str
    month: str
    generated_at: str

    # financial context
    income: float
    savings_balance: float

    # current month computed
    current_month_total_expense: float
    current_month_transaction_count: int

    # bucket deltas + red flags
    computed_deltas: List[ComputedDeltaSchema]
    bucket_redflags: List[BucketRedFlagSchema]

    # recurring detection
    recurring_transactions_all_time: List[RecurringTransactionSchema]
    active_recurring_this_month: List[RecurringTransactionSchema]
    subscriptions_detected: List[SubscriptionDetectedSchema]

    # overspending analysis at transaction level
    overspending_transaction_analysis: Dict[
        BudgetBucket, OverspendingBucketTransactionAnalysisSchema
    ]

    # fraud detection
    fraud_alerts: List[FraudAlertSchema]

    # savings impact
    savings_impact: SavingsImpactSchema

    # score + nudges
    financial_score: float
    nudges: List[str]

    # summary stats
    summary: SummarySchema

    # added context inputs
    allocated_budget: CategoryInformationSchema
    past_llm_summaries: List[PastLLMSummarySchema]

    # LLM additions
    executive_summary: ExecutiveSummarySchema
    smart_reallocation_plan: List[ReallocationSuggestionSchema]
    action_items: List[ActionItemSchema]
    final_narrative_report: str

    class Config:
        extra = "forbid"

    @model_validator(mode="after")
    def validate_month_format(self):
        if len(self.month) != 7 or self.month[4] != "-":
            raise ValueError("month must be in format YYYY-MM")
        return self

    @model_validator(mode="after")
    def validate_bucket_coverage(self):
        buckets = [d.bucket for d in self.computed_deltas]
        expected = {
            "Essentials",
            "Discretionary",
            "Work & Growth",
            "Debt Repayment",
            "Goal Based Savings",
            "Miscellaneous",
        }

        if set(buckets) != expected:
            raise ValueError(
                f"computed_deltas must contain all buckets exactly once. "
                f"Expected={expected}, Found={set(buckets)}"
            )

        if len(buckets) != 6:
            raise ValueError("computed_deltas must contain exactly 6 bucket entries")

        return self
