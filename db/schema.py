"""Database schema initialization, indexes, triggers, and safe migrations."""

import sqlite3
from typing import List


INDEX_STATEMENTS: List[str] = [
    "CREATE INDEX IF NOT EXISTS idx_inventory_drug_name ON inventory(drug_name)",
    "CREATE INDEX IF NOT EXISTS idx_inventory_category ON inventory(category)",
    "CREATE INDEX IF NOT EXISTS idx_inventory_expiry_date ON inventory(expiry_date)",
    "CREATE INDEX IF NOT EXISTS idx_inventory_stock ON inventory(current_stock)",
    "CREATE INDEX IF NOT EXISTS idx_transactions_drug_date ON transactions(drug_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(transaction_type)",
    "CREATE INDEX IF NOT EXISTS idx_consumption_drug_date ON consumption_patterns(drug_id, date)",
    "CREATE INDEX IF NOT EXISTS idx_alerts_resolved_sev ON alerts(is_resolved, severity)",
    "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_trail(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
]


def create_tables(cursor: sqlite3.Cursor) -> None:
    """Create all core PharmaOS tables if they do not exist."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drug_name TEXT NOT NULL,
            category TEXT NOT NULL,
            manufacturer TEXT,
            batch_number TEXT UNIQUE NOT NULL,
            current_stock INTEGER DEFAULT 0 CHECK(current_stock >= 0),
            minimum_stock INTEGER DEFAULT 10 CHECK(minimum_stock >= 0),
            unit_price REAL DEFAULT 0.0 CHECK(unit_price >= 0),
            per_tablet_price REAL DEFAULT 0.0,
            per_sheet_price REAL DEFAULT 0.0,
            tablets_per_sheet INTEGER DEFAULT 10,
            expiry_date DATE,
            supplier_name TEXT,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    migrate_inventory_columns(cursor)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drug_id INTEGER,
            transaction_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL,
            total_amount REAL,
            reference_number TEXT,
            notes TEXT,
            department TEXT,
            user_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (drug_id) REFERENCES inventory (id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            contact_person TEXT,
            phone TEXT,
            email TEXT,
            address TEXT,
            lead_time_days INTEGER DEFAULT 7,
            reliability_score REAL DEFAULT 5.0,
            cost_rating REAL DEFAULT 5.0,
            quality_score REAL DEFAULT 5.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE NOT NULL,
            supplier_id INTEGER,
            drug_id INTEGER,
            quantity INTEGER NOT NULL,
            unit_price REAL,
            total_amount REAL,
            status TEXT DEFAULT 'pending',
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expected_delivery DATE,
            actual_delivery DATE,
            notes TEXT,
            FOREIGN KEY (supplier_id) REFERENCES suppliers (id),
            FOREIGN KEY (drug_id) REFERENCES inventory (id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS drug_interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drug1_name TEXT NOT NULL,
            drug2_name TEXT NOT NULL,
            severity TEXT NOT NULL,
            description TEXT,
            recommendation TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS consumption_patterns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drug_id INTEGER,
            date DATE NOT NULL,
            quantity_consumed INTEGER NOT NULL,
            department TEXT,
            FOREIGN KEY (drug_id) REFERENCES inventory (id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT NOT NULL,
            drug_id INTEGER,
            message TEXT NOT NULL,
            severity TEXT DEFAULT 'medium',
            is_resolved INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TIMESTAMP,
            FOREIGN KEY (drug_id) REFERENCES inventory (id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'pharmacist',
            full_name TEXT,
            email TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_trail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            action TEXT NOT NULL,
            table_name TEXT,
            record_id INTEGER,
            old_values TEXT,
            new_values TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    ensure_triggers_and_indexes(cursor)


def migrate_inventory_columns(cursor: sqlite3.Cursor) -> None:
    """Safely add missing columns to existing inventory tables."""
    cursor.execute("PRAGMA table_info(inventory)")
    columns = {col[1] for col in cursor.fetchall()}

    if "per_tablet_price" not in columns:
        cursor.execute("ALTER TABLE inventory ADD COLUMN per_tablet_price REAL DEFAULT 0.0")
    if "per_sheet_price" not in columns:
        cursor.execute("ALTER TABLE inventory ADD COLUMN per_sheet_price REAL DEFAULT 0.0")
    if "tablets_per_sheet" not in columns:
        cursor.execute("ALTER TABLE inventory ADD COLUMN tablets_per_sheet INTEGER DEFAULT 10")


def ensure_triggers_and_indexes(cursor: sqlite3.Cursor) -> None:
    """Ensure negative-stock triggers and performance indexes exist."""
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_inventory_no_negative_insert
        BEFORE INSERT ON inventory
        WHEN NEW.current_stock < 0
        BEGIN
            SELECT RAISE(ABORT, 'Negative inventory stock is not permitted');
        END;
    """)
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_inventory_no_negative_update
        BEFORE UPDATE OF current_stock ON inventory
        WHEN NEW.current_stock < 0
        BEGIN
            SELECT RAISE(ABORT, 'Negative inventory stock is not permitted');
        END;
    """)

    for stmt in INDEX_STATEMENTS:
        cursor.execute(stmt)
