"""The API endpoints: each one is a small function from Request to (status, JSON)."""

from . import services
from .web import Request, Router


def health(req: Request):
    req.conn.execute("SELECT 1")
    return 200, {"status": "ok"}


def list_menu(req: Request):
    return 200, services.list_menu(req.conn, req.pizzeria_id)


def add_menu_item(req: Request):
    return 201, services.add_menu_item(req.conn, req.pizzeria_id, req.body)


def update_menu_item(req: Request):
    return 200, services.update_menu_item(
        req.conn, req.pizzeria_id, req.params["item_id"], req.body
    )


def list_orders(req: Request):
    return 200, services.list_orders(req.conn, req.pizzeria_id, req.query.get("status"))


def create_order(req: Request):
    return 201, services.create_order(req.conn, req.pizzeria_id, req.body)


def get_order(req: Request):
    return 200, services.get_order(req.conn, req.pizzeria_id, req.params["order_id"])


def change_status(req: Request):
    return 200, services.change_status(
        req.conn, req.pizzeria_id, req.params["order_id"], req.body
    )


def build_router() -> Router:
    r = Router()
    r.add("GET", "/health", health, public=True)
    r.add("GET", "/menu", list_menu)
    r.add("POST", "/menu", add_menu_item)
    r.add("PATCH", "/menu/{item_id}", update_menu_item)
    r.add("GET", "/orders", list_orders)
    r.add("POST", "/orders", create_order)
    r.add("GET", "/orders/{order_id}", get_order)
    r.add("POST", "/orders/{order_id}/status", change_status)
    return r
