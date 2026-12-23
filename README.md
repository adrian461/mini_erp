# Mini-ERP Backend

A lightweight inventory and order-management backend built with **FastAPI**, **PostgreSQL 16** (Docker), and **Psycopg 3**.

## Architecture & Highlights
- **Separated backend layout:** `db.py` manages database connections and transactions; `main.py` defines API routes, validation, and business rules.
- **Computed stock:** Inventory is derived from movements via the `v_current_stock` database view.
- **Idempotency:** Supports `Idempotency-Key` so retried requests do not duplicate orders.
- **Concurrency & state guards:** Uses row locking (`FOR UPDATE`) and status checks, returning `409 Conflict` on invalid transitions (such as confirming an already confirmed order).

## Project Structure
- `backend/` — FastAPI application (`main.py`, `db.py`)
- `db/` — Database schema / SQL scripts
- `docs/` — Project documentation and diagrams
- `docker-compose.yml` — PostgreSQL 16 container setup

## Running Locally
1. Start PostgreSQL with Docker Desktop (`docker compose up -d`).
2. Ensure your database schema/seed scripts in `db/` are applied.
3. Create and activate a Python virtual environment inside `backend/`, install dependencies (`fastapi`, `uvicorn`, `psycopg[binary]`), and start the API:
   ```bash
   uvicorn main:app --reload
