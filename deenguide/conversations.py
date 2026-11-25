"""Saved chats. Message history itself lives in the LangGraph checkpointer (one thread per chat);
this registry only stores titles and timestamps so chats can be listed, renamed and deleted."""
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_TITLE = "New chat"


def new_thread_id() -> str:
    return str(uuid.uuid4())


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class ConversationStore:
    def __init__(self, path):
        self.path = Path(path)
        with self._conn() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS conversations (
                thread_id TEXT PRIMARY KEY, title TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")

    def _conn(self):
        return sqlite3.connect(str(self.path))

    def ensure(self, thread_id: str):
        with self._conn() as c:
            c.execute("INSERT OR IGNORE INTO conversations VALUES (?,?,?,?)",
                      (thread_id, DEFAULT_TITLE, _now(), _now()))

    def set_title_if_default(self, thread_id: str, first_question: str):
        title = " ".join(first_question.split())[:48] or DEFAULT_TITLE
        with self._conn() as c:
            c.execute("UPDATE conversations SET title=? WHERE thread_id=? AND title=?",
                      (title, thread_id, DEFAULT_TITLE))

    def touch(self, thread_id: str):
        with self._conn() as c:
            c.execute("UPDATE conversations SET updated_at=? WHERE thread_id=?", (_now(), thread_id))

    def rename(self, thread_id: str, title: str):
        title = " ".join((title or "").split())[:80]
        if title:
            with self._conn() as c:
                c.execute("UPDATE conversations SET title=? WHERE thread_id=?", (title, thread_id))

    def title(self, thread_id: str) -> str:
        with self._conn() as c:
            row = c.execute("SELECT title FROM conversations WHERE thread_id=?", (thread_id,)).fetchone()
        return row[0] if row else ""

    def delete(self, thread_id: str):
        with self._conn() as c:
            c.execute("DELETE FROM conversations WHERE thread_id=?", (thread_id,))

    def list_chats(self) -> "list[dict]":
        with self._conn() as c:
            rows = c.execute("SELECT thread_id, title, created_at, updated_at FROM conversations "
                             "ORDER BY updated_at DESC, rowid DESC").fetchall()
        return [dict(thread_id=r[0], title=r[1], created_at=r[2], updated_at=r[3]) for r in rows]

    def choices(self) -> list[tuple[str, str]]:
        """(label, thread_id) pairs for a dropdown, newest first."""
        return [(f"{r['title']}  ·  {r['updated_at'][:10]}", r["thread_id"]) for r in self.list_chats()]
