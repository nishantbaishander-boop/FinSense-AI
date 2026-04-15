import json
import os
from core.master_agent import master_agent
from langchain_core.messages import HumanMessage
from agents.bookkeeper.agents import bookkeeper_agent
from pymongo.errors import DuplicateKeyError
from datetime import datetime
from utils.database import user_profile


# Mock function to represent your master agent logic
def master_agent_logic(user_id, query):
    # This is where your AI logic or orchestration happens
    config = {"configurable": {"thread_id": user_id}}
    response = master_agent.invoke({"messages": [HumanMessage(content=query)]}, config)
    return f"Agent processed query for {user_id}: {query} model response: {response['messages'][-1].content}"


def load_json_data(file_path):
    """Helper function to load JSON data from a file."""
    if not os.path.exists(file_path):
        return None
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return None


def parse_statement_logic(raw_input, user_id, date):
    # This is where your AI logic or orchestration happens
    response = bookkeeper_agent.invoke(
        {"raw_input": raw_input, "user_id": user_id, "date": date}
    )
    structured_data = response.get("structured_data")
    return f"Agent processed query for {user_id}: {raw_input} model response: {structured_data}"


def process_transaction_batch(transactions, user_id):
    """Processes a list of transactions in batch using the bookkeeper agent."""
    inputs = [
        {
            "raw_input": f"{tx.get('description')} for {tx.get('amount')}",
            "user_id": user_id,
            "date": tx.get("date"),
        }
        for tx in transactions
    ]
    # Run batch processing
    results = bookkeeper_agent.batch(inputs)
    # Extract structured data from each result
    return [res["structured_data"].model_dump() for res in results]


def save_user_profile(data):
    """
    Saves user profile data into MongoDB collection.
    Ensures unique user_id and inserts only once.
    """

    user_id = data.get("user_id")
    username = data.get("username")
    user_mobile_number = data.get("user_mobile_number")
    user_email = data.get("user_email")
    user_gender = data.get("user_gender")
    average_income = data.get("average_income")
    user_age = data.get("user_age")
    user_occupation = data.get("user_occupation")
    financial_goal = data.get("financial_goal")
    total_money_in_savings_account = data.get("total_money_in_savings_account")

    # Validation
    if not user_id:
        return {"error": "user_id is required"}, 400

    user_doc = {
        "user_id": user_id,
        "username": username,
        "user_mobile_number": user_mobile_number,
        "user_email": user_email,
        "user_gender": user_gender,
        "average_income": average_income,
        "user_age": user_age,
        "user_occupation": user_occupation,
        "financial_goal": financial_goal,
        "total_money_in_savings_account": total_money_in_savings_account,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }

    try:
        user_profile.insert_one(user_doc)
        return {"message": "User profile saved successfully", "user_id": user_id}, 201

    except DuplicateKeyError:
        return {"error": f"User profile already exists for user_id: {user_id}"}, 409

    except Exception as e:
        return {"error": str(e)}, 500
