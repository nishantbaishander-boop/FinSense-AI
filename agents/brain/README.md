# Brain Agent

## Overview
The **Brain Agent** serves as the general financial knowledge expert within FinSense AI. While other agents focus on personalized user data, the Brain Agent is equipped to handle broad financial queries, market trends, and educational topics. It leverages external search tools (Tavily) to provided up-to-date and accurate information.

Use cases include:
*   "What are the current tax brackets for 2026?"
*   "Explain the difference between a Roth IRA and a 401k."
*   "What is the current inflation rate?"

## Agent Workflow

The agent utilizes a tool-calling graph:

```mermaid
graph TD
    Start([Start]) --> Agent[LLM Agent Node]
    Agent -->|Call Tool| Tools[Tool Node (Tavily Search)]
    Tools --> Agent
    Agent -->|Final Answer| End([End])
```

### Workflow Steps:
1.  **Agent Node**: The LLM receives the user's query and context. It decides whether to answer directly (if it knows the answer) or call a tool.
2.  **Tool Node**: Executes the requested tool (e.g., performing a web search via Tavily).
3.  **Loop**: The tool output is fed back to the Agent Node, which synthesizes the information. This loop continues until a final answer is generated.

## Input & Output

### Input
The agent accepts an `AgentState` dictionary:

| Field | Type | Description |
| :--- | :--- | :--- |
| `user_id` | `str` | Unique identifier for the user (for potential context). |
| `messages` | `list` | A list of message objects (System, Human) representing the conversation history. Uses LangChain `BaseMessage` types. |

### Output
The agent returns an updated `AgentState`:

| Field | Type | Description |
| :--- | :--- | :--- |
| `messages` | `list` | The updated message history, ending with the AI's response. |

### Example

#### Input
```json
{
  "user_id": "USR001",
  "messages": [
    {
      "role": "user",
      "content": "What is the current inflation rate in India?"
    }
  ]
}
```

#### Output
```json
{
  "messages": [
    {
      "role": "user",
      "content": "What is the current inflation rate in India?"
    },
    {
      "role": "assistant",
      "content": "As of the latest data from January 2026, India's retail inflation based on CPI is approximately 5.1%."
    }
  ]
}
```

## Tools
*   **Tavily Search**: Used to retrieve real-time information from the web. Requires `TAVILY_API_KEY` in the environment.
