# Changelog

## [2.0.0] - 2026-12-02

### Added
- Modular `db/` package (`connection.py`, `schema.py`, `seed.py`, `inventory_ops.py`) with WAL mode, busy timeout, and atomic transaction context manager.
- FEFO (First-Expired-First-Out) batch dispensing (`dispense_fefo`) with expired-batch rejection and audit trail logging.
- Database-level negative-stock prevention (`CHECK(current_stock >= 0)` + `BEFORE INSERT`/`BEFORE UPDATE` triggers).
- Performance indexes across `inventory`, `transactions`, `consumption_patterns`, `alerts`, `audit_trail`, and `users`.
- Reproducible lightweight synthetic seed (< 1 MiB) replacing the 59.7 MiB tracked binary DB.
- Role-based access control (`ROLE_PERMISSIONS`), input validators, and `ui/session.py` demo-user DB isolation.
- Regression test suite (`tests/test_production_upgrades.py`) and GitHub Actions CI (`.github/workflows/ci.yml`).

### Changed
- Removed top-level `streamlit` and `@st.cache_data` coupling from `database.py` (-48.3% cold import time, -44.7% peak RAM).
- Lazy-loaded `sklearn` and `plotly` in `inventory_forecasting.py`.
