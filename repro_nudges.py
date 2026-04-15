import sys
import os
from langchain_core.messages import HumanMessage

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from core.master_agent import master_agent


def test_nudges():
    user_id = "test_user_nudges"
    config = {"configurable": {"thread_id": user_id}}

    # This transaction is crafted to potentially trigger a nudge/recommendation
    # depending on the foundation agent's rules.
    # Non-essential category + possibly high amount or frequency (simulated by repeated similar calls if needed)

    print("\n--- Sending Transaction 1 (Setup) ---")
    query1 = "Spent 500 on dinner with friends"
    output1 = master_agent.invoke({"messages": [HumanMessage(content=query1)]}, config)
    print("Agent Response 1:\n", output1["messages"][-1].content)

    print("\n--- Sending Transaction 2 (Trigger) ---")
    # Same category, might trigger frequency check if rules logic allows immediate update
    query2 = "Spent 1200 on drinks"
    output2 = master_agent.invoke({"messages": [HumanMessage(content=query2)]}, config)
    print("Agent Response 2:\n", output2["messages"][-1].content)

    print("\n--- Sending Transaction 3 (Trigger Aggressive) ---")
    query3 = "Spent 3000 on clubbing"
    output3 = master_agent.invoke({"messages": [HumanMessage(content=query3)]}, config)
    print("Agent Response 3:\n", output3["messages"][-1].content)


if __name__ == "__main__":
    test_nudges()
