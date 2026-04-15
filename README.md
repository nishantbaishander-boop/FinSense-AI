# 🪙 FinSense AI

**FinSense AI** is a sophisticated **multi-agent financial intelligence system** designed to serve as your personal CFO. It goes beyond simple expense tracking by analyzing your financial behavior, allocating budgets dynamically, and providing actionable insights to help you build wealth.

[![OpenAPI Spec](https://img.shields.io/badge/OpenAPI-Swagger-green?logo=openapi-initiative)](swagger.yaml) **[View API Specification](swagger.yaml)**

Built on a **Master-Worker architecture** using [LangGraph](https://langchain-ai.github.io/langgraph/), FinSense AI orchestrates specialized agents to handle complex financial tasks—from logging coffee expenses to detecting subscription creep and projecting savings growth.

---

## 🏗️ Architecture

The system follows a **Hub-and-Spoke** pattern where a central "Master Agent" interprets user intent and routes tasks to specialized sub-agents.

### System Architecture


```mermaid
graph TD
    %% Styling
    classDef interface fill:#e1f5fe,stroke:#01579b,stroke-width:2px;
    classDef agent fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px;
    classDef data fill:#fff3e0,stroke:#ef6c00,stroke-width:2px;
    classDef external fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px;

    %% Interface Layer
    subgraph Interface [Interface Layer]
        User([User / Client])
        API_GW[API Gateway (Flask)]
        API_Entry[API Entry Point]
    end

    %% Intelligence Layer
    subgraph Intelligence [Intelligence Layer]
        direction TB
        Master[Master Agent]
        Bookkeeper[Bookkeeper Agent]
        Brain[Brain Agent]
        Engine[Engine (Budgeting)]
        Foundation[Foundation (Behavior)]
        Onboard[Profile Setup]
        Compass[Compass (Insights)]
        Denial[Non-Finance Query]
        Tavily[Tavily Search]
    end

    %% Data Layer
    subgraph Data [Data Layer]
        DB_Mem[(Conversation Memory)]
        DB_Tx[(Transaction Store)]
        DB_Budget[(Budget Store)]
        DB_Behav[(Behavior Store)]
        DB_Profile[(Profile Store)]
        DB_Insights[(Insights Store)]
    end

    %% Connections - Interface
    User --> API_GW
    API_GW --> API_Entry

    %% Connections - Routing
    API_Entry --> |"Finance Query"| Master
    API_Entry --> |"Setup Profile"| Onboard
    API_Entry --> |"Get Insights"| Compass

    %% Connections - Master Logic
    Master --> |"Knowledge/Advice"| Brain
    Master --> |"Transactions"| Bookkeeper
    Master --> |"Not Finance"| Denial
    Master -.-> |Store History| DB_Mem

    %% Connections - Agents
    Brain --> |Search| Tavily
    Bookkeeper --> |Save Tx| DB_Tx
    Bookkeeper --> |Analyze| Engine
    Engine --> |Save Budget| DB_Budget
    Engine --> |Context| Foundation
    Foundation --> |Nudges| DB_Behav

    %% Connections - Other Modules
    Onboard --> |Save User| DB_Profile
    Compass --> |Fetch & Save| DB_Insights
    Compass -.-> |Read| DB_Tx
    Compass -.-> |Read| DB_Budget

    %% Class Assignment
    class User,API_GW,API_Entry interface;
    class Master,Bookkeeper,Brain,Engine,Foundation,Onboard,Compass,Denial agent;
    class DB_Mem,DB_Tx,DB_Budget,DB_Behav,DB_Profile,DB_Insights data;
    class Tavily external;
```


### 🧠 The Core Agents

1.  **Master Agent (The Orchestrator)**
    *   **Role:** The brain of the operation. It uses a high-intelligence LLM to interpret natural language queries and route them to the correct specialized agent.
  *   **Routing:** Currently routes to **Brain** or **Bookkeeper** only. Other agents are invoked via dedicated endpoints.
  *   **Tech:** LangGraph, structured intent classification.

2.  **Brain Agent (The Analyst)**
    *   **Role:** Handles general financial questions and educational queries (e.g., "What is the 50/30/20 rule?", "How do I save for a house?").
  *   **Tech:** LangChain, tool-calling with Tavily search.

3.  **Bookkeeper Agent (The Scribe)**
    *   **Role:** Parses natural language expense logs into structured transaction data.
    *   **Capabilities:** Extracts Item, Category, Amount, Payment Method, and Date completely from text.
    *   **Example:** "Spent 500 rs on movie tickets via upi" -> `{"amount": 500, "category": "Entertainment", "method": "UPI"}`.

### 🌟 Advanced Agents

4.  **Foundation Agent (The Behaviorist)**
    *   **Role:** Tracks spending habits and provides real-time nudges.
    *   **Features:**
        *   **Habit Formation:** Remembers if you constantly overspend on weekends.
        *   **Nudges:** "You've ordered takeout 3 times this week. Consider cooking?"
        *   **Memory:** Persistent user memory across sessions.

5.  **Engine Agent (The Architect)**
    *   **Role:** Handles the mathematics of budgeting.
    *   **Features:**
        *   **Dynamic Allocation:** Suggests budget splits based on income (e.g., 50% Needs, 30% Wants, 20% Savings).
        *   **Onboarding:** Creates a personalized financial plan when a user first signs up.

6.  **Compass Agent (The Navigator)**
    *   **Role:** Periodic deep-dive analysis (typically monthly).
    *   **Features:**
        *   **Deep Insights:** "You overspent on 'Dining' by 15% this month."
        *   **Subscription Detection:** "You pay for Netflix and Hotstar but haven't used Hotstar."
        *   **Fraud Checks:** Flags anomalies (e.g., a transaction 3x larger than average).
        *   **Financial Score:** Calculates a 0-100 health score for the month.
  *   **Two-Layer Output:** Deterministic graph output plus an LLM-enhanced narrative.

7.  **Accelerator Agent (Planned)**
    *   **Role:** Portfolio optimization and wealth acceleration (not implemented yet).

8.  **Growth Agent (Planned)**
    *   **Role:** Career and income growth insights (not implemented yet).

---

## 🚀 Features

-   **Natural Language Expense Logging**: Just say what you spent.
-   **Intelligent Routing**: The system knows if you're asking for advice or logging a trade.
-   **Stateful Conversations**: Remembers context within a thread.
-   **Dynamic Budgeting**: Adjusts recommendations based on your actual income and goals.
-   **Fraud & Anomaly Detection**: Proactive security for your finances.
-   **Subscription Management**: Identifies recurring payments automatically.

---

## 📂 Directory Structure

```text
FinSense-AI/
├── .env.example            # Environment variable template
├── app.py                  # Flask API Entry Point
├── config.ini              # LLM Configuration
├── core/                   # Master Agent & Routing Logic
├── agents/                 # Specialized Agents
│   ├── brain/              # Q&A Logic
│   ├── bookkeeper/         # Expense Extractor
│   ├── foundation/         # Habit Tracker
│   ├── engine/             # Budget Calculator
│   ├── compass/            # Deep Analysis
│   └── ...
├── utils/                  # Shared database & LLM utilities
├── dummy_data/             # Synthetic data for testing
└── requirements.txt        # Python Dependencies
```

---

## 🛠️ Getting Started

### Prerequisites

*   **Python 3.11+**
*   **MongoDB**: Ensure you have a running MongoDB instance (or connection string).
*   **API Keys**: Required for the configured LLM provider (default: Groq). The Brain agent also uses Tavily for web search.

### 1. Configuration

1.  Copy `.env.example` to `.env` and fill in your local values:
    ```bash
    MONGO_URI=mongodb://localhost:27017
    GROQ_API_KEY_MASTER=gsk_...
    GROQ_API_KEY_BRAIN=gsk_...
    GROQ_API_KEY_BOOKKEEPER=gsk_...
    GROQ_API_KEY_ENGINE=gsk_...
    GROQ_API_KEY_FOUNDATION=gsk_...
    GROQ_API_KEY_COMPASS=gsk_...
    TAVILY_API_KEY=tvly-...
    ```
    For local development, you can reuse the same Groq key across all agent variables if preferred.

2.  Check `config.ini` to select your models.
3.  Optional: update `dummy_data/users.json` if you want `/parse_statements` to process your own sample transactions.

### 2. Installation (Local)

1.  Create and activate a virtual environment:
    ```bash
    python -m venv .venv
    source .venv/bin/activate  # Windows: .venv\Scripts\activate
    ```

2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

3.  Run the application:
    ```bash
    python app.py
    ```
    The server will start at `http://localhost:8000` (Note: Port 8000).

---

## 📡 API Usage

### 1. Health Check
Checks if the API service is running.

**Endpoint:** `GET /health`

**Response:**
```json
{
  "status": "healthy",
  "message": "Service is up and running"
}
```

### 2. Master Agent (Chat Interface)
The main entry point for user interaction. Handles natural language queries.

**Endpoint:** `POST /master_agent`

**Request:**
```json
{
  "user_id": "USR002",
  "query": "Explain me about bonds"
}
```

**Response:**
```json
{
  "status": "success",
  "user_id": "USR002",
  "response": "Agent processed query for USR002: Explain me about bonds model response: Bonds are fixed-income instruments..."
}
```

### 3. User Onboarding (Engine Agent)
Initialize a new user's financial profile.

**Endpoint:** `POST /user_onboard`

**Request:**
```json
{
  "user_id": "USR005",
  "username": "Vikram Patel",
  "user_mobile_number": "9812345678",
  "user_email": "vikram.patel@gmail.com",
  "user_gender": "Male",
  "average_income": 80000,
  "user_age": 35,
  "user_occupation": "Entrepreneur",
  "financial_goal": "Plan retirement and secure family",
  "total_money_in_savings_account": 50000
}
```

**Response:**
```json
{
  "status": "success",
  "user_id": "USR005",
  "profile_response": { ... },
  "output": { ... }
}
```

### 4. Budget Insights (Compass Agent)
Trigger a deep analysis of the user's finances for the month using the Compass Agent.

**Endpoint:** `POST /budget_insights`

**Request:**
```json
{
  "user_id": "USR006"
}
```

**Response:**
```json
{
  "status": "success",
  "user_id": "USR006",
  "response": {
    "financial_score": 85,
    "nudges": ["Reduce dining spend"],
    "final_narrative_report": "Your financial health is strong..."
  }
}
```

### 5. Parse Statements
Batch process transaction data from JSON (typically for testing/seeding).

**Endpoint:** `POST /parse_statements`

This endpoint reads sample input from `dummy_data/users.json`.

**Request:**
```json
{
  "user_id": "USR006"
}
```
If you use the bundled sample file, switch `user_id` to `USR001`.

**Response:**
```json
{
  "status": "success",
  "user_id": "USR006",
  "processed_count": 15,
  "data": [
    {
      "item": "movie tickets",
      "amount": 500.0,
      "date": "2026-02-01",
      "category": "Entertainment & Subscriptions",
      "payment_method": "UPI/Debit",
      "justification": "Leisure expense",
      "broader_category": "Discretionary"
    },
    ...
  ]
}
```

---

## 🧪 Development

To add a new agent:
1.  Create `agents/<new_agent>/`.
2.  Define the graph logic.
3.  Register it in `core/master_agent.py` routing logic.
4.  Update `config.ini` if it needs a specialized model.
