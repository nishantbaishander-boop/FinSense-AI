from pydantic import BaseModel, Field
from typing import Literal

# -------------------------------------------------
# 1. DATA SCHEMAS
# -------------------------------------------------


from typing import Optional, TypedDict, Union, Dict, Any, List


class AgentState(TypedDict):
    """
    Shared state passed across LangGraph nodes.

    Fields are incrementally populated as the graph executes.
    """

    raw_input: str  # Original user transaction text
    user_id: str  # User identifier
    date: str | None  # Optional reference date
    transaction_type: Literal["EXPENSE", "INCOME"]  # Determined intent
    structured_data: Union["ExpenseEntry", "IncomeEntry"]  # Parsed structured output
    transaction_doc: Dict[str, Any] | None  # Logged transaction document

    # Budget Graph State
    transactions: List[Any]
    average_income: float
    suggested_percentage: Dict[str, Any]
    bucket_spend: Dict[str, float]
    total_expense: float
    actual_percentage: Dict[str, float]
    bucket_capacity: Dict[str, float]
    insights: List[Any]

    # Foundation Graph State
    allocation_insights: Dict[str, Any]
    new_transaction: Dict[str, Any]
    user_memory: Dict[str, Any]
    diff_percentage: Dict[str, float]
    allocation_flags: Dict[str, Dict[str, Any]]
    overspent_categories: List[str]
    overspent_transactions: Dict[str, List[dict]]
    nudges: List[Dict[str, str]]
    recommendations: Dict[str, str]
    memory_updates: List[Any]


class ExpenseEntry(BaseModel):
    item: str = Field(description="The specific name of the item or service")
    amount: float = Field(description="Numerical cost of the expense")
    date: str = Field(
        description="The date of the transaction in YYYY-MM-DD format. Use the date mentioned in the input, or default to today's date if not specified."
    )

    category: Literal[
        # --- Fixed & Variable Essentials ---
        "Housing & Utilities",  # Rent/Mortgage, Electricity, Water, Gas
        "Household & Groceries",  # Supermarket runs, toiletries
        "Health & Wellness",  # Gym, Meds, Insurance
        "Commute & Transportation",  # Uber, Petrol, Tolls
        # --- Discretionary (Wants) ---
        "Dining & Socializing",  # Restaurants, cafes, parties
        "Entertainment & Subscriptions",  # Netflix, Spotify, Hobbies
        "Travel & Leisure",  # Trips, hotels, flights
        "Shopping & Impulse",  # Clothing, gadgets
        # --- Professional & Business ---
        "Professional Growth",  # Courses, certifications, books
        "SaaS & Digital Infrastructure",  # ChatGPT, AWS, APIs
        "Tax-Deductible Business",  # Office supplies, hardware
        # --- Debt Repayment ---
        "Debt Repayment",  # Credit card bills, personal loans
        "EMI & Installments",  # Home loan EMI, car EMI, phone EMI
        "Insurance Premiums",  # Life, health, vehicle insurance
        # --- Goal Based Savings ---
        "Goal-Based Savings",  # House fund, travel fund, wedding fund
        "Investments & Long-Term Savings",  # SIPs, stocks, mutual funds
        "Emergency Fund",  # Pure contingency savings
        # --- Social & Misc ---
        "Gifts & Charity",  # Donations, gifts
        "Other",  # Outliers
    ] = Field(description="The primary classification for this expense")

    payment_method: Literal["Credit Card", "UPI/Debit", "Cash", "Other"] = Field(
        default="Other", description="The mode of payment"
    )

    justification: str = Field(
        description="Brief reason for this classification, especially for discretionary vs financial splits"
    )

    # Optional but powerful for goal tracking
    goal_name: Optional[str] = Field(
        default=None,
        description="Name of the financial goal if this expense is goal-based (e.g., 'Goa Trip', 'House Down Payment')",
    )

    # High-Level Grouping
    broader_category: Literal[
        "Essentials",  # Survival needs
        "Discretionary",  # Wants & lifestyle
        "Work & Growth",  # Career & tools
        "Debt Repayment",  # Debt, EMI, insurance
        "Goal Based Savings",  # Goal-based savings & investments
        "Miscellaneous",
    ] = Field(description="The high-level budget bucket")


class IncomeEntry(BaseModel):
    """
    Structured representation of an INCOME transaction.

    This schema is used when money flows INTO the user's account.
    """

    source: str = Field(
        description="Employer, bank, platform, or person providing the income"
    )
    amount: float = Field(description="Numerical amount credited")
    date: str = Field(description="Transaction date in YYYY-MM-DD format")

    income_type: Literal[
        "Salary",
        "Business / Freelance",
        "Interest",
        "Dividend",
        "Refund",
        "Gift",
        "Exceptional Credit",
        "Other",
    ]

    payment_method: Literal["Bank Transfer", "UPI", "Cash", "Other"] = "Bank Transfer"

    justification: str = Field(
        description="Reason explaining why this income type was chosen"
    )
