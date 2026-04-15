from flask import Flask, request, jsonify
from utils.utils import (
    master_agent_logic,
    load_json_data,
    process_transaction_batch,
    save_user_profile,
)
from agents.engine.onboard_user import onboard_user
from agents.compass.helper import fetch_compass_agent_payload, save_compass_data
from agents.compass.agents import run_llm_budget_agent
import os


app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health_check():
    """Simple health check endpoint."""
    return jsonify({"status": "healthy", "message": "Service is up and running"}), 200


@app.route("/master_agent", methods=["POST"])
def handle_master_agent():
    """
    Endpoint for the master agent.
    Expects JSON: {"user_id": "123", "query": "Hello world"}
    """
    print(request.get_json())
    data = request.get_json()

    # 1. Validation: Ensure payload exists and has required fields
    if not data or "user_id" not in data or "query" not in data:
        return jsonify(
            {
                "error": "Bad Request",
                "message": "Payload must include 'user_id' and 'query'",
            }
        ), 400

    user_id = data.get("user_id")
    query = data.get("query")

    try:
        # 2. Process logic
        response_text = master_agent_logic(user_id, query)

        # 3. Return successful response
        return jsonify(
            {"status": "success", "user_id": user_id, "response": response_text}
        ), 200

    except Exception as e:
        return jsonify({"error": "Internal Server Error", "message": str(e)}), 500


@app.route("/parse_statements", methods=["POST"])
def parse_statements():
    """
    Endpoint for the master agent.
    Expects JSON: {"user_id": "123", "query": "Hello world"}
    """
    try:
        # Load the synthetic data using the helper
        file_path = os.path.join(os.path.dirname(__file__), "dummy_data", "users.json")
        get_transactions_info = load_json_data(file_path)

        if get_transactions_info is None or "users" not in get_transactions_info:
            return (
                jsonify({"error": "Data Error", "message": "Invalid JSON structure"}),
                500,
            )

        # 1. Get user data (defaulting to the first user or based on user_id if provided)
        data = request.get_json() or {}
        requested_user_id = data.get("user_id", "USR001")

        user_data = next(
            (
                u
                for u in get_transactions_info["users"]
                if u["user_id"] == requested_user_id
            ),
            None,
        )
        if not user_data:
            return jsonify(
                {
                    "error": "User Not Found",
                    "message": f"User {requested_user_id} not in database",
                }
            ), 404

        # 2. Extract transactions
        transactions = user_data.get("transactions", [])
        if not transactions:
            return jsonify(
                {
                    "status": "success",
                    "user_id": requested_user_id,
                    "processed_data": [],
                }
            ), 200

        # 3. Process in batch (limiting to first 5 for performance/testing if needed, but going with all for now)
        # We'll take top 10 to avoid hitting rate limits too fast during testing
        test_batch = transactions[:10]
        processed_data = process_transaction_batch(test_batch, requested_user_id)

        return (
            jsonify(
                {
                    "status": "success",
                    "user_id": requested_user_id,
                    "processed_count": len(processed_data),
                    "data": processed_data,
                }
            ),
            200,
        )

    except Exception as e:
        return jsonify({"error": "Internal Server Error", "message": str(e)}), 500


@app.route("/user_onboard", methods=["POST"])
def user_onboard():
    try:
        data = request.get_json() or {}

        user_id = data.get("user_id")
        average_income = data.get("average_income")
        financial_goal = data.get("financial_goal")

        # Save user profile
        response, status_code = save_user_profile(data)

        # If profile not saved successfully, return error immediately
        if status_code != 201:
            return jsonify({"status": "failed", "response": response}), status_code

        # Only trigger onboarding if save_user_profile succeeded
        output = onboard_user(user_id, average_income, financial_goal)

        return jsonify(
            {
                "status": "success",
                "user_id": user_id,
                "profile_response": response,
                "output": output,
            }
        ), 200

    except Exception as e:
        return jsonify({"error": "Internal Server Error", "message": str(e)}), 500


@app.route("/budget_insights", methods=["POST"])
def budget_insights():
    try:
        data = request.get_json() or {}

        user_id = data.get("user_id")

        if not user_id:
            return jsonify(
                {"error": "Bad Request", "message": "user_id is required"}
            ), 400

        # 1. Fetch all data required for the agent
        payload = fetch_compass_agent_payload(user_id)

        # 2. Run the LLM Budget Agent
        result = run_llm_budget_agent(
            graph_output=payload["graph_output"],
            allocated_budget=payload["allocated_budget"],
            past_llm_summaries=payload["past_llm_summaries"],
        )

        # 3. Save Data & Update Savings
        save_compass_data(user_id, result.model_dump())

        return jsonify(
            {"status": "success", "user_id": user_id, "response": result.model_dump()}
        ), 200

    except Exception as e:
        return jsonify({"error": "Internal Server Error", "message": str(e)}), 500


if __name__ == "__main__":
    # Run in debug mode for development
    app.run(host="0.0.0.0", debug=True, port=8000)
