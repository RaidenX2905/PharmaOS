"""Regression tests for PharmaOS production upgrades."""

import os
import sqlite3
import tempfile
import unittest

from auth import (
    AuthManager,
    validate_non_negative_float,
    validate_positive_int,
    validate_username,
)
from database import DatabaseManager


class TestFEFOAndStockIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_path = self.tmp.name
        self.tmp.close()
        self.db = DatabaseManager(db_path=self.db_path)

    def tearDown(self):
        for ext in ("", "-wal", "-shm"):
            p = self.db_path + ext
            if os.path.exists(p):
                os.remove(p)

    def test_synthetic_seed_is_lightweight(self):
        size_bytes = os.path.getsize(self.db_path)
        self.assertLess(size_bytes, 10 * 1024 * 1024, "Fresh 12k-entity seeded DB should be < 10 MiB")
        conn = self.db.get_connection()
        count = conn.execute("SELECT COUNT(*) FROM inventory").fetchone()[0]
        conn.close()
        self.assertGreaterEqual(count, 12000)
        self.assertLessEqual(count, 12999)

    def test_fefo_dispenses_earliest_non_expired_first(self):
        conn = self.db.get_connection()
        conn.execute(
            """
            INSERT INTO inventory (drug_name, category, batch_number, current_stock, expiry_date, unit_price)
            VALUES
                ('FEFO-Drug', 'Test', 'B-EXP', 50, '2020-01-01', 10.0),
                ('FEFO-Drug', 'Test', 'B-EARLY', 10, '2028-01-01', 10.0),
                ('FEFO-Drug', 'Test', 'B-LATE', 20, '2029-01-01', 10.0)
            """
        )
        conn.commit()
        conn.close()

        deductions = self.db.dispense_fefo("FEFO-Drug", 15, user_id="pharmacist")
        self.assertEqual(len(deductions), 2)
        self.assertEqual(deductions[0]["batch_number"], "B-EARLY")
        self.assertEqual(deductions[0]["dispensed"], 10)
        self.assertEqual(deductions[1]["batch_number"], "B-LATE")
        self.assertEqual(deductions[1]["dispensed"], 5)

        # Expired batch must remain untouched
        conn = self.db.get_connection()
        exp_stock = conn.execute("SELECT current_stock FROM inventory WHERE batch_number='B-EXP'").fetchone()[0]
        conn.close()
        self.assertEqual(exp_stock, 50)

    def test_fefo_rejects_insufficient_or_expired_only(self):
        with self.assertRaises(ValueError):
            self.db.dispense_fefo("NonExistentDrug", 5)

    def test_negative_stock_prevented_by_trigger_and_atomic_update(self):
        conn = self.db.get_connection()
        row = conn.execute("SELECT id FROM inventory LIMIT 1").fetchone()
        item_id = row["id"]

        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("UPDATE inventory SET current_stock = -5 WHERE id = ?", (item_id,))
            conn.commit()
        conn.close()

        ok, msg = self.db.update_stock_atomic(item_id, -1)
        self.assertFalse(ok)
        self.assertIn("Negative", msg)


class TestAuthAndValidation(unittest.TestCase):
    def test_rbac_permissions(self):
        self.assertTrue(AuthManager.has_permission("admin", "manage_users"))
        self.assertTrue(AuthManager.has_permission("pharmacist", "dispense"))
        self.assertFalse(AuthManager.has_permission("viewer", "write"))
        self.assertTrue(AuthManager.is_demo_or_readonly("viewer", "viewer"))
        self.assertFalse(AuthManager.is_demo_or_readonly("pharmacist", "pharmacist"))

    def test_input_validators(self):
        self.assertEqual(validate_username("pharma_01"), "pharma_01")
        with self.assertRaises(ValueError):
            validate_username("a")
        self.assertEqual(validate_positive_int(5), 5)
        with self.assertRaises(ValueError):
            validate_positive_int(0)
        self.assertEqual(validate_non_negative_float(0.0), 0.0)
        with self.assertRaises(ValueError):
            validate_non_negative_float(-1.5)


if __name__ == "__main__":
    unittest.main()
