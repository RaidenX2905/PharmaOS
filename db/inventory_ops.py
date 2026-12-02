"""Inventory CRUD, FEFO dispensing, expiry checks, and stock integrity operations."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from db.connection import create_connection, transaction


def dispense_stock_fefo(
    db_path: str,
    drug_name: str,
    quantity: int,
    reference_number: Optional[str] = None,
    notes: Optional[str] = None,
    department: str = "Pharmacy",
    user_id: str = "system",
    allow_expired: bool = False,
) -> List[Dict[str, Any]]:
    """Dispense stock using First-Expired-First-Out (FEFO) batch ordering.

    Rejects expired batches (unless allow_expired=True) and prevents negative stock.
    Returns list of batch deductions made.
    """
    if quantity <= 0:
        raise ValueError("Dispense quantity must be greater than zero.")

    today_str = datetime.now().strftime("%Y-%m-%d")
    deductions: List[Dict[str, Any]] = []

    with transaction(db_path) as conn:
        if allow_expired:
            batches = conn.execute(
                """
                SELECT id, batch_number, current_stock, unit_price, expiry_date
                FROM inventory
                WHERE drug_name = ? AND current_stock > 0
                ORDER BY COALESCE(expiry_date, '9999-12-31') ASC, id ASC
                """,
                (drug_name,),
            ).fetchall()
        else:
            batches = conn.execute(
                """
                SELECT id, batch_number, current_stock, unit_price, expiry_date
                FROM inventory
                WHERE drug_name = ?
                  AND current_stock > 0
                  AND (expiry_date IS NULL OR expiry_date >= ?)
                ORDER BY COALESCE(expiry_date, '9999-12-31') ASC, id ASC
                """,
                (drug_name, today_str),
            ).fetchall()

        total_available = sum(int(b["current_stock"]) for b in batches)
        if total_available < quantity:
            raise ValueError(
                f"Insufficient non-expired stock for '{drug_name}': "
                f"requested {quantity}, available {total_available}."
            )

        remaining = quantity
        for batch in batches:
            if remaining <= 0:
                break
            batch_id = batch["id"]
            avail = int(batch["current_stock"])
            take = min(avail, remaining)
            new_stock = avail - take
            unit_price = float(batch["unit_price"] or 0.0)

            conn.execute(
                """
                UPDATE inventory
                SET current_stock = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (new_stock, batch_id),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    drug_id, transaction_type, quantity, unit_price, total_amount,
                    reference_number, notes, department, user_id
                ) VALUES (?, 'DISPENSE', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    take,
                    unit_price,
                    round(take * unit_price, 2),
                    reference_number or f"FEFO-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    notes or f"FEFO dispense ({batch['batch_number']})",
                    department,
                    user_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_trail (user_id, action, table_name, record_id, old_values, new_values)
                VALUES (?, 'DISPENSE_FEFO', 'inventory', ?, ?, ?)
                """,
                (user_id, batch_id, f"stock={avail}", f"stock={new_stock}"),
            )

            deductions.append(
                {
                    "drug_id": batch_id,
                    "batch_number": batch["batch_number"],
                    "expiry_date": batch["expiry_date"],
                    "dispensed": take,
                    "remaining_stock": new_stock,
                }
            )
            remaining -= take

    return deductions


def update_stock_atomic(
    db_path: str,
    item_id: int,
    new_stock: int,
    transaction_type: str = "ADJUSTMENT",
    notes: Optional[str] = None,
    user_id: str = "system",
) -> Tuple[bool, str]:
    """Atomically set stock level for an item, preventing negative stock."""
    if new_stock < 0:
        return False, "Negative stock is not permitted."

    try:
        with transaction(db_path) as conn:
            row = conn.execute(
                "SELECT current_stock, unit_price FROM inventory WHERE id = ?",
                (item_id,),
            ).fetchone()
            if not row:
                return False, f"Item {item_id} not found."

            old_stock = int(row["current_stock"])
            diff = new_stock - old_stock
            unit_price = float(row["unit_price"] or 0.0)

            conn.execute(
                "UPDATE inventory SET current_stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_stock, item_id),
            )
            conn.execute(
                """
                INSERT INTO transactions (drug_id, transaction_type, quantity, unit_price, total_amount, notes, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (item_id, transaction_type, abs(diff), unit_price, round(abs(diff) * unit_price, 2), notes or "", user_id),
            )
        return True, "Stock updated successfully."
    except Exception as exc:
        return False, str(exc)


def get_expiring_batches(db_path: str, days: int = 30) -> List[Dict[str, Any]]:
    """Return non-zero stock batches expiring within `days` days (or already expired)."""
    conn = create_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, drug_name, category, batch_number, current_stock, expiry_date,
                   CAST(julianday(expiry_date) - julianday('now') AS INTEGER) AS days_until_expiry
            FROM inventory
            WHERE current_stock > 0
              AND expiry_date IS NOT NULL
              AND julianday(expiry_date) - julianday('now') <= ?
            ORDER BY expiry_date ASC
            """,
            (days,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
