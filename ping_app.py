import requests
import json
import os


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


BASE_URL = "http://localhost:8000"


def ping_health():
    print("\n--- Pinging /health ---")
    try:
        response = requests.get(f"{BASE_URL}/health")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=4)}")
    except Exception as e:
        print(f"Error: {e}")


def ping_master_agent(user_id, query):
    print(f"\n--- Pinging /master_agent (User: {user_id}) ---")
    payload = {"user_id": user_id, "query": query}
    try:
        response = requests.post(f"{BASE_URL}/master_agent", json=payload)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()['response']}")
    except Exception as e:
        print(f"Error: {e}")


def ping_parse_statements(user_id):
    print(f"\n--- Pinging /parse_statements (User: {user_id}) ---")
    payload = {"user_id": user_id}
    try:
        response = requests.post(f"{BASE_URL}/parse_statements", json=payload)
        print(f"Status Code: {response.status_code}")
        # Only show first 2 processed items to keep it clean
        data = response.json()
        if "data" in data and len(data["data"]) > 2:
            data["data"] = data["data"][:2]
            data["message"] = (
                f"... showing only first 2 items of {len(response.json()['data'])} total items ..."
            )

        print(f"Response (truncated): {json.dumps(data, indent=4)}")
    except Exception as e:
        print(f"Error: {e}")


def ping_user_onboard(data):
    print(f"\n--- Pinging /user_onboard (User: {data['user_id']}) ---")
    try:
        response = requests.post(f"{BASE_URL}/user_onboard", json=data)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=4)}")
    except Exception as e:
        print(f"Error: {e}")


def ping_budget_insights(user_id):
    print(f"\n--- Pinging /budget_insights (User: {user_id}) ---")
    payload = {"user_id": user_id}
    try:
        response = requests.post(f"{BASE_URL}/budget_insights", json=payload)
        print(f"Status Code: {response.status_code}")
        # Use json.dumps to pretty print the response
        try:
            print(f"Response: {json.dumps(response.json(), indent=4)}")
        except Exception:
            print(f"Response: {response.text}")

    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    # Test all endpoints
    ping_health()

    transactions = load_json_data("dummy_data/USR0001_FEB.json")
    # print(transactions)
    for transaction in transactions[:1]:
        query = (
            transaction["transaction_text"]
            + "Date:  "
            + str(transaction["transaction_date"])
        )
        # print(query)
        ping_master_agent("USR001", query)

    # print(ping_master_agent("USR001", "How to avail it in India?"))
    # ping_parse_statements("USR006")
    # data = {
    #     "user_id": "USR001",
    #     "username": "Vikram Patel",
    #     "user_mobile_number": "9812345678",
    #     "user_email": "vikram.patel@gmail.com",
    #     "user_gender": "Male",
    #     "average_income": 80000,
    #     "user_age": 35,
    #     "user_occupation": "Entrepreneur",
    #     "financial_goal": "Plan retirement and secure family",
    #     "total_money_in_savings_account": 10000,
    # }

    # print(ping_user_onboard(data))

    # Test Budget Insights
    # ping_budget_insights("USR001")
