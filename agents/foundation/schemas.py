from typing import Dict, List, TypedDict, Any
from datetime import datetime
from typing_extensions import NotRequired
from pydantic import BaseModel, Field

# =====================================================
# 1. PYDANTIC SCHEMAS (STRICT LLM OUTPUT)
# =====================================================


class HabitLLMOutput(BaseModel):
    """
    Structured output expected from LLM for habit escalation.
    """

    habit: str = Field(..., description="Exact habit signature")
    severity: str = Field(..., pattern="^(low|medium|high)$")
    user_message: str = Field(..., min_length=5)


# =====================================================
# 2. PERSISTENT MEMORY MODELS (DB-FRIENDLY)
# =====================================================


class HabitMemory(TypedDict):
    """
    Represents a recurring spending habit for a user.
    Stored persistently in DB.
    """

    category: str
    habit: str
    occurrences: int
    severity: str  # low | medium | high
    last_seen: str
    monthly_spend: float


class UserMemory(TypedDict):
    """
    Persistent user memory loaded from DB on each run.
    """

    user_id: str
    habits: List[HabitMemory]
    updated_at: NotRequired[datetime]


# =====================================================
# 3. GRAPH STATE
# =====================================================


class BudgetState(TypedDict):
    """
    Shared mutable state passed across LangGraph nodes.
    """

    # Inputs
    allocation_insights: Dict[str, Any]
    transactions: List[dict]
    new_transaction: dict
    user_memory: UserMemory

    # Derived
    diff_percentage: Dict[str, float]
    allocation_flags: Dict[str, Dict[str, Any]]
    overspent_categories: List[str]
    overspent_transactions: Dict[str, List[dict]]

    # Outputs
    nudges: List[Dict[str, str]]
    recommendations: Dict[str, str]
    memory_updates: List[HabitMemory]
