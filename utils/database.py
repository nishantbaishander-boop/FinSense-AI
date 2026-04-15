from dotenv import load_dotenv
import os
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")

if not MONGO_URI:
    raise RuntimeError("MONGO_URI not set")

client = MongoClient(MONGO_URI, server_api=ServerApi("1"))

# Optional health check (runs once on import)
try:
    client.admin.command("ping")
    print("✅ MongoDB connected")
except Exception as e:
    raise RuntimeError("❌ MongoDB connection failed") from e

# Database
bookkeeper_db = client["bookkeeper"]

# Collections
users = bookkeeper_db["users"]
income_txn = bookkeeper_db["income_transactions"]
expense_txn = bookkeeper_db["expense_transactions"]

# Engine Database to store actual budgets and expenses detail for the month
engine_db = client["engine"]
monthly_budget_report = engine_db["monthly_budget_report"]
allocated_budget = engine_db["allocated_budget"]

# Indexes (RUN ONCE, SAFE TO RE-RUN)
income_txn.create_index([("user_id", 1), ("created_at", -1)])

expense_txn.create_index([("user_id", 1), ("created_at", -1)])

users.create_index("user_id", unique=True)


# Database
history_db = client["memory_db"]
history_collection = history_db["conversation_history"]

# Optional but recommended index
history_collection.create_index([("user_id", 1), ("created_at", -1)])


foundation_db = client["foundation"]

user_memory = foundation_db["user_memory"]
nudges = foundation_db["nudges"]
recommendations = foundation_db["recommendations"]
memory_updates = foundation_db["memory_updates"]
# ---------------------------------------------------------
# CREATE INDEXES (RUN ONCE - SAFE TO RUN MULTIPLE TIMES)
# ---------------------------------------------------------

nudges.create_index([("user_id", 1), ("created_at", -1)])
memory_updates.create_index([("user_id", 1), ("created_at", -1)])
recommendations.create_index([("user_id", 1)])
user_memory.create_index([("user_id", 1)], unique=True)

user_profile_db = client["user_profile"]
user_profile = user_profile_db["user_profile"]
user_profile.create_index([("user_id", 1)], unique=True)


# Compass Agent Database
compass_db = client["compass"]
compass_reports = compass_db["reports"]
compass_summaries = compass_db["summaries"]

# Indexes for Compass
compass_reports.create_index([("user_id", 1), ("month", -1)])
compass_summaries.create_index([("user_id", 1), ("month", -1)])
compass_summaries.create_index([("user_id", 1), ("month", 1)], unique=True)
