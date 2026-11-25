import sqlite3
from pathlib import Path


def sqlite_checkpointer(db_path: Path):
    """Durable checkpointer: conversation memory + paused workflows survive restarts."""
    from langgraph.checkpoint.sqlite import SqliteSaver
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    return SqliteSaver(conn)
