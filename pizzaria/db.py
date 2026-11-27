"""Database connection and schema (SQLite)."""

import sqlite3

# DEVNOTE 02: every business table has a pizzeria_id column (multi-tenancy).
# DEVNOTE 03: money is stored as integer cents, and order items keep a snapshot
#             of the name and price at the moment of the order.
SCHEMA = """
CREATE TABLE IF NOT EXISTS pizzerias (
    id            INTEGER PRIMARY KEY,
    name          TEXT    NOT NULL,
    api_key_hash  TEXT    NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS menu_items (
    id           INTEGER PRIMARY KEY,
    pizzeria_id  INTEGER NOT NULL REFERENCES pizzerias(id),
    name         TEXT    NOT NULL,
    price_cents  INTEGER NOT NULL CHECK (price_cents > 0),
    available    INTEGER NOT NULL DEFAULT 1 CHECK (available IN (0, 1)),
    UNIQUE (pizzeria_id, name)
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY,
    pizzeria_id    INTEGER NOT NULL REFERENCES pizzerias(id),
    customer_name  TEXT    NOT NULL,
    status         TEXT    NOT NULL,
    total_cents    INTEGER NOT NULL CHECK (total_cents > 0),
    created_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id          INTEGER NOT NULL REFERENCES orders(id),
    menu_item_id      INTEGER NOT NULL REFERENCES menu_items(id),
    name              TEXT    NOT NULL,
    unit_price_cents  INTEGER NOT NULL,
    quantity          INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX IF NOT EXISTS idx_orders_tenant_status ON orders (pizzeria_id, status);
CREATE INDEX IF NOT EXISTS idx_menu_tenant ON menu_items (pizzeria_id);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    """Open the database, turn on foreign keys and create the tables."""
    # DEVNOTE 05: the server handles one request at a time, so one shared
    # connection is safe. check_same_thread=False lets the tests run the
    # server in a background thread.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["name"]
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite leaves this off by default
    conn.executescript(SCHEMA)
    return conn
