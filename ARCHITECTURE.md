# PharmaOS Architecture

## Modules
- `app.py`: Streamlit UI entry point (Claude Amber theme).
- `ui/session.py`: Session-scoped demo DB isolation and RBAC write guards.
- `auth.py`: PBKDF2-HMAC-SHA256 password hashing, RBAC permissions, and input validators.
- `database.py`: Backward-compatible `DatabaseManager` facade.
- `db/connection.py`: SQLite WAL configuration, foreign keys, and `transaction()` context manager.
- `db/schema.py`: Idempotent table creation, safe column migrations, negative-stock triggers, and indexes.
- `db/seed.py`: Deterministic lightweight synthetic seed for fresh deployments.
- `db/inventory_ops.py`: Atomic FEFO dispensing, stock updates, and expiry queries.
- `inventory_forecasting.py`: Chronological 80/20 demand forecasting with naive/rolling baselines, MAE/RMSE, and lazy-loaded ML/Plotly.
- `drug_interactions.py`: Evidence-based drug interaction checker.
