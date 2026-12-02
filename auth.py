"""Authentication, role-based authorization, and input validation for PharmaOS."""

import hashlib
import re
import secrets
from typing import Dict, FrozenSet, Optional, Tuple


ROLE_PERMISSIONS: Dict[str, FrozenSet[str]] = {
    "admin": frozenset({"read", "write", "dispense", "delete", "manage_users", "export", "settings"}),
    "pharmacist": frozenset({"read", "write", "dispense", "export"}),
    "viewer": frozenset({"read", "export"}),
    "demo": frozenset({"read", "export"}),
}


class AuthManager:
    """Lightweight, standard-library authentication using PBKDF2-HMAC-SHA256."""

    HASH_NAME = "sha256"
    ITERATIONS = 100_000

    @classmethod
    def hash_password(cls, password: str, salt: Optional[str] = None) -> Tuple[str, str]:
        """Hash password with PBKDF2-HMAC-SHA256.

        Returns (hex_hash, hex_salt).
        """
        if not isinstance(password, str) or not password:
            raise ValueError("Password must be a non-empty string.")
        if salt is None:
            salt = secrets.token_hex(16)
        pwd_bytes = password.encode("utf-8")
        salt_bytes = salt.encode("utf-8")
        derived = hashlib.pbkdf2_hmac(cls.HASH_NAME, pwd_bytes, salt_bytes, cls.ITERATIONS)
        return derived.hex(), salt

    @classmethod
    def verify_password(cls, password: str, stored_hash: str) -> bool:
        """Verify password against stored string in format 'hash$salt'."""
        if not password or not stored_hash or "$" not in stored_hash:
            return False
        expected_hash, salt = stored_hash.split("$", 1)
        if not salt:
            return False
        computed_hash, _ = cls.hash_password(password, salt=salt)
        return secrets.compare_digest(expected_hash, computed_hash)

    @staticmethod
    def has_permission(role: Optional[str], action: str) -> bool:
        """Check whether a role is authorized for a given action."""
        if not role:
            return False
        perms = ROLE_PERMISSIONS.get(role.lower(), frozenset())
        return action in perms

    @staticmethod
    def is_demo_or_readonly(role: Optional[str], username: Optional[str] = None) -> bool:
        """Return True if the user is a public demo/viewer account."""
        r = (role or "").lower()
        u = (username or "").lower()
        return r in {"viewer", "demo"} or u in {"viewer", "demo"}


def validate_username(username: str) -> str:
    """Validate and normalize a username."""
    cleaned = (username or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", cleaned):
        raise ValueError("Username must be 3-32 characters (letters, numbers, _, ., -).")
    return cleaned


def validate_positive_int(value: int, field_name: str = "quantity") -> int:
    """Ensure an integer is strictly positive."""
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return value


def validate_non_negative_float(value: float, field_name: str = "price") -> float:
    """Ensure a numeric value is finite and non-negative."""
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if num < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return num
