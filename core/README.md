# Master Agent (Core)

**Status**: Active

The **Master Agent** is the central orchestrator of FinSense AI. It uses a high-intelligence LLM to interpret varied user queries and route them to one of the specialized sub-agents. It ensures that the user's intent is correctly classified and the appropriate downstream logic is triggered.

## Architecture

![Master Agent Graph](master_agent.png)

### Routing Flow (Simplified)

```mermaid
graph TD
  Start([User Query]) --> Classify[Master Agent Classifier]
  Classify -->|Bookkeeper| Bookkeeper[Bookkeeper Agent]
  Classify -->|Brain| Brain[Brain Agent]
  Classify -->|Non-Finance| Deny[Return Denial Message]
  Bookkeeper --> Store[Store History]
  Brain --> Store
  Deny --> Store
  Store --> End([End])
```

## Routing Logic

The Master Agent classifies user input and routes ONLY to the Brain or Bookkeeper agents.
Non-finance requests are denied with a short message.

1.  **BOOKKEEPER**: Transaction logging or categorization (income or expense).
  *   *Example*: "Spent 500 on lunch." / "Salary credited 50,000."
2.  **BRAIN**: General financial knowledge and advice queries.
  *   *Example*: "How do I start investing?"
3.  **NON-FINANCE**: Denied with a short, polite message.
  *   *Example*: "Write me a poem."

Note: The Bookkeeper pipeline triggers Budget Engine and Foundation internally after logging a transaction.

## Sample Run

### Input
`"I paid 1200 for dinner with friends"`

### Output
```json
{
  "status": "success",
  "user_id": "test_user",
  "response": "Agent processed query for test_user: I paid 1200 for dinner with friends model response: Logged Expense: dinner with friends | Dining & Socializing | $1200.0"
}
```
