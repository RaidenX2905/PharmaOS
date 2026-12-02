"""SQLite connection and transaction management for PharmaOS."""

from contextlib import contextmanager
import sqlite3
from typing import Iterator


def create_connection(db_path: str, timeout: float = 10.0) -> sqlite3.Connection:
    """Create a configured SQLite connection with foreign keys and busy timeout."""
    conn = sqlite3.connect(db_path, timeout=timeout, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def configure_wal_mode(db_path: str) -> None:
    """Enable WAL journal mode once during database initialization."""
    conn = sqlite3.connect(db_path, timeout=10.0)
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    finally:
        conn.close()


@contextmanager
def transaction(db_path: str, timeout: float = 10.0) -> Iterator[sqlite3.Connection]:
    """Context manager for atomic SQLite transactions with automatic rollback."""
    conn = create_connection(db_path, timeout=timeout)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
