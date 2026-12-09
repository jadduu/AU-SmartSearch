
import sqlite3
import json

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


# ============================================================
# DATABASE CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "chat_history.db"

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

MAX_HISTORY_MESSAGES = 10


# ============================================================
# DATABASE CONNECTION
# ============================================================

@contextmanager
def get_connection():

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def current_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ============================================================
# INITIALIZE DATABASE AND MIGRATE EXISTING TABLE
# ============================================================

def init_database():

    with get_connection() as connection:

        connection.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                session_id TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT 'New Chat',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                sources_json TEXT NOT NULL DEFAULT '[]',

                FOREIGN KEY(session_id)
                    REFERENCES conversations(session_id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_messages_session
            ON messages(session_id);

            CREATE INDEX IF NOT EXISTS idx_conversations_updated
            ON conversations(updated_at);
        """)

        # Add sources_json to an existing database if missing.
        columns = connection.execute(
            "PRAGMA table_info(messages)"
        ).fetchall()

        column_names = [
            column["name"]
            for column in columns
        ]

        if "sources_json" not in column_names:

            connection.execute("""
                ALTER TABLE messages
                ADD COLUMN sources_json TEXT NOT NULL DEFAULT '[]'
            """)

    print(f"Chat history database ready: {DB_PATH}")


# ============================================================
# GET RECENT CONVERSATION HISTORY
# ============================================================

def get_history(session_id: str) -> list:

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT role, content
            FROM messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            session_id,
            MAX_HISTORY_MESSAGES
        )).fetchall()

    return [
        {
            "role": row["role"],
            "content": row["content"]
        }
        for row in reversed(rows)
    ]


# ============================================================
# GET COMPLETE CONVERSATION HISTORY WITH SOURCES
# ============================================================

def get_all_history(session_id: str) -> list:

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                role,
                content,
                created_at,
                sources_json
            FROM messages
            WHERE session_id = ?
            ORDER BY id ASC
        """, (session_id,)).fetchall()

    history = []

    for row in rows:

        try:
            sources = json.loads(
                row["sources_json"] or "[]"
            )

            if not isinstance(sources, list):
                sources = []

        except (json.JSONDecodeError, TypeError):
            sources = []

        history.append({
            "role": row["role"],
            "content": row["content"],
            "created_at": row["created_at"],
            "sources": sources
        })

    return history


# ============================================================
# ADD MESSAGE WITH OPTIONAL SOURCES
# ============================================================

def add_message(
    session_id: str,
    role: str,
    content: str,
    sources: list | None = None
):

    if role not in ("user", "assistant"):
        raise ValueError("Invalid conversation role.")

    if not session_id or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    if not isinstance(content, str):
        raise ValueError("Message content must be text.")

    if sources is None:
        sources = []

    if not isinstance(sources, list):
        raise ValueError("Sources must be a list.")

    now = current_timestamp()

    sources_json = json.dumps(
        sources,
        ensure_ascii=False
    )

    with get_connection() as connection:

        conversation = connection.execute("""
            SELECT title
            FROM conversations
            WHERE session_id = ?
        """, (session_id,)).fetchone()

        if conversation is None:

            connection.execute("""
                INSERT INTO conversations (
                    session_id,
                    title,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                session_id,
                "New Chat",
                now,
                now
            ))

            existing_messages = 0

        else:

            count = connection.execute("""
                SELECT COUNT(*) AS total
                FROM messages
                WHERE session_id = ?
            """, (session_id,)).fetchone()

            existing_messages = count["total"]

        # Use the first user question as the conversation title.
        if role == "user" and existing_messages == 0:

            title = " ".join(content.split())

            if len(title) > 55:
                title = title[:52] + "..."

            connection.execute("""
                UPDATE conversations
                SET title = ?
                WHERE session_id = ?
            """, (
                title or "New Chat",
                session_id
            ))

        connection.execute("""
            INSERT INTO messages (
                session_id,
                role,
                content,
                created_at,
                sources_json
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            session_id,
            role,
            content,
            now,
            sources_json
        ))

        connection.execute("""
            UPDATE conversations
            SET updated_at = ?
            WHERE session_id = ?
        """, (
            now,
            session_id
        ))


# ============================================================
# LIST ALL SAVED CONVERSATIONS
# ============================================================

def list_conversations(limit: int = 50) -> list:

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                c.session_id,
                c.title,
                c.created_at,
                c.updated_at,
                COUNT(m.id) AS total_messages

            FROM conversations c

            LEFT JOIN messages m
                ON c.session_id = m.session_id

            GROUP BY
                c.session_id,
                c.title,
                c.created_at,
                c.updated_at

            ORDER BY c.updated_at DESC

            LIMIT ?
        """, (limit,)).fetchall()

    return [
        dict(row)
        for row in rows
    ]


# ============================================================
# DELETE A CONVERSATION
# ============================================================

def clear_history(session_id: str):

    with get_connection() as connection:

        connection.execute("""
            DELETE FROM conversations
            WHERE session_id = ?
        """, (session_id,))


# ============================================================
# GET TOTAL SAVED CONVERSATIONS
# ============================================================

def get_session_count() -> int:

    with get_connection() as connection:

        result = connection.execute("""
            SELECT COUNT(*) AS total
            FROM conversations
        """).fetchone()

    return result["total"]


# ============================================================
# INITIALIZE DATABASE ON IMPORT
# ============================================================

init_database()
