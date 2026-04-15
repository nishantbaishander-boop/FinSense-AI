import os
import sys
from typing import Annotated

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, add_messages, END
from typing_extensions import TypedDict

from core.prompts import SYSTEM_PROMPT
from core.schema import FinancialRoutingLogic

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from agents.brain.agent import brain_agent
from agents.bookkeeper.agents import bookkeeper_agent

from utils.llm_factory import get_llm
from core.helper import (
    save_conversation,
    get_ai_human_messages,
    fetch_last_n_conversations,
)

# from opik import configure
# from opik.integrations.langchain import OpikTracer

load_dotenv()
# configure()

# ============================================================
# 1. DEFINE STATE (✅ routing moved out of messages)
# ============================================================


class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    route: str | None  # 👈 transient routing control


# ============================================================
# 3. LLM
# ============================================================


class MasterAgent:
    """
    Class-based wrapper for the Master Agent LangGraph workflow.
    """

    def __init__(self):
        self.llm = get_llm("MASTER")
        self.structured_llm = self.llm.with_structured_output(FinancialRoutingLogic)
        self.graph = self._build_graph()

    # ============================================================
    # NODE: MASTER / ROUTER
    # ============================================================

    def _call_model(self, state: State, config):
        """
        ALWAYS runs first for every query.
        Injects last 2 conversations explicitly.
        Computes routing per turn.
        """
        user_id = config.get("configurable", {}).get("thread_id", "unknown_user")

        # ------------------------------------------------
        # 1️⃣ Fetch last 2 conversations from DB
        # ------------------------------------------------
        history_messages = fetch_last_n_conversations(
            user_id=user_id,
            limit=2,
        )

        # ------------------------------------------------
        # 2️⃣ Identify current user query
        # ------------------------------------------------
        last_human = next(
            (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
            None,
        )
        user_query = last_human.content if last_human else ""

        # ------------------------------------------------
        # 3️⃣ Build final message stack
        # ------------------------------------------------
        messages = (
            [SystemMessage(content=SYSTEM_PROMPT)]
            + history_messages  # 👈 injected memory
            + state["messages"]  # 👈 current turn only
        )

        response = self.structured_llm.invoke(messages)

        content = response.message if response.message else response.reasoning

        ai_msg = AIMessage(
            content=content,
            additional_kwargs={"structured_output": response.model_dump()},
        )

        # ------------------------------------------------
        # 4️⃣ Explicit per-turn routing
        # ------------------------------------------------
        route = None
        if response.is_finance_related:
            route = response.selected_agent  # "Brain" | "Bookkeeper"

        return {
            "messages": [ai_msg],
            "route": route,
            "last_user_query": user_query,
        }

    # ============================================================
    # NODE: STORE HISTORY (✅ resets transient state)
    # ============================================================

    def _store_history(self, state: State, config):
        user_id = config.get("configurable", {}).get("thread_id", "unknown_user")

        ai_msgs, user_queries = get_ai_human_messages(state)
        last_ai_msg = ai_msgs[-1].content
        last_user_query = user_queries[-1].content

        if last_user_query and last_ai_msg:
            save_conversation(
                user_id=user_id,
                user_query=last_user_query,
                ai_response=last_ai_msg,
            )

        # ✅ RESET ROUTING AFTER TURN
        return {"route": None}

    # ============================================================
    # NODE: BRAIN AGENT
    # ============================================================

    def _call_brain_agent(self, state: State, config):
        user_id = config.get("configurable", {}).get("thread_id", "unknown_user")
        response = brain_agent.invoke({**state, "user_id": user_id})
        return {"messages": [response["messages"][-1]]}

    # ============================================================
    # NODE: BOOKKEEPER AGENT
    # ============================================================

    def _call_bookkeeper_agent(self, state: State, config):
        user_input = state["messages"][-2].content
        user_id = config.get("configurable", {}).get("thread_id", "unknown_user")

        # In single orchestration, bookkeeper runs the whole pipeline:
        # Bookkeeper -> Budget -> Foundation
        response_state = bookkeeper_agent.invoke(
            {"raw_input": user_input, "user_id": user_id}
        )

        structured_data = response_state.get("structured_data")

        if structured_data:
            if hasattr(structured_data, "item"):
                # Expense Entry
                summary = (
                    f"Logged Expense: {structured_data.item} | "
                    f"{structured_data.category} | ₹{structured_data.amount}"
                )
                if structured_data.broader_category:
                    summary += f" ({structured_data.broader_category})"

            elif hasattr(structured_data, "source"):
                # Income Entry
                summary = (
                    f"Logged Income: {structured_data.source} | "
                    f"{structured_data.income_type} | ₹{structured_data.amount}"
                )
            else:
                # Fallback
                summary = f"Logged Transaction: ${structured_data.amount}"

            # --- NEW: Extract Nudges & Recommendations ---
            nudges = response_state.get("nudges", [])
            recommendations = response_state.get("recommendations", {})

            if nudges:
                summary += "\n\n🔔 **Nudges:**"
                for nudge in nudges:
                    summary += f"\n- {nudge.get('message', '')}"

            if recommendations:
                summary += "\n\n💡 **Recommendations:**"
                for cat, msg in recommendations.items():
                    summary += f"\n- **{cat}**: {msg}"
            # ---------------------------------------------

        else:
            summary = "Failed to log expense."

        return {"messages": [AIMessage(content=summary)]}

    # ============================================================
    # ROUTER (✅ NO MESSAGE INSPECTION)
    # ============================================================

    def _route_request(self, state: State):
        """
        Routes ONLY using explicit control state.
        Guaranteed to be per-query.
        """
        route = state.get("route")

        if route == "Brain":
            return "brain_agent"

        if route == "Bookkeeper":
            return "bookkeeper_agent"

        return END

    # ============================================================
    # GRAPH
    # ============================================================

    def _build_graph(self):
        workflow = StateGraph(State)

        workflow.add_node("agent", self._call_model)
        workflow.add_node("brain_agent", self._call_brain_agent)
        workflow.add_node("bookkeeper_agent", self._call_bookkeeper_agent)
        workflow.add_node("store_history", self._store_history)

        # ✅ ALWAYS START HERE
        workflow.set_entry_point("agent")

        workflow.add_conditional_edges(
            "agent",
            self._route_request,
            {
                "brain_agent": "brain_agent",
                "bookkeeper_agent": "bookkeeper_agent",
                END: "store_history",
            },
        )

        workflow.add_edge("brain_agent", "store_history")
        workflow.add_edge("bookkeeper_agent", "store_history")
        workflow.add_edge("store_history", END)

        return workflow.compile()


_engine = MasterAgent()
master_agent = _engine.graph
