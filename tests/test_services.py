"""Business-rule tests: fast, no HTTP, a fresh in-memory database per test.

DEVNOTE 07: most tests live at this level, because the rules live here.
"""

import unittest

from pizzaria import services
from pizzaria.db import connect
from pizzaria.errors import Conflict, NotFound, ValidationError


class ServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = connect(":memory:")
        self.pid, _ = services.create_pizzeria(self.conn, "Pizzaria A")
        self.margherita = services.add_menu_item(
            self.conn, self.pid, {"name": "Margherita", "price_cents": 4500})
        self.guarana = services.add_menu_item(
            self.conn, self.pid, {"name": "Guaraná 2L", "price_cents": 1200})

    def tearDown(self) -> None:
        self.conn.close()

    def order(self, *items: tuple[int, int], pid: int | None = None) -> dict:
        return services.create_order(self.conn, pid or self.pid, {
            "customer_name": "Ana",
            "items": [{"menu_item_id": i, "quantity": q} for i, q in items],
        })


class MenuTests(ServiceTestCase):
    def test_duplicate_name_in_same_pizzeria_is_a_conflict(self):
        with self.assertRaises(Conflict):
            services.add_menu_item(self.conn, self.pid, {"name": "Margherita", "price_cents": 1})

    def test_same_name_in_another_pizzeria_is_fine(self):
        other, _ = services.create_pizzeria(self.conn, "Pizzaria B")
        item = services.add_menu_item(self.conn, other, {"name": "Margherita", "price_cents": 3900})
        self.assertEqual(item["price_cents"], 3900)

    def test_price_must_be_a_positive_integer(self):
        for bad in (0, -100, 45.5, "4500", True, None):
            with self.subTest(price=bad), self.assertRaises(ValidationError):
                services.add_menu_item(self.conn, self.pid, {"name": "X", "price_cents": bad})

    def test_update_price_and_availability(self):
        item = services.update_menu_item(
            self.conn, self.pid, self.margherita["id"], {"price_cents": 4700, "available": False})
        self.assertEqual(item["price_cents"], 4700)
        self.assertFalse(item["available"])


class OrderTests(ServiceTestCase):
    def test_total_is_computed_by_the_server(self):
        order = self.order((self.margherita["id"], 2), (self.guarana["id"], 1))
        self.assertEqual(order["total_cents"], 2 * 4500 + 1200)
        self.assertEqual(order["status"], "received")

    def test_repeated_items_are_merged(self):
        order = self.order((self.margherita["id"], 1), (self.margherita["id"], 2))
        self.assertEqual(len(order["items"]), 1)
        self.assertEqual(order["items"][0]["quantity"], 3)

    def test_order_keeps_the_price_it_was_sold_for(self):
        order = self.order((self.margherita["id"], 1))
        services.update_menu_item(self.conn, self.pid, self.margherita["id"], {"price_cents": 9900})
        again = services.get_order(self.conn, self.pid, order["id"])
        self.assertEqual(again["items"][0]["unit_price_cents"], 4500)
        self.assertEqual(again["total_cents"], 4500)

    def test_unavailable_item_is_rejected(self):
        services.update_menu_item(self.conn, self.pid, self.guarana["id"], {"available": False})
        with self.assertRaises(ValidationError):
            self.order((self.guarana["id"], 1))

    def test_invalid_orders(self):
        cases = {
            "no items": {"customer_name": "Ana", "items": []},
            "no name": {"items": [{"menu_item_id": self.margherita["id"], "quantity": 1}]},
            "zero quantity": {"customer_name": "Ana",
                              "items": [{"menu_item_id": self.margherita["id"], "quantity": 0}]},
            "too many after merge": {"customer_name": "Ana", "items": [
                {"menu_item_id": self.margherita["id"], "quantity": 15},
                {"menu_item_id": self.margherita["id"], "quantity": 15}]},
            "unknown item": {"customer_name": "Ana",
                             "items": [{"menu_item_id": 999, "quantity": 1}]},
        }
        for label, data in cases.items():
            with self.subTest(label), self.assertRaises(ValidationError):
                services.create_order(self.conn, self.pid, data)

    def test_filter_orders_by_status(self):
        first = self.order((self.margherita["id"], 1))
        self.order((self.guarana["id"], 1))
        services.change_status(self.conn, self.pid, first["id"], {"status": "preparing"})
        preparing = services.list_orders(self.conn, self.pid, "preparing")
        self.assertEqual([o["id"] for o in preparing], [first["id"]])


class StatusTests(ServiceTestCase):
    def test_happy_path(self):
        order = self.order((self.margherita["id"], 1))
        for status in ("preparing", "out_for_delivery", "delivered"):
            order = services.change_status(self.conn, self.pid, order["id"], {"status": status})
        self.assertEqual(order["status"], "delivered")

    def test_cannot_skip_steps(self):
        order = self.order((self.margherita["id"], 1))
        with self.assertRaises(Conflict):
            services.change_status(self.conn, self.pid, order["id"], {"status": "delivered"})

    def test_cannot_cancel_after_it_left_the_kitchen(self):
        order = self.order((self.margherita["id"], 1))
        for status in ("preparing", "out_for_delivery"):
            services.change_status(self.conn, self.pid, order["id"], {"status": status})
        with self.assertRaises(Conflict):
            services.change_status(self.conn, self.pid, order["id"], {"status": "cancelled"})

    def test_final_statuses_have_no_way_out(self):
        for status, nxt in services.TRANSITIONS.items():
            if not nxt:
                self.assertIn(status, {"delivered", "cancelled"})


class TenantIsolationTests(ServiceTestCase):
    """DEVNOTE 02: the most important tests in the project."""

    def setUp(self) -> None:
        super().setUp()
        self.other, _ = services.create_pizzeria(self.conn, "Pizzaria B")

    def test_cannot_read_another_pizzerias_order(self):
        order = self.order((self.margherita["id"], 1))
        with self.assertRaises(NotFound):
            services.get_order(self.conn, self.other, order["id"])
        self.assertEqual(services.list_orders(self.conn, self.other), [])

    def test_cannot_change_another_pizzerias_order(self):
        order = self.order((self.margherita["id"], 1))
        with self.assertRaises(NotFound):
            services.change_status(self.conn, self.other, order["id"], {"status": "cancelled"})
        self.assertEqual(services.get_order(self.conn, self.pid, order["id"])["status"], "received")

    def test_cannot_order_from_another_pizzerias_menu(self):
        with self.assertRaises(ValidationError):
            self.order((self.margherita["id"], 1), pid=self.other)

    def test_cannot_edit_another_pizzerias_menu(self):
        with self.assertRaises(NotFound):
            services.update_menu_item(
                self.conn, self.other, self.margherita["id"], {"price_cents": 1})


class ApiKeyTests(unittest.TestCase):
    def test_key_works_and_is_stored_only_as_a_hash(self):
        conn = connect(":memory:")
        pid, key = services.create_pizzeria(conn, "Pizzaria A")
        self.assertEqual(services.pizzeria_id_for_key(conn, key), pid)
        self.assertIsNone(services.pizzeria_id_for_key(conn, key + "x"))
        stored = conn.execute("SELECT api_key_hash FROM pizzerias").fetchone()[0]
        self.assertNotIn(key, stored)
        conn.close()


if __name__ == "__main__":
    unittest.main()
