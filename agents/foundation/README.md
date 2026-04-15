# Foundation Agent

## Overview
The **Foundation Agent** serves as the behavioral tracking system of FinSense AI. It focuses on long-term habit formation and financial discipline. By maintaining a persistent memory of user behaviors, it can detect "spending creeps" (gradually increasing expenses in non-essential categories) and provide timely, context-aware nudges.

Key features:
*   **Habit Tracking**: Identifies recurring spending behaviors (e.g., "Frequent coffee runs").
*   **Memory Persistence**: Stores habits in MongoDB to track changes over time.
*   **Allocation Health**: Monitors if the user is sticking to their recommended budget percentages.
*   **Behavioral Nudges**: Generating positive reinforcement (green flags) or corrective warnings (red flags).

## Agent Workflow

The agent uses a memory-augmented graph workflow:

```mermaid
graph TD
    Start([Start]) --> AllocDiff[Allocation Diff Node]
    AllocDiff --> AllocHealth[Allocation Health Node]
    AllocHealth --> Patterns[Monthly Category Pattern Node]
    Patterns --> Extract[Extract Transactions Node]

    Extract --> MemoryAnalysis[Memory Analysis Node]
    MemoryAnalysis --> UpdateMemory[Update User Memory Node]
    UpdateMemory --> Persist[Persist to MongoDB]
    Persist --> End([End])
```

### Analytical Steps:
1.  **Allocation Diff**: Compares actual spending% vs. suggested% for each budget bucket.
2.  **Allocation Health**: Generates immediate flags for significant deviations (e.g., under-saving).
3.  **Monthly Patterns**: Detects high-frequency spending in non-essential categories (more than 2 times/month).
4.  **Memory Analysis**: Uses an LLM to compare current behavior against historical habits. If a bad habit persists or worsens, its severity is escalated.
5.  **Persist**: Saves updated memory and nudges to the database.

## Input & Output

### Input
The agent accepts a `BudgetState` dictionary:

| Field | Type | Description |
| :--- | :--- | :--- |
| `allocation_insights` | `dict` | Output from the Budget Engine (actual vs suggested). |
| `transactions` | `list` | List of recent transactions. |
| `new_transaction` | `dict` | The specific transaction triggering this run. |
| `user_memory` | `dict` | Historical habit data loaded from the database. |

### Output
The agent updates the `BudgetState` with:

| Field | Type | Description |
| :--- | :--- | :--- |
| `diff_percentage` | `dict` | Actual vs suggested allocation gap per bucket. |
| `allocation_flags` | `dict` | Bucket-level flags with severity and status. |
| `overspent_categories` | `list` | Buckets flagged as overspent. |
| `nudges` | `list` | Behavioral nudges (Green/Red flags). |
| `recommendations` | `dict` | Specific advice for categories. |
| `memory_updates` | `list` | Changes to user habits (new habits or severity updates). |
| `user_memory` | `dict` | Updated user habit memory (after merge). |

### Example

#### Input
```json
{
  "allocation_insights": {
    "insights": [
      {
        "bucket": "Discretionary",
        "actual_percentage": 25,
        "suggested_percentage": 10,
        "status": "Overutilized"
      }
    ]
  },
  "new_transaction": {
    "item": "Coffee",
    "amount": 350,
    "category": "Dining & Socializing"
  },
  "user_memory": {
    "user_id": "USR001",
    "habits": [
      {
        "habit": "Dining & Socializing::MONTHLY_FREQUENCY",
        "severity": "medium",
        "occurrences": 3
      }
    ]
  }
}
```

#### Output
```json
{
  "nudges": [
    {
      "type": "RED_FLAG",
      "bucket": "Discretionary",
      "message": "High frequency spending detected in 'Dining & Socializing' this month."
    }
  ],
  "memory_updates": [
    {
      "habit": "Dining & Socializing::MONTHLY_FREQUENCY",
      "severity": "high",
      "occurrences": 4,
      "last_seen": "2026-02-07T..."
    }
  ]
}
```

## Schemas
*   **HabitMemory**: Tracks `category`, `habit`, `occurrences`, `severity`, and `last_seen`.
*   **UserMemory**: Aggregates all habits for a user.
