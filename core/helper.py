from datetime import datetime
from typing import List, Tuple, Any, Mapping

from langchain_core.messages import AIMessage, HumanMessage, BaseMessage
from utils.database import history_collection


# ============================================================
# 2. Converstaion PERSISTENCE
# ============================================================
def save_conversation(
    user_id: str,
    user_query: str,
    ai_response: str,
    keep_last: int = 2,
) -> None:
    """
    Save a conversation and keep ONLY last `keep_last` conversations per user.
    """

    # Insert new conversation
    history_collection.insert_one(
        {
            "user_id": user_id,
            "user_query": user_query,
            "ai_response": ai_response,
            "created_at": datetime.utcnow(),
        }
    )

    # Find ids to keep
    docs_to_keep = (
        history_collection.find({"user_id": user_id}, {"_id": 1})
        .sort("created_at", -1)
        .limit(keep_last)
    )

    keep_ids = [doc["_id"] for doc in docs_to_keep]

    # Delete older conversations
    history_collection.delete_many(
        {
            "user_id": user_id,
            "_id": {"$nin": keep_ids},
        }
    )


def fetch_last_n_conversations(
    user_id: str,
    limit: int = 2,
) -> List[BaseMessage]:
    """
    Fetch last N user+AI conversation pairs.
    Returns oldest → newest.
    """

    docs = (
        history_collection.find({"user_id": user_id})
        .sort("created_at", -1)
        .limit(limit)
    )

    rows = list(docs)[::-1]  # reverse → oldest → newest

    history_messages: List[BaseMessage] = []
    for row in rows:
        history_messages.append(HumanMessage(content=row["user_query"]))
        history_messages.append(AIMessage(content=row["ai_response"]))

    return history_messages


def fetch_last_conversations(
    user_id: str,
    limit: int = 2,
) -> List[Tuple[str, str]]:
    """
    Fetch last N conversations as raw tuples (user_query, ai_response).
    """

    docs = (
        history_collection.find({"user_id": user_id})
        .sort("created_at", -1)
        .limit(limit)
    )

    return [(d["user_query"], d["ai_response"]) for d in docs]


# =====================================================
# LangGraph / LangChain Helper
# =====================================================


def get_ai_human_messages(
    state: Mapping[str, Any],
) -> Tuple[List[AIMessage], List[HumanMessage]]:
    """
    Extract AIMessage and HumanMessage objects from state['messages'].
    """

    messages = state.get("messages", [])

    ai_messages = [m for m in messages if isinstance(m, AIMessage)]
    human_messages = [m for m in messages if isinstance(m, HumanMessage)]

    return ai_messages, human_messages
