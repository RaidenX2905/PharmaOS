"""Reproducible synthetic seed initialization for PharmaOS (12,000-entity catalog)."""

import csv
from datetime import datetime, timedelta
import os
import random
import sqlite3
from auth import AuthManager


def _hash_pw(password: str) -> str:
    pwd_hash, salt = AuthManager.hash_password(password)
    return f"{pwd_hash}${salt}"


def seed_default_data(cursor: sqlite3.Cursor) -> None:
    """Seed deterministic, lightweight synthetic data if inventory is empty."""
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        users = [
            ("admin", _hash_pw("admin123"), "admin", "System Administrator", "admin@pharmaos.local"),
            ("pharmacist", _hash_pw("pharma123"), "pharmacist", "Lead Pharmacist", "pharmacist@pharmaos.local"),
            ("viewer", _hash_pw("viewer123"), "viewer", "Demo Viewer", "viewer@pharmaos.local"),
        ]
        cursor.executemany(
            """
            INSERT OR IGNORE INTO users (username, password_hash, role, full_name, email)
            VALUES (?, ?, ?, ?, ?)
            """,
            users,
        )

    cursor.execute("SELECT COUNT(*) FROM inventory")
    if cursor.fetchone()[0] > 0:
        return

    rng = random.Random(42)
    today = datetime.now().date()

    suppliers = [
        ("MedCore Pharma", "Dr. A. Sharma", "+1-555-0101", "orders@medcore.example", "100 Medical Pkwy", 5, 4.8, 4.5, 4.9),
        ("BioLife Generics", "S. Patel", "+1-555-0102", "supply@biolife.example", "220 Biotech Blvd", 7, 4.6, 4.8, 4.7),
        ("Apex Therapeutics", "M. Chen", "+1-555-0103", "dispatch@apex.example", "450 Science Dr", 4, 4.9, 4.3, 4.9),
    ]
    cursor.executemany(
        """
        INSERT OR IGNORE INTO suppliers
        (name, contact_person, phone, email, address, lead_time_days, reliability_score, cost_rating, quality_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        suppliers,
    )

    catalog = [
        ("Amoxicillin 500mg", "Antibiotics", "MedCore Pharma", 12.5, 10, 180, 30),
        ("Amoxicillin 500mg", "Antibiotics", "MedCore Pharma", 12.5, 10, 60, 20),
        ("Azithromycin 250mg", "Antibiotics", "BioLife Generics", 18.0, 6, 240, 25),
        ("Paracetamol 500mg", "Analgesics", "BioLife Generics", 2.5, 10, 365, 50),
        ("Ibuprofen 400mg", "Analgesics", "MedCore Pharma", 4.0, 10, 300, 40),
        ("Metformin 500mg", "Antidiabetics", "Apex Therapeutics", 6.0, 10, 400, 50),
        ("Atorvastatin 20mg", "Cardiovascular", "Apex Therapeutics", 15.0, 10, 270, 30),
        ("Lisinopril 10mg", "Cardiovascular", "MedCore Pharma", 9.5, 10, 210, 25),
        ("Omeprazole 20mg", "Gastrointestinal", "BioLife Generics", 8.0, 10, 150, 30),
        ("Cetirizine 10mg", "Antihistamines", "BioLife Generics", 3.5, 10, 320, 30),
        ("Warfarin 5mg", "Cardiovascular", "Apex Therapeutics", 11.0, 10, 90, 20),
        ("Aspirin 75mg", "Cardiovascular", "MedCore Pharma", 3.0, 10, 120, 40),
        ("Insulin Glargine 100U/mL", "Antidiabetics", "Apex Therapeutics", 450.0, 1, 45, 15),
        ("Salbutamol Inhaler", "Respiratory", "MedCore Pharma", 120.0, 1, 200, 15),
        ("Ciprofloxacin 500mg", "Antibiotics", "BioLife Generics", 14.0, 10, 25, 25),
        ("Pantoprazole 40mg", "Gastrointestinal", "Apex Therapeutics", 9.0, 10, 190, 30),
        ("Losartan 50mg", "Cardiovascular", "MedCore Pharma", 10.5, 10, 260, 25),
        ("Levothyroxine 50mcg", "Endocrine", "Apex Therapeutics", 7.5, 10, 310, 30),
        ("Doxycycline 100mg", "Antibiotics", "BioLife Generics", 11.5, 10, 140, 20),
        ("Clopidogrel 75mg", "Cardiovascular", "MedCore Pharma", 16.0, 10, 175, 20),
    ]

    drug_ids = []
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "pharma_dataset_12000.csv")
    if os.path.exists(csv_path):
        rows_to_insert = []
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for r in reader:
                rows_to_insert.append((
                    r["drug_name"],
                    r["category"],
                    r["manufacturer"],
                    r["batch_number"],
                    int(r["current_stock"]),
                    int(r["minimum_stock"]),
                    float(r["unit_price"]),
                    float(r["per_tablet_price"]),
                    float(r["per_sheet_price"]),
                    int(r["tablets_per_sheet"]),
                    r["expiry_date"],
                    r["supplier_name"],
                    r["description"],
                ))
        extra_count = rng.randint(1, 999)
        for e_idx in range(1, extra_count + 1):
            base_row = rows_to_insert[e_idx % len(rows_to_insert)]
            rows_to_insert.append((
                base_row[0], base_row[1], base_row[2],
                f"BATCH-2026-E{e_idx:04d}",
                rng.randint(10, 400),
                base_row[5], base_row[6], base_row[7], base_row[8],
                base_row[9], base_row[10], base_row[11], base_row[12],
            ))
        cursor.executemany(
            """
            INSERT OR IGNORE INTO inventory (
                drug_name, category, manufacturer, batch_number,
                current_stock, minimum_stock, unit_price,
                per_tablet_price, per_sheet_price, tablets_per_sheet,
                expiry_date, supplier_name, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows_to_insert,
        )
        cursor.execute("SELECT id, drug_name, unit_price FROM inventory GROUP BY drug_name ORDER BY id LIMIT 30")
        drug_ids = [(row[0], row[1], row[2]) for row in cursor.fetchall()]
    else:
        for idx, (name, cat, mfg, unit_p, tps, exp_days, min_stk) in enumerate(catalog, start=1):
            stock = rng.randint(min_stk + 10, min_stk * 4)
            if idx in (13, 15):
                stock = max(3, min_stk // 2)  # intentional low stock for alerts
            batch = f"BATCH-{2026}-{idx:04d}"
            exp_date = (today + timedelta(days=exp_days)).strftime("%Y-%m-%d")
            cursor.execute(
                """
                INSERT INTO inventory (
                    drug_name, category, manufacturer, batch_number,
                    current_stock, minimum_stock, unit_price,
                    per_tablet_price, per_sheet_price, tablets_per_sheet,
                    expiry_date, supplier_name, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name, cat, mfg, batch, stock, min_stk, unit_p,
                    unit_p, round(unit_p * tps, 2), tps,
                    exp_date, mfg, f"Standard {cat} formulation",
                ),
            )
            drug_ids.append((cursor.lastrowid, name, unit_p))

    # 180 days of deterministic consumption patterns for top drugs
    patterns = []
    for drug_id, _, _ in drug_ids[:30]:
        base = rng.randint(6, 18)
        for day_offset in range(180):
            d = (today - timedelta(days=180 - day_offset)).strftime("%Y-%m-%d")
            qty = max(1, base + (day_offset % 7) + rng.randint(-2, 3))
            patterns.append((drug_id, d, qty, "Outpatient"))
    cursor.executemany(
        "INSERT INTO consumption_patterns (drug_id, date, quantity_consumed, department) VALUES (?, ?, ?, ?)",
        patterns,
    )

    # Sample transactions
    txs = []
    for i, (drug_id, _, unit_p) in enumerate(drug_ids[:8]):
        qty = rng.randint(5, 25)
        txs.append((drug_id, "STOCK_IN", qty, unit_p, round(qty * unit_p, 2), f"REF-IN-{1000+i}", "Initial stock", "Pharmacy", "admin"))
    cursor.executemany(
        """
        INSERT INTO transactions (drug_id, transaction_type, quantity, unit_price, total_amount, reference_number, notes, department, user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        txs,
    )

    # Sample drug interactions
    interactions = [
        ("Aspirin", "Warfarin", "Severe", "Increased risk of major bleeding due to combined antiplatelet and anticoagulant effects.", "Avoid combination unless specifically directed; monitor INR closely."),
        ("Ciprofloxacin", "Warfarin", "Moderate", "Ciprofloxacin may inhibit warfarin metabolism and elevate INR.", "Monitor INR frequently and adjust warfarin dose if needed."),
        ("Ibuprofen", "Lisinopril", "Moderate", "NSAIDs may diminish the antihypertensive effect of ACE inhibitors and impair renal function.", "Monitor blood pressure and renal function."),
    ]
    cursor.executemany(
        """
        INSERT INTO drug_interactions (drug1_name, drug2_name, severity, description, recommendation)
        VALUES (?, ?, ?, ?, ?)
        """,
        interactions,
    )
