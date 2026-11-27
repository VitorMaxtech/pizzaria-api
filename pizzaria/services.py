"""Business rules: pizzerias, menu and orders.

Nothing here knows about HTTP. Every function receives the connection and,
when it touches tenant data, the pizzeria_id (DEVNOTE 02).
"""

import hashlib
import secrets
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .errors import Conflict, NotFound, ValidationError

# DEVNOTE 04: the order life cycle as a table. A status can only move to the
# statuses listed for it; "delivered" and "cancelled" are final.
TRANSITIONS: dict[str, set[str]] = {
    "received": {"preparing", "cancelled"},
    "preparing": {"out_for_delivery", "cancelled"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}

MAX_ITEMS_PER_ORDER = 30
MAX_QUANTITY = 20


# ---------------------------------------------------------------- validation
# DEVNOTE 06: small helpers instead of a validation library.

def _text(data: dict, field: str, max_len: int) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"'{field}' must be a non-empty string")
    value = value.strip()
    if len(value) > max_len:
        raise ValidationError(f"'{field}' must have at most {max_len} characters")
    return value


def _int(data: dict, field: str, low: int, high: int) -> int:
    value = data.get(field)
    # bool is a subclass of int in Python: True would pass as 1 without this check.
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"'{field}' must be an integer")
    if not low <= value <= high:
        raise ValidationError(f"'{field}' must be between {low} and {high}")
    return value


def _bool(data: dict, field: str) -> bool:
    value = data.get(field)
    if not isinstance(value, bool):
        raise ValidationError(f"'{field}' must be true or false")
    return value


# ----------------------------------------------------------------- pizzerias

def hash_api_key(key: str) -> str:
    # DEVNOTE 02: we store only the hash, like a password. A leaked database
    # does not leak working keys.
    return hashlib.sha256(key.encode()).hexdigest()


def create_pizzeria(conn: sqlite3.Connection, name: str) -> tuple[int, str]:
    """Create a tenant. Returns (id, api_key); the key is shown only once."""
    api_key = "pz_" + secrets.token_urlsafe(24)
    with conn:
        cur = conn.execute(
            "INSERT INTO pizzerias (name, api_key_hash) VALUES (?, ?)",
            (name, hash_api_key(api_key)),
        )
    return cur.lastrowid, api_key


def pizzeria_id_for_key(conn: sqlite3.Connection, api_key: str) -> int | None:
    row = conn.execute(
        "SELECT id FROM pizzerias WHERE api_key_hash = ?", (hash_api_key(api_key),)
    ).fetchone()
    return row["id"] if row else None


# ---------------------------------------------------------------------- menu

def _menu_item(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "price_cents": row["price_cents"],
        "available": bool(row["available"]),
    }


def list_menu(conn: sqlite3.Connection, pizzeria_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM menu_items WHERE pizzeria_id = ? ORDER BY name", (pizzeria_id,)
    ).fetchall()
    return [_menu_item(r) for r in rows]


def get_menu_item(conn: sqlite3.Connection, pizzeria_id: int, item_id: int) -> dict:
    row = conn.execute(
        "SELECT * FROM menu_items WHERE id = ? AND pizzeria_id = ?", (item_id, pizzeria_id)
    ).fetchone()
    if row is None:
        raise NotFound(f"menu item {item_id} not found")
    return _menu_item(row)


def add_menu_item(conn: sqlite3.Connection, pizzeria_id: int, data: dict) -> dict:
    name = _text(data, "name", 80)
    price = _int(data, "price_cents", 1, 1_000_000)
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO menu_items (pizzeria_id, name, price_cents) VALUES (?, ?, ?)",
                (pizzeria_id, name, price),
            )
    except sqlite3.IntegrityError:
        # The UNIQUE (pizzeria_id, name) constraint is the real guard;
        # checking first and inserting after would race.
        raise Conflict(f"there is already a menu item called '{name}'") from None
    return get_menu_item(conn, pizzeria_id, cur.lastrowid)


def update_menu_item(
    conn: sqlite3.Connection, pizzeria_id: int, item_id: int, data: dict
) -> dict:
    get_menu_item(conn, pizzeria_id, item_id)  # 404 if it is not ours

    changes: dict[str, Any] = {}
    if "price_cents" in data:
        changes["price_cents"] = _int(data, "price_cents", 1, 1_000_000)
    if "available" in data:
        changes["available"] = int(_bool(data, "available"))
    if not changes:
        raise ValidationError("send 'price_cents' and/or 'available'")

    # Column names come from our own dict keys above, never from the client.
    assignments = ", ".join(f"{column} = ?" for column in changes)
    with conn:
        conn.execute(
            f"UPDATE menu_items SET {assignments} WHERE id = ? AND pizzeria_id = ?",
            (*changes.values(), item_id, pizzeria_id),
        )
    return get_menu_item(conn, pizzeria_id, item_id)


