from typing import Dict, Any, List, Optional
from langgraph.graph import StateGraph, END
import datetime
from collections import defaultdict
import statistics
import json
from agents.compass.helper import create_payload


# -----------------------------
# STATE SCHEMA
# -----------------------------
from agents.compass.schemas import BudgetAgentState


# -----------------------------
# BUDGET INSIGHTS ENGINE CLASS
# -----------------------------
class BudgetInsightsEngine:
    def __init__(self):
        self.graph = self._build_budget_graph()

    # -----------------------------
    # HELPERS
    # -----------------------------
    @staticmethod
    def _parse_date(date_str: str):
        return datetime.datetime.strptime(date_str, "%Y-%m-%d").date()

    @staticmethod
    def _get_month_from_date(date_str: str):
        return date_str[:7]  # YYYY-MM

    @staticmethod
    def _normalize_item(item: str):
        return item.strip().lower()

    @staticmethod
    def _is_subscription_like_item(item: str):
        keywords = [
            "subscription",
            "netflix",
            "spotify",
            "prime",
            "youtube",
            "gym",
            "hotstar",
            "zee5",
            "jio",
            "airtel",
            "vi",
            "internet",
            "wifi",
            "broadband",
            "renewal",
            "membership",
        ]
        item_lower = item.lower()
        return any(k in item_lower for k in keywords)

    # -----------------------------
    # NODE 1: VALIDATE INPUT
    # -----------------------------
    def _validate_input(self, state: BudgetAgentState) -> BudgetAgentState:
        doc = state["insights_doc"]

        if "insights" not in doc:
            raise ValueError("Missing insights field in insights_doc")

        if state["income"] <= 0:
            raise ValueError("Income must be > 0")

        if state["savings_balance"] < 0:
            raise ValueError("Savings balance cannot be negative")

        if "transactions" not in state or not isinstance(state["transactions"], list):
            raise ValueError("transactions must be List[Dict]")

        if not state.get("month"):
            raise ValueError("month must be provided in format YYYY-MM")

        return state

    # -----------------------------
    # NODE 2: SPLIT TRANSACTIONS BY MONTH
    # -----------------------------
    def _split_transactions_by_month(self, state: BudgetAgentState) -> BudgetAgentState:
        target_month = state["month"]
        all_txns = state["transactions"]

        current = []
        historical = []

        for t in all_txns:
            txn_month = self._get_month_from_date(t["date"])
            if txn_month == target_month:
                current.append(t)
            else:
                historical.append(t)

        state["current_month_transactions"] = current
        state["historical_transactions"] = historical
        return state

    # -----------------------------
    # NODE 3: COMPUTE DELTAS (BUDGET VS SPEND)
    # -----------------------------
    def _compute_budget_deltas(self, state: BudgetAgentState) -> BudgetAgentState:
        income = state["income"]
        insights = state["insights_doc"]["insights"]

        computed = []

        for item in insights:
            bucket = item["bucket"]
            suggested_pct = float(item["suggested_pct"])
            spent = float(item["spent"])

            capacity = (suggested_pct / 100) * income
            delta = spent - capacity

            if delta > 0:
                status = "Overspending"
            elif delta < 0:
                status = "Underutilized"
            else:
                status = "Balanced"

            computed.append(
                {
                    "bucket": bucket,
                    "suggested_pct": suggested_pct,
                    "spent": spent,
                    "capacity": capacity,
                    "delta": delta,
                    "status": status,
                    "overspent_amount": delta if delta > 0 else 0,
                    "underspent_amount": abs(delta) if delta < 0 else 0,
                }
            )

        state["computed_deltas"] = computed
        return state

    # -----------------------------
    # NODE 4: DETECT BUCKET LEVEL REDFLAGS
    # -----------------------------
    def _detect_bucket_redflags(self, state: BudgetAgentState) -> BudgetAgentState:
        redflags = []
        income = state["income"]

        for entry in state["computed_deltas"]:
            bucket = entry["bucket"]
            spent = entry["spent"]
            capacity = entry["capacity"]

            if capacity > 0 and spent > capacity * 2:
                redflags.append(
                    {
                        "type": "HIGH_OVERSHOOT",
                        "bucket": bucket,
                        "message": f"{bucket} spending is more than 2x the recommended capacity.",
                        "spent": spent,
                        "capacity": capacity,
                    }
                )

            if spent > income * 0.5:
                redflags.append(
                    {
                        "type": "EXTREME_BUCKET_DOMINANCE",
                        "bucket": bucket,
                        "message": f"{bucket} is consuming more than 50% of monthly income.",
                        "spent": spent,
                        "income": income,
                    }
                )

            if bucket == "Essentials" and spent < income * 0.05:
                redflags.append(
                    {
                        "type": "ESSENTIALS_TOO_LOW",
                        "bucket": bucket,
                        "message": "Essentials spending is extremely low. Possible missing transactions or misclassification.",
                        "spent": spent,
                    }
                )

        state["redflags"] = redflags
        return state

    # -----------------------------
    # NODE 5: DETECT RECURRING TRANSACTIONS (MULTI MONTH)
    # -----------------------------
    def _detect_recurring_transactions(
        self, state: BudgetAgentState
    ) -> BudgetAgentState:
        txns = state["transactions"]  # full history

        groups = defaultdict(list)

        for t in txns:
            item_key = self._normalize_item(t.get("item", "unknown"))
            amount = float(t.get("amount", 0))
            category = t.get("category", "unknown")

            groups[(item_key, amount, category)].append(t)

        recurring = []

        for (item_key, amount, category), txn_list in groups.items():
            if len(txn_list) >= 2:
                dates = sorted([self._parse_date(x["date"]) for x in txn_list])
                gaps = [(dates[i] - dates[i - 1]).days for i in range(1, len(dates))]

                recurring_type = "UNKNOWN"
                if all(27 <= g <= 33 for g in gaps):
                    recurring_type = "MONTHLY"
                elif all(6 <= g <= 8 for g in gaps):
                    recurring_type = "WEEKLY"
                elif all(13 <= g <= 16 for g in gaps):
                    recurring_type = "BIWEEKLY"

                recurring.append(
                    {
                        "item": item_key,
                        "amount": amount,
                        "category": category,
                        "count": len(txn_list),
                        "recurring_type": recurring_type,
                        "dates": [str(d) for d in dates],
                    }
                )

        state["recurring_transactions"] = recurring
        return state

    # -----------------------------
    # NODE 6: DETECT ACTIVE RECURRING IN CURRENT MONTH
    # -----------------------------
    def _detect_active_recurring_this_month(
        self, state: BudgetAgentState
    ) -> BudgetAgentState:
        current_txns = state["current_month_transactions"]

        current_keys = set()
        for t in current_txns:
            current_keys.add(
                (
                    self._normalize_item(t.get("item", "unknown")),
                    float(t.get("amount", 0)),
                    t.get("category", "unknown"),
                )
            )

        active = []
        for r in state["recurring_transactions"]:
            key = (r["item"], r["amount"], r["category"])
            if key in current_keys:
                active.append(r)

        state["active_recurring_this_month"] = active
        return state

    # -----------------------------
    # NODE 7: DETECT UNNECESSARY SUBSCRIPTIONS
    # -----------------------------
    def _detect_unnecessary_subscriptions(
        self, state: BudgetAgentState
    ) -> BudgetAgentState:
        subscriptions = []

        for r in state["active_recurring_this_month"]:
            if self._is_subscription_like_item(r["item"]):
                subscriptions.append(
                    {
                        "type": "RECURRING_SUBSCRIPTION",
                        "item": r["item"],
                        "amount": r["amount"],
                        "category": r["category"],
                        "recurring_type": r["recurring_type"],
                        "count": r["count"],
                        "recommendation": "Review this subscription. Cancel if unused.",
                    }
                )

        state["subscriptions_detected"] = subscriptions
        return state

    # -----------------------------
    # NODE 8: OVESPENDING TRANSACTION CONTRIBUTION (CURRENT MONTH ONLY)
    # -----------------------------
    def _analyze_overspending_transactions(
        self, state: BudgetAgentState
    ) -> BudgetAgentState:
        txns = state["current_month_transactions"]  # IMPORTANT: only current month
        overspending_buckets = [
            x["bucket"] for x in state["computed_deltas"] if x["overspent_amount"] > 0
        ]

        bucket_txn_map = defaultdict(list)

        for t in txns:
            broader = t.get("broader_category", "Unknown")
            if broader in overspending_buckets:
                bucket_txn_map[broader].append(t)

        analysis = {}
        for bucket, txn_list in bucket_txn_map.items():
            total_spent = sum([float(x["amount"]) for x in txn_list])

            top_txns = sorted(txn_list, key=lambda x: float(x["amount"]), reverse=True)[
                :5
            ]

            analysis[bucket] = {
                "total_spent": total_spent,
                "transaction_count": len(txn_list),
                "top_transactions": [
                    {
                        "item": x["item"],
                        "amount": x["amount"],
                        "date": x["date"],
                        "category": x["category"],
                        "payment_method": x.get("payment_method"),
                    }
                    for x in top_txns
                ],
            }

        state["overspending_transaction_analysis"] = analysis
        return state

    # -----------------------------
    # NODE 9: FRAUD / ANOMALY DETECTION (CURRENT MONTH ONLY)
    # -----------------------------
    def _detect_fraud_anomalies(self, state: BudgetAgentState) -> BudgetAgentState:
        txns = state["current_month_transactions"]  # IMPORTANT: only current month
        income = state["income"]

        fraud_alerts: List[Dict[str, Any]] = []

        amounts = [
            float(t.get("amount", 0)) for t in txns if float(t.get("amount", 0)) > 0
        ]
        avg_amt = statistics.mean(amounts) if amounts else 0
        stdev_amt = statistics.pstdev(amounts) if len(amounts) > 1 else 0

        category_count: defaultdict[str, int] = defaultdict(int)

        for t in txns:
            category = t.get("category", "Unknown")
            amt = float(t.get("amount", 0))
            category_count[category] += 1

            # Very high transaction vs income
            if amt > income * 0.3:
                fraud_alerts.append(
                    {
                        "type": "HIGH_VALUE_TRANSACTION",
                        "message": "Transaction is very high compared to monthly income.",
                        "transaction": {
                            "item": t.get("item"),
                            "amount": amt,
                            "date": t.get("date"),
                            "category": category,
                        },
                    }
                )

            # Outlier detection
            if stdev_amt > 0 and amt > avg_amt + (3 * stdev_amt):
                fraud_alerts.append(
                    {
                        "type": "AMOUNT_OUTLIER",
                        "message": "Transaction is an outlier compared to this month's average spend.",
                        "transaction": {
                            "item": t.get("item"),
                            "amount": amt,
                            "date": t.get("date"),
                            "category": category,
                        },
                    }
                )

        # Category spike detection
        for cat, cnt in category_count.items():
            if cnt >= 8:
                fraud_alerts.append(
                    {
                        "type": "CATEGORY_FREQUENCY_SPIKE",
                        "message": f"Unusually high transaction frequency in category {cat}.",
                        "category": cat,
                        "transaction_count": cnt,
                    }
                )

        state["fraud_alerts"] = fraud_alerts
        return state

    # -----------------------------
    # NODE 10: SAVINGS IMPACT (CURRENT MONTH ONLY)
    # -----------------------------
    def _analyze_savings_impact(self, state: BudgetAgentState) -> BudgetAgentState:
        income = state["income"]
        savings_balance = state["savings_balance"]

        # IMPORTANT: total expense from transactions in current month
        current_month_expense = sum(
            [float(t.get("amount", 0)) for t in state["current_month_transactions"]]
        )

        net_cashflow = income - current_month_expense

        if net_cashflow >= 0:
            impact = {
                "net_cashflow": net_cashflow,
                "status": "Positive Cashflow",
                "savings_change": net_cashflow,
                "new_savings_balance": savings_balance + net_cashflow,
                "risk_level": "LOW",
            }
        else:
            deficit = abs(net_cashflow)
            impact = {
                "net_cashflow": net_cashflow,
                "status": "Negative Cashflow",
                "savings_change": -deficit,
                "new_savings_balance": savings_balance - deficit,
                "risk_level": "HIGH" if deficit > savings_balance else "MEDIUM",
            }

        state["savings_impact"] = impact
        return state

    # -----------------------------
    # NODE 11: FINANCIAL HEALTH SCORE
    # -----------------------------
    def _generate_financial_score(self, state: BudgetAgentState) -> BudgetAgentState:
        score = 100
        income = state["income"]

        total_overspent = sum([x["overspent_amount"] for x in state["computed_deltas"]])

        if income > 0:
            score -= (total_overspent / income) * 100

        score -= len(state["fraud_alerts"]) * 5
        score -= len(state["subscriptions_detected"]) * 3
        score -= len(state["redflags"]) * 5

        if state["savings_impact"]["net_cashflow"] < 0:
            score -= 20

        score = max(0, min(100, score))
        state["financial_score"] = round(score, 2)
        return state

    # -----------------------------
    # NODE 12: NUDGES
    # -----------------------------
    def _generate_nudges(self, state: BudgetAgentState) -> BudgetAgentState:
        nudges = []

        overspent_sorted = sorted(
            state["computed_deltas"], key=lambda x: x["overspent_amount"], reverse=True
        )

        for entry in overspent_sorted[:3]:
            if entry["overspent_amount"] > 0:
                nudges.append(
                    f"Reduce {entry['bucket']} spending by ₹{round(entry['overspent_amount'], 2)} to align with budget."
                )

        if state["subscriptions_detected"]:
            nudges.append(
                "Recurring subscriptions detected. Cancel unused subscriptions to save money."
            )

        if state["fraud_alerts"]:
            nudges.append(
                "Some transactions look unusual. Please verify if they are legitimate."
            )

        if state["savings_impact"]["net_cashflow"] < 0:
            nudges.append(
                "Expenses exceeded income. You are withdrawing from savings. Take corrective action immediately."
            )

        state["nudges"] = nudges
        return state

    # -----------------------------
    # NODE 13: FINAL REPORT
    # -----------------------------
    def _generate_final_report(self, state: BudgetAgentState) -> BudgetAgentState:
        current_month_expense = sum(
            [float(t.get("amount", 0)) for t in state["current_month_transactions"]]
        )

        report = {
            "user_id": state["user_id"],
            "month": state["month"],
            "generated_at": str(datetime.datetime.utcnow()),
            "income": state["income"],
            "savings_balance": state["savings_balance"],
            # CURRENT MONTH ONLY
            "current_month_total_expense": current_month_expense,
            "current_month_transaction_count": len(state["current_month_transactions"]),
            # FULL BUDGET INSIGHTS
            "computed_deltas": state["computed_deltas"],
            "bucket_redflags": state["redflags"],
            # RECURRING DETECTION (HISTORICAL BASED)
            "recurring_transactions_all_time": state["recurring_transactions"],
            "active_recurring_this_month": state["active_recurring_this_month"],
            "subscriptions_detected": state["subscriptions_detected"],
            # CURRENT MONTH ONLY ANALYSIS
            "overspending_transaction_analysis": state[
                "overspending_transaction_analysis"
            ],
            "fraud_alerts": state["fraud_alerts"],
            # CURRENT MONTH SAVINGS IMPACT
            "savings_impact": state["savings_impact"],
            "financial_score": state["financial_score"],
            "nudges": state["nudges"],
            "summary": {
                "total_overspent_amount": round(
                    sum([x["overspent_amount"] for x in state["computed_deltas"]]), 2
                ),
                "total_underspent_amount": round(
                    sum([x["underspent_amount"] for x in state["computed_deltas"]]), 2
                ),
                "overspending_buckets": [
                    x["bucket"]
                    for x in state["computed_deltas"]
                    if x["overspent_amount"] > 0
                ],
                "underspending_buckets": [
                    x["bucket"]
                    for x in state["computed_deltas"]
                    if x["underspent_amount"] > 0
                ],
                "recurring_active_count": len(state["active_recurring_this_month"]),
                "fraud_alert_count": len(state["fraud_alerts"]),
                "subscriptions_count": len(state["subscriptions_detected"]),
            },
        }

        state["final_report"] = report
        return state

    # -----------------------------
    # GRAPH BUILDER
    # -----------------------------
    def _build_budget_graph(self):
        graph = StateGraph(BudgetAgentState)

        graph.add_node("validate_input", self._validate_input)
        graph.add_node("split_transactions_by_month", self._split_transactions_by_month)
        graph.add_node("compute_budget_deltas", self._compute_budget_deltas)
        graph.add_node("detect_bucket_redflags", self._detect_bucket_redflags)

        graph.add_node(
            "detect_recurring_transactions", self._detect_recurring_transactions
        )
        graph.add_node(
            "detect_active_recurring_this_month",
            self._detect_active_recurring_this_month,
        )
        graph.add_node(
            "detect_unnecessary_subscriptions", self._detect_unnecessary_subscriptions
        )

        graph.add_node(
            "analyze_overspending_transactions", self._analyze_overspending_transactions
        )
        graph.add_node("detect_fraud_anomalies", self._detect_fraud_anomalies)

        graph.add_node("analyze_savings_impact", self._analyze_savings_impact)
        graph.add_node("generate_financial_score", self._generate_financial_score)
        graph.add_node("generate_nudges", self._generate_nudges)
        graph.add_node("generate_final_report", self._generate_final_report)

        graph.set_entry_point("validate_input")

        graph.add_edge("validate_input", "split_transactions_by_month")
        graph.add_edge("split_transactions_by_month", "compute_budget_deltas")
        graph.add_edge("compute_budget_deltas", "detect_bucket_redflags")

        graph.add_edge("detect_bucket_redflags", "detect_recurring_transactions")
        graph.add_edge(
            "detect_recurring_transactions", "detect_active_recurring_this_month"
        )
        graph.add_edge(
            "detect_active_recurring_this_month", "detect_unnecessary_subscriptions"
        )

        graph.add_edge(
            "detect_unnecessary_subscriptions", "analyze_overspending_transactions"
        )
        graph.add_edge("analyze_overspending_transactions", "detect_fraud_anomalies")

        graph.add_edge("detect_fraud_anomalies", "analyze_savings_impact")
        graph.add_edge("analyze_savings_impact", "generate_financial_score")
        graph.add_edge("generate_financial_score", "generate_nudges")
        graph.add_edge("generate_nudges", "generate_final_report")

        graph.add_edge("generate_final_report", END)

        return graph.compile()

    def run(self, user_id: str, month: Optional[str] = None):
        """
        Invokes the budget graph for a given user_id.
        Generates the payload internally using helper.create_payload.
        """
        print(f"Generating payload for user: {user_id}...")
        input_state = create_payload(user_id, month=month)

        print("Payload generated successfully. Running Budget Graph...")
        result = self.graph.invoke(input_state)

        print("\n=== FINAL REPORT ===")
        print(json.dumps(result["final_report"], indent=2, default=str))

        return result


# -----------------------------
# BACKWARD COMPATIBILITY
# -----------------------------
def run_budget_graph(user_id: str, month: Optional[str] = None):
    """
    Invokes the budget graph for a given user_id using the class internally.
    """
    engine = BudgetInsightsEngine()
    return engine.run(user_id, month)


def build_budget_graph():
    """
    Returns the compiled budget graph using the class internally.
    """
    engine = BudgetInsightsEngine()
    return engine.graph


if __name__ == "__main__":
    # Default to "USR006" or valid user
    user_id = "USR002"

    try:
        run_budget_graph(user_id)
    except Exception as e:
        print(f"Error running budget engine: {e}")
        import traceback

        traceback.print_exc()
