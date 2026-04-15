import sqlite3
import logging
import shutil
import os
from typing import List, Tuple, Any, Mapping
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

# ------------------------------------------------------------------
# Logger
# ------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Cleanup logic (KEEP LAST N)
# ------------------------------------------------------------------
def cleanup_old_conversations(
    conn: sqlite3.Connection,
    user_id: str,
    keep_last: int = 2,
):
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM conversation_history
        WHERE user_id = ?
        """,
        (user_id,),
    )
    total_rows = cursor.fetchone()[0]

    if total_rows <= keep_last:
        logger.info(f"No cleanup needed | user_id={user_id} | rows={total_rows}")
        return

    cursor.execute(
        """
        DELETE FROM conversation_history
        WHERE user_id = ?
        AND id NOT IN (
            SELECT id FROM conversation_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        )
        """,
        (user_id, user_id, keep_last),
    )

    deleted = cursor.rowcount
    conn.commit()

    logger.info(
        f"Cleanup SUCCESS | user_id={user_id} | deleted={deleted} | kept={keep_last}"
    )


def get_table_columns(conn: sqlite3.Connection, table_name: str) -> List[str]:
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cursor.fetchall()]


# ------------------------------------------------------------------
# Fetch helper
# ------------------------------------------------------------------
def fetch_all_conversations(conn: sqlite3.Connection, user_id: str):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT *
        FROM conversation_history
        WHERE user_id = ?
        ORDER BY created_at DESC
        """,
        (user_id,),
    )
    return cursor.fetchall()


# ------------------------------------------------------------------
# LangGraph helper (unchanged)
# ------------------------------------------------------------------
def get_ai_human_messages(
    state: Mapping[str, Any],
) -> Tuple[List[AIMessage], List[HumanMessage]]:
    messages = state.get("messages", [])
    return (
        [m for m in messages if isinstance(m, AIMessage)],
        [m for m in messages if isinstance(m, HumanMessage)],
    )


# ==================================================================
# 🔍 SAFE TEST: COPY history.sqlite → RUN DELETE → VERIFY
# ==================================================================
if __name__ == "__main__":
    ORIGINAL_DB = "history.sqlite"
    COPY_DB = "history_copy.sqlite"
    USER_ID = "user_451"  # change if needed

    if not os.path.exists(ORIGINAL_DB):
        raise FileNotFoundError("history.sqlite not found")

    # --------------------------------------------------------------
    # Step 1: Create DB COPY
    # --------------------------------------------------------------
    if os.path.exists(COPY_DB):
        os.remove(COPY_DB)

    shutil.copy(ORIGINAL_DB, COPY_DB)
    logger.info("history.sqlite copied to history_copy.sqlite")

    # --------------------------------------------------------------
    # Step 2: Connect to COPY (not prod)
    # --------------------------------------------------------------
    test_conn = sqlite3.connect(COPY_DB, check_same_thread=False)
    test_memory = SqliteSaver(test_conn)  # mirrors prod setup

    columns = get_table_columns(test_conn, "conversation_history")
    print(columns)

    # --------------------------------------------------------------
    # Step 3: BEFORE deletion
    # --------------------------------------------------------------
    print("\n--- BEFORE CLEANUP (COPY DB) ---")
    before_rows = fetch_all_conversations(test_conn, USER_ID)
    for r in before_rows:
        print(r)

    # --------------------------------------------------------------
    # Step 4: Run cleanup on COPY
    # --------------------------------------------------------------
    cleanup_old_conversations(test_conn, USER_ID, keep_last=2)

    # --------------------------------------------------------------
    # Step 5: AFTER deletion
    # --------------------------------------------------------------
    print("\n--- AFTER CLEANUP (COPY DB) ---")
    after_rows = fetch_all_conversations(test_conn, USER_ID)
    for r in after_rows:
        print(r)

    test_conn.close()

    # --------------------------------------------------------------
    # Step 6: Final assertion-style print
    # --------------------------------------------------------------
    print(f"\nRESULT → before={len(before_rows)}, after={len(after_rows)}, expected=2")

    if len(after_rows) == 2:
        print("✅ DELETE LOGIC VERIFIED (SAFE COPY)")
    else:
        print("❌ DELETE LOGIC FAILED")
