# Budget Engine

## Overview
The **Budget Engine** serves as the deterministic calculation core of FinSense AI. Unlike the other LLM-driven agents, the Budget Engine focuses on pure mathematical analysis. It is responsible for normalizing transaction data, calculating actual spending against allocated budgets, and generating quantitative insights that feed into the Compass and Foundation agents.

It ensures that all financial advice is grounded in accurate, real-time data.

## Workflow

The engine follows a linear calculation pipeline:

```mermaid
graph TD
    Start([Start]) --> Init[Initialize State]
    Init --> ProcessTxn[Process Transactions]
    ProcessTxn --> ActualPct[Calculate Actual Percentages]
    ActualPct --> Allocate[Allocate Income]

    Allocate --> Insights[Generate Insights]
    Insights --> Save[Save Insights to DB]
    Save --> End([End])
```

### Calculation Steps:
1.  **Initialize**: Sets up empty buckets for spending tracking.
2.  **Process Transactions**: Iterates through all transactions, summing up amounts by category (e.g., "Housing", "Groceries").
3.  **Calculate Actuals**: Converts absolute spending into percentages of total income.
4.  **Allocate Income**: Determines the ideal monetary capacity for each bucket based on the user's suggested budget plan.
5.  **Generate Insights**: Compares `Actual %` vs `Suggested %`.
    *   **Overspending**: Actual > Suggested + 3%
    *   **Underutilized**: Actual < Suggested - 3%
    *   **On Track**: Within range.

## Input & Output

### Input
The engine accepts a `BudgetState` dictionary:

| Field | Type | Description |
| :--- | :--- | :--- |
| `user_id` | `str` | Unique identifier for the user. |
| `transactions` | `list` | List of normalized transaction objects. |
| `average_income` | `float` | Monthly income. |
| `suggested_percentage` | `dict` | The ideal budget allocation (e.g., {"Essentials": 50, ...}). |

### Output
The engine returns a `BudgetResult`:

| Field | Type | Description |
| :--- | :--- | :--- |
| `total_expense` | `float` | Total expense across the analyzed transactions. |
| `bucket_spend` | `dict` | Total amount spent per bucket (e.g., {"Essentials": 1200}). |
| `actual_percentage` | `dict` | Actual spending as a % of income (e.g., {"Essentials": 45.2}). |
| `insights` | `list` | List of `BudgetInsight` objects detailing status (Over/Under/On Track) for each bucket. |

### Example

#### Input
```json
{
  "user_id": "USR001",
  "average_income": 100000.0,
  "suggested_percentage": {
    "Essentials": 50,
    "Discretionary": 30,
    "Goal Based Savings": 20
  },
  "transactions": [
    {
      "amount": 20000,
      "broader_category": "Essentials",
      "type": "debit"
    }
  ]
}
```

#### Output
```json
{
  "total_expense": 20000.0,
  "bucket_spend": {
    "Essentials": 20000.0
  },
  "actual_percentage": {
    "Essentials": 20.0
  },
  "insights": [
    {
      "bucket": "Essentials",
      "suggested_pct": 50,
      "actual_pct": 20.0,
      "status": "Underutilized",
      "capacity": 50000.0
    }
  ]
}
```

## Data Persistence
The engine automatically saves a snapshot of the monthly insights to the `monthly_budget_report` collection in MongoDB, creating a historical record of the user's financial performance.
