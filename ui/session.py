"""Session isolation, demo-mode sandboxing, and RBAC helpers for Streamlit UI."""

import os
import shutil
import tempfile
import streamlit as st
from auth import AuthManager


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
                shutil.copy2(base_db_path, demo_db)
            st.session_state["demo_db_path"] = demo_db
        return demo_db

    return base_db_path


def can_modify_inventory() -> bool:
    """Return True if current session user has write/dispense permission."""
    user = st.session_state.get("user") or {}
    return AuthManager.has_permission(user.get("role"), "write")
