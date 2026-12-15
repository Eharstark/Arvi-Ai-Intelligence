
import sqlite3
import threading
from pathlib import Path
from datetime import datetime, timezone


class ArviMemory:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS long_term_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fact TEXT NOT NULL UNIQUE,
                    category TEXT DEFAULT 'general',
                    created_at TEXT NOT NULL
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=10)

    def remember_turn(self, role, content):
        if role not in ("user", "assistant") or not content:
            return

        with self.lock, self._connect() as db:
            db.execute(
                """
                INSERT INTO conversations (role, content, created_at)
                VALUES (?, ?, ?)
                """,
                (role, content, datetime.now(timezone.utc).isoformat())
            )

    def recent_messages(self, limit=10):
        with self.lock, self._connect() as db:
            rows = db.execute(
                """
                SELECT role, content
                FROM conversations
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [
            {"role": role, "content": content}
            for role, content in reversed(rows)
        ]

    def search(self, query, limit=5):
        words = list(dict.fromkeys(
            word.strip(".,!?;:()[]{}\"'").lower()
            for word in query.split()
            if len(word.strip(".,!?;:()[]{}\"'")) >= 3
        ))[:8]

        if not words:
            return []

        conditions = " OR ".join(
            "LOWER(content) LIKE ?" for _ in words
        )
        parameters = [f"%{word}%" for word in words]

        with self.lock, self._connect() as db:
            rows = db.execute(
                f"""
                SELECT role, content, created_at
                FROM conversations
                WHERE {conditions}
                ORDER BY id DESC
                LIMIT ?
                """,
                (*parameters, limit)
            ).fetchall()

        return [
            {"role": role, "content": content, "date": date}
            for role, content, date in reversed(rows)
        ]

    def remember_fact(self, fact, category="general"):
        fact = fact.strip()

        if not fact:
            return

        with self.lock, self._connect() as db:
            db.execute(
                """
                INSERT OR IGNORE INTO long_term_memory
                    (fact, category, created_at)
                VALUES (?, ?, ?)
                """,
                (fact, category, datetime.now(timezone.utc).isoformat())
            )

    def get_facts(self, limit=100):
        with self.lock, self._connect() as db:
            rows = db.execute(
                """
                SELECT fact, category
                FROM long_term_memory
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [
            {"fact": fact, "category": category}
            for fact, category in rows
        ]

    def forget_fact(self, keyword):
        keyword = keyword.strip().lower()

        if not keyword:
            return 0

        with self.lock, self._connect() as db:
            cursor = db.execute(
                """
                DELETE FROM long_term_memory
                WHERE LOWER(fact) LIKE ?
                """,
                (f"%{keyword}%",)
            )

            return cursor.rowcount
