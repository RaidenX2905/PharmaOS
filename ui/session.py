"""Session isolation, demo-mode sandboxing, and RBAC helpers for Streamlit UI."""

import os
import sqlite3
import tempfile
import streamlit as st
from auth import AuthManager


def _backup_sqlite_db(src_path: str, dst_path: str) -> None:
    """Create a consistent WAL-safe snapshot using SQLite's online backup API."""
    src_conn = sqlite3.connect(src_path, timeout=10.0)
    dst_conn = sqlite3.connect(dst_path, timeout=10.0)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


def get_session_db_path(base_db_path: str = "pharma_inventory.db") -> str:
    """Return an isolated temp DB copy for demo/viewer users, or the shared DB for authenticated staff."""
    user = st.session_state.get("user") or {}
    role = user.get("role")
    username = user.get("username")

    if AuthManager.is_demo_or_readonly(role, username):
        demo_db = st.session_state.get("demo_db_path")
        if not demo_db or not os.path.exists(demo_db):
            tmp = tempfile.NamedTemporaryFile(prefix="pharmaos_demo_", suffix=".db", delete=False)
            demo_db = tmp.name
            tmp.close()
            if os.path.exists(base_db_path):
                _backup_sqlite_db(base_db_path, demo_db)
            st.session_state["demo_db_path"] = demo_db
        return demo_db

    return base_db_path


def cleanup_demo_db() -> None:
    """Remove any session-scoped demo database files."""
    demo_db = st.session_state.pop("demo_db_path", None)
    if demo_db:
        for ext in ("", "-wal", "-shm"):
            p = demo_db + ext
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass


def can_modify_inventory() -> bool:
    """Return True if current session user has write/dispense permission."""
    user = st.session_state.get("user") or {}
    return AuthManager.has_permission(user.get("role"), "write")