# -------------------------------------------------------------------- orders

def get_order(conn: sqlite3.Connection, pizzeria_id: int, order_id: int) -> dict:
    row = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND pizzeria_id = ?", (order_id, pizzeria_id)
    ).fetchone()
    if row is None:
        raise NotFound(f"order {order_id} not found")
    items = conn.execute(
        "SELECT menu_item_id, name, unit_price_cents, quantity"
        " FROM order_items WHERE order_id = ? ORDER BY rowid",
        (order_id,),
    ).fetchall()
    return {
        "id": row["id"],
        "customer_name": row["customer_name"],
        "status": row["status"],
        "total_cents": row["total_cents"],
        "created_at": row["created_at"],
        "items": [dict(i) for i in items],
    }


def list_orders(
    conn: sqlite3.Connection, pizzeria_id: int, status: str | None = None
) -> list[dict]:
    if status is not None and status not in TRANSITIONS:
        raise ValidationError(f"unknown status '{status}'")
    sql = "SELECT id FROM orders WHERE pizzeria_id = ?"
    params: list[Any] = [pizzeria_id]
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY id DESC"
    # Simple on purpose: one query per order. See the Study section of DEVNOTE 07.
    return [get_order(conn, pizzeria_id, r["id"]) for r in conn.execute(sql, params)]


def create_order(conn: sqlite3.Connection, pizzeria_id: int, data: dict) -> dict:
    customer = _text(data, "customer_name", 80)
    raw_items = data.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ValidationError("'items' must be a non-empty list")
    if len(raw_items) > MAX_ITEMS_PER_ORDER:
        raise ValidationError(f"an order can have at most {MAX_ITEMS_PER_ORDER} lines")

    # Merge repeated items: [{id 1, qty 1}, {id 1, qty 2}] becomes {1: 3}.
    quantities: dict[int, int] = {}
    for raw in raw_items:
        if not isinstance(raw, dict):
            raise ValidationError("each item must be an object")
        item_id = _int(raw, "menu_item_id", 1, 2**31)
        qty = _int(raw, "quantity", 1, MAX_QUANTITY)
        quantities[item_id] = quantities.get(item_id, 0) + qty
    for item_id, qty in quantities.items():
        if qty > MAX_QUANTITY:
            raise ValidationError(f"item {item_id}: at most {MAX_QUANTITY} units")

    # DEVNOTE 03: the price comes from OUR database, never from the client.
    placeholders = ", ".join("?" for _ in quantities)
    rows = conn.execute(
        f"SELECT id, name, price_cents, available FROM menu_items"
        f" WHERE pizzeria_id = ? AND id IN ({placeholders})",
        (pizzeria_id, *quantities),
    ).fetchall()
    menu = {r["id"]: r for r in rows}

    for item_id in quantities:
        if item_id not in menu:
            # DEVNOTE 02: same message whether the item does not exist or
            # belongs to another pizzeria. We never confirm other tenants' ids.
            raise ValidationError(f"menu item {item_id} does not exist")
        if not menu[item_id]["available"]:
            raise ValidationError(f"'{menu[item_id]['name']}' is not available right now")

    total = sum(menu[i]["price_cents"] * q for i, q in quantities.items())
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # DEVNOTE 03: the order and its items are saved in one transaction.
    # `with conn` commits at the end, or rolls everything back on an exception.
    with conn:
        cur = conn.execute(
            "INSERT INTO orders (pizzeria_id, customer_name, status, total_cents, created_at)"
            " VALUES (?, ?, 'received', ?, ?)",
            (pizzeria_id, customer, total, now),
        )
        order_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO order_items (order_id, menu_item_id, name, unit_price_cents, quantity)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                (order_id, i, menu[i]["name"], menu[i]["price_cents"], q)
                for i, q in quantities.items()
            ],
        )
    return get_order(conn, pizzeria_id, order_id)


def change_status(
    conn: sqlite3.Connection, pizzeria_id: int, order_id: int, data: dict
) -> dict:
    new_status = _text(data, "status", 30)
    if new_status not in TRANSITIONS:
        raise ValidationError(f"unknown status '{new_status}'")

    order = get_order(conn, pizzeria_id, order_id)
    current = order["status"]
    if new_status not in TRANSITIONS[current]:
        allowed = ", ".join(sorted(TRANSITIONS[current])) or "nothing (final status)"
        raise Conflict(f"cannot go from '{current}' to '{new_status}'; allowed: {allowed}")

    # DEVNOTE 04: "AND status = ?" makes the update conditional. If something
    # changed the order since we read it, no row is updated and we report it.
    with conn:
        cur = conn.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND pizzeria_id = ? AND status = ?",
            (new_status, order_id, pizzeria_id, current),
        )
    if cur.rowcount == 0:
        raise Conflict("the order changed while we were updating it; try again")
    return get_order(conn, pizzeria_id, order_id)
