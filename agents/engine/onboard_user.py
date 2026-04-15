from typing import Dict, Any
import json
from agents.engine.schemas import SuggestedBudget
from utils.llm_factory import get_llm
from utils.database import allocated_budget
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, AIMessage
from agents.engine.prompts import SYSTEM_PROMPT
from datetime import datetime


def can_update_budget_this_month(last_updated: datetime) -> bool:
    """
    Returns True if user is allowed to update budget this month
    """
    now = datetime.utcnow()

    if not last_updated:
        return True

    return not (last_updated.year == now.year and last_updated.month == now.month)


def parse_llm_json(content: str) -> Dict[str, Any]:
    """
    Safely parses JSON from LLM responses, stripping potential markdown blocks.
    """
    try:
        # Strip markdown code blocks if present
        clean_content = content.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_content)
    except Exception as e:
        print(f"Error parsing LLM JSON: {e}\nRaw content: {content}")
        return {}


# -------------------------------------------------------------------
# LLM-based Suggested Budget Generator (ONBOARDING ONLY)
# -------------------------------------------------------------------


def generate_suggested_budget_onboarding(
    user_id: str, average_income: float, financial_goal: str, llm: BaseChatModel
) -> SuggestedBudget:
    """
    One-time onboarding function.

    Priority order:
    1. Critical goal-based rules (debt, emergency, house)
    2. Lifestyle / growth goals
    3. Income-based safety rules
    4. LLM fallback (edge cases)
    """

    goal = financial_goal.lower()

    # -------------------------------------------------
    # RULE 1: Heavy debt / EMI focused user
    # -------------------------------------------------
    if any(k in goal for k in ["debt", "loan", "emi", "credit card"]):
        base_budget = {
            "Essentials": 45,
            "Debt Repayment": 30,
            "Discretionary": 10,
            "Goal Based Savings": 10,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 2: Emergency fund creation
    # -------------------------------------------------
    if any(k in goal for k in ["emergency", "rainy day", "contingency"]):
        base_budget = {
            "Essentials": 50,
            "Goal Based Savings": 25,  # Emergency Fund lives here
            "Debt Repayment": 10,  # Insurance premiums etc.
            "Discretionary": 10,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 3: Home / property purchase
    # -------------------------------------------------
    if any(k in goal for k in ["home", "house", "flat", "property"]):
        base_budget = {
            "Essentials": 40,
            "Goal Based Savings": 30,  # Down payment fund
            "Debt Repayment": 10,  # EMI prep / insurance
            "Discretionary": 15,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 4: Travel / lifestyle goal
    # -------------------------------------------------
    if any(k in goal for k in ["travel", "vacation", "trip", "honeymoon"]):
        base_budget = {
            "Essentials": 45,
            "Goal Based Savings": 20,  # Travel fund
            "Discretionary": 20,  # Dining, leisure
            "Work & Growth": 10,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 5: Career / education / upskilling
    # -------------------------------------------------
    if any(
        k in goal for k in ["education", "course", "upskill", "career", "certification"]
    ):
        base_budget = {
            "Essentials": 45,
            "Work & Growth": 20,  # Courses, SaaS, tools
            "Goal Based Savings": 15,
            "Discretionary": 15,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 6: Wealth building / investing mindset
    # -------------------------------------------------
    if any(
        k in goal for k in ["invest", "wealth", "retire", "fire", "financial freedom"]
    ):
        base_budget = {
            "Essentials": 40,
            "Goal Based Savings": 30,  # SIPs, long-term investing
            "Work & Growth": 10,
            "Discretionary": 15,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 7: Low income protection mode
    # -------------------------------------------------
    if average_income < 30000:
        base_budget = {
            "Essentials": 55,
            "Goal Based Savings": 20,
            "Work & Growth": 10,
            "Discretionary": 10,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # RULE 8: High income optimizer
    # -------------------------------------------------
    if average_income > 150000:
        base_budget = {
            "Essentials": 35,
            "Goal Based Savings": 30,
            "Work & Growth": 15,
            "Discretionary": 15,
            "Miscellaneous": 5,
        }
        return SuggestedBudget(
            user_id=user_id,
            average_income=average_income,
            financial_goal=financial_goal,
            category_percentage=base_budget,
        )

    # -------------------------------------------------
    # FALLBACK: LLM-driven (edge cases only)
    # -------------------------------------------------

    human = HumanMessage(
        content=(
            f"User average monthly income: {average_income}\n"
            f"Financial goal: {financial_goal}\n\n"
            "Return ONLY valid JSON."
        )
    )

    response: AIMessage = llm.invoke([SYSTEM_PROMPT, human])
    category_pct = parse_llm_json(response.content)

    return SuggestedBudget(
        user_id=user_id,
        average_income=average_income,
        financial_goal=financial_goal,
        category_percentage=category_pct,
    )


def onboard_user(
    user_id: str, average_income: float, financial_goal: str
) -> Dict[str, Any]:
    llm = get_llm("ENGINE")

    existing_record = allocated_budget.find_one({"user_id": user_id})

    # 🚫 Monthly update check
    if existing_record:
        last_updated = existing_record.get("updated_at")

        if last_updated and not can_update_budget_this_month(last_updated):
            return {
                "message": "Budget can only be updated once per month",
                "user_id": user_id,
                "last_updated": last_updated,
            }

    # ✅ Generate new budget
    suggested_budget = generate_suggested_budget_onboarding(
        user_id=user_id,
        average_income=average_income,
        financial_goal=financial_goal,
        llm=llm,
    )

    if hasattr(suggested_budget, "dict"):
        suggested_budget = suggested_budget.dict()

    now = datetime.utcnow()

    document = {
        "user_id": user_id,
        "average_income": average_income,
        "financial_goal": financial_goal,
        "allocated_budget": suggested_budget,
        "updated_at": now,
        "created_at": existing_record.get("created_at", now)
        if existing_record
        else now,
    }

    allocated_budget.update_one({"user_id": user_id}, {"$set": document}, upsert=True)

    return {
        "message": "Budget created/updated successfully",
        "user_id": user_id,
        "allocated_budget": suggested_budget,
        "updated_at": now,
    }


def get_allocated_budget(user_id: str):
    return allocated_budget.find_one({"user_id": user_id})
