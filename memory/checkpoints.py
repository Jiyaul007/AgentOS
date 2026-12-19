"""LangGraph SQLite checkpointer management for AgentOS."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from langgraph.checkpoint.sqlite import SqliteSaver

from config import get_settings


@contextmanager
def get_sqlite_checkpointer(db_path: Path | str | None = None) -> Iterator[SqliteSaver]:
    """Yield a LangGraph SqliteSaver backed by a local SQLite database."""
    settings = get_settings()
    resolved = Path(db_path) if db_path is not None else settings.resolved_checkpoint_db_path
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved), check_same_thread=False, timeout=30.0)
    try:
        saver = SqliteSaver(conn)
        saver.setup()
        yield saver
    finally:
        conn.close()
