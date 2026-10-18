"""Stars & Pines V2 — Database connection.

Thin wrapper around sqlite3. No ORM. No magic.
The .db file is the source of truth.
"""

import sqlite3
import os
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv

# Load local configuration before DB_PATH and security modules capture the process env.
load_dotenv()

# Database path — defaults to ./sp_v2.db in project root
DB_PATH = os.environ.get("SP_DB_PATH", str(Path(__file__).resolve().parent.parent / "sp_v2.db"))


def get_connection() -> sqlite3.Connection:
    """Return a new SQLite connection with WAL mode and foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # dict-like access
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db():
    """Context manager for database connections. Commits on success, rolls back on error."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(schema_path: str | None = None):
    """Create the schema and apply additive, restart-safe compatibility migrations."""
    if schema_path is None:
        schema_path = str(Path(__file__).resolve().parent / "schema.sql")

    conn = get_connection()
    try:
        with open(schema_path, "r") as f:
            schema_sql = f.read()
        conn.executescript(schema_sql)
        migrations = {
            "staff": [("pin_hash", "TEXT"), ("photo_url", "TEXT"), ("whatsapp", "TEXT"), ("display_order", "INTEGER DEFAULT 0")],
            "stays": [("booking_number", "INTEGER"), ("expected_checkout", "TEXT")],
            "orders": [("idempotency_key", "TEXT"), ("request_hash", "TEXT")],
            "ledger_entries": [("payment_id", "TEXT")],
            "payments": [("idempotency_key", "TEXT")],
        }
        for table, columns in migrations.items():
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for name, declaration in columns:
                if name not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")

        rows = conn.execute(
            "SELECT id FROM stays WHERE booking_number IS NULL ORDER BY created_at, id"
        ).fetchall()
        next_number = conn.execute(
            "SELECT COALESCE(MAX(booking_number), 0) + 1 FROM stays"
        ).fetchone()[0]
        for row in rows:
            conn.execute("UPDATE stays SET booking_number = ? WHERE id = ?", (next_number, row["id"]))
            next_number += 1
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_payments_idempotency ON payments(idempotency_key) WHERE idempotency_key IS NOT NULL")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_idempotency ON orders(idempotency_key) WHERE idempotency_key IS NOT NULL")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_ledger_payment ON ledger_entries(payment_id) WHERE payment_id IS NOT NULL")
        conn.commit()
    finally:
        conn.close()
