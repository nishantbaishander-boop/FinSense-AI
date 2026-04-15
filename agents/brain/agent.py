import os
import sys

from dotenv import load_dotenv
from langchain_core.messages import SystemMessage
from langchain_tavily import TavilySearch
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from agents.brain.schemas import AgentState
from utils.llm_factory import get_llm

# Local imports
try:
    from .prompts import SYSTEM_PROMPT
except (ImportError, ValueError):
    from prompts import SYSTEM_PROMPT  # type: ignore[no-redef]

load_dotenv()


class BrainAgent:
    def __init__(self):
        # 2. Define Tools and LLM
        self.tools = [TavilySearch(api_key=os.getenv("TAVILY_API_KEY"))]
        self.llm = get_llm("BRAIN")
        self.llm_with_tools = self.llm.bind_tools(self.tools)

        # Build the graph
        self.graph = self._build_graph()

    def _agent_node(self, state: AgentState):
        print("BRAIN USER ID: ", state["user_id"])
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = self.llm_with_tools.invoke(messages)
        return {"messages": [response]}

    def _build_graph(self):
        # 4. Build Graph
        workflow = StateGraph(AgentState)
        workflow.add_node("agent", self._agent_node)
        workflow.add_node("tools", ToolNode(self.tools))

        workflow.add_edge(START, "agent")
        workflow.add_conditional_edges("agent", tools_condition)
        workflow.add_edge("tools", "agent")

        # 5. Compile
        return workflow.compile()


# Export the compiled graph for backwards compatibility
brain_agent_instance = BrainAgent()
brain_agent = brain_agent_instance.graph
