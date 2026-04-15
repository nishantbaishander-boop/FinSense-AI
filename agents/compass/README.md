# Compass Agent

## Overview
The **Compass Agent** acts as FinSense AI's advanced financial analyst. Unlike the Bookkeeper Agent which handles daily transactions, the Compass Agent is designed for **deep, periodic analysis**. It generates comprehensive monthly financial reports by evaluating spending patterns, detecting anomalies, and providing strategic advice.

The implementation has two layers:
1. **Deterministic Budget Graph**: Produces a structured, rule-based analysis (`final_report`).
2. **LLM Post-Processor**: Enhances narrative, reallocation suggestions, and summaries while keeping computed fields locked.

Key capabilities include:
*   **Budget Variance Analysis**: Comparing actual spending against allocated budgets.
*   **Fraud Detection**: Identifying high-value or unusual transactions.
*   **Subscription Intelligence**: Detecting recurring payments and suggesting cancellations for unused services.
*   **Smart Reallocation**: Proposing adjustments to budget allocations based on spending reality.
*   **Financial Scoring**: Calculating a holistic financial health score.

## Agent Workflow

The agent follows a rigorous analytical pipeline:

```mermaid
graph TD
    Start([Start]) --> Validate[Validate Input Node]
    Validate --> SplitTxn[Split Transactions by Month]
    SplitTxn --> ComputeDeltas[Compute Budget Deltas]
    ComputeDeltas --> RedFlags[Detect Bucket Red Flags]

    RedFlags --> Recurring[Detect Recurring Transactions]
    Recurring --> ActiveRecurring[Detect Active Recurring This Month]
    ActiveRecurring --> Subscriptions[Detect Unnecessary Subscriptions]

    Subscriptions --> Overspending[Analyze Overspending Transactions]
    Overspending --> Fraud[Detect Fraud Anomalies]
    Fraud --> Savings[Analyze Savings Impact]

    Savings --> Score[Generate Financial Score]
    Score --> Nudges[Generate Nudges]
    Nudges --> Report[Generate Final Report]
    Report --> End([End])
```

### Key Analytical Steps:
1.  **Budget Deltas**: Calculates deviations between `suggested_pct` and `actual_pct` for each budget bucket.
2.  **Red Flags**: Identifies critical issues like "Essentials Too Low" or "Extreme Bucket Dominance".
3.  **Subscription Detection**: Uses pattern matching to find recurring charges (e.g., Netflix, Spotify).
4.  **Fraud Detection**: Flags transactions that are unusually high relative to income or standard behavior.
5.  **Smart Reallocation**: Suggests moving funds from underutilized buckets to overspent ones.

## Input & Output

### Input (Deterministic Budget Graph)
The graph accepts a `BudgetAgentState` dictionary containing:

| Field | Type | Description |
| :--- | :--- | :--- |
| `user_id` | `str` | Unique identifier for the user. |
| `month` | `str` | The target month for analysis (YYYY-MM). |
| `income` | `float` | Monthly income. |
| `savings_balance` | `float` | Current total savings. |
| `insights_doc` | `dict` | Suggested budget insights (bucket, suggested_pct, spent). |
| `transactions` | `list` | Full transaction history (graph splits by month). |

Typical usage uses `create_payload(user_id, month)` or `run_budget_graph(user_id, month)` to build this state from MongoDB.

### Output (Deterministic Budget Graph)
The graph writes a `final_report` field in state containing:

| Field | Type | Description |
| :--- | :--- | :--- |
| `computed_deltas` | `list` | Budget deltas for each bucket. |
| `bucket_redflags` | `list` | Bucket-level red flags. |
| `recurring_transactions_all_time` | `list` | Recurring transactions across history. |
| `active_recurring_this_month` | `list` | Recurring transactions active this month. |
| `subscriptions_detected` | `list` | Subscription-like recurring charges. |
| `overspending_transaction_analysis` | `dict` | Top transactions contributing to overspending. |
| `fraud_alerts` | `list` | Anomaly and fraud alerts. |
| `savings_impact` | `dict` | Cashflow impact and risk level. |
| `financial_score` | `float` | 0-100 score representing financial health. |
| `nudges` | `list` | Deterministic nudges. |
| `summary` | `dict` | Summary statistics for the month. |

### Output (LLM Post-Processor)
The post-processor returns a `BudgetAnalysisGraphOutputSchema` which includes:

| Field | Type | Description |
| :--- | :--- | :--- |
| `financial_score` | `float` | 0-100 score representing financial health. |
| `computed_deltas` | `list` | Detailed breakdown of budget vs. actuals per category. |
| `nudges` | `list` | Actionable advice strings (e.g., "Reduce Discretionary spending by ₹500"). |
| `smart_reallocation_plan` | `list` | Suggestions to rebalance budget percentages. |
| `fraud_alerts` | `list` | Potential fraudulent transactions flagged. |
| `subscriptions_detected` | `list` | Recurring subscriptions found. |
| `executive_summary` | `dict` | High-level summary including `overall_health`, `key_findings`, and `major_risks`. |

### Example

#### Input
```json
{
  "user_id": "USR001",
  "month": "2026-01",
  "income": 120000,
  "savings_balance": 500000,
  "transactions": [ ... ]
}
```

#### Output
```json
{
  "user_id": "USR001",
  "month": "2026-01",
  "financial_score": 72.5,
  "executive_summary": {
    "overall_health": "Good",
    "key_findings": [
      "Savings rate is healthy at 25%",
      "Discretionary spending exceeded budget by 15%"
    ]
  },
  "nudges": [
    "Consider reducing 'Dining Out' expenses next month to boost savings.",
    "Great job hitting your investment goals!"
  ],
  "smart_reallocation_plan": [
    {
      "bucket": "Discretionary",
      "current_pct": 35,
      "suggested_pct": 30,
      "reason": "Consistently overspending relative to plan."
    }
  ]
}
```

## Schemas
The agent strictly adheres to Pydantic schemas defined in `agents.py` to ensure reliable JSON outputs for frontend consumption.
