"""HTTP tests: a real server on a free port, real requests with urllib.

DEVNOTE 07: fewer tests here; they check the HTTP contract (status codes,
JSON shape, auth), not the business rules again.
"""

import json
import threading
import unittest
import urllib.error
import urllib.request

from pizzaria import services
from pizzaria.app import build_router
from pizzaria.db import connect
from pizzaria.web import MAX_BODY_BYTES, make_server


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conn = connect(":memory:")
        cls.pid, cls.key = services.create_pizzeria(cls.conn, "Pizzaria A")
        _, cls.other_key = services.create_pizzeria(cls.conn, "Pizzaria B")
        cls.item = services.add_menu_item(
            cls.conn, cls.pid, {"name": "Calabresa", "price_cents": 4800})
        cls.server = make_server(cls.conn, build_router(), "127.0.0.1", 0)  # port 0 = any free port
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.conn.close()

    def call(self, method: str, path: str, body=None, key: str | None = "default",
             raw: bytes | None = None) -> tuple[int, dict, dict]:
        headers = {"Content-Type": "application/json"}
        if key == "default":
            key = self.key
        if key:
            headers["X-Api-Key"] = key
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, json.loads(res.read() or b"null"), dict(res.headers)
        except urllib.error.HTTPError as e:
            with e:  # an HTTPError is also an open response; close it
                return e.code, json.loads(e.read() or b"null"), dict(e.headers)

    def new_order(self, key: str | None = "default") -> tuple[int, dict, dict]:
        return self.call("POST", "/orders", {
            "customer_name": "Bruno",
            "items": [{"menu_item_id": self.item["id"], "quantity": 2}],
        }, key=key)


class ApiTests(ApiTestCase):
    def test_health_is_public(self):
        status, body, _ = self.call("GET", "/health", key=None)
        self.assertEqual((status, body), (200, {"status": "ok"}))

    def test_requires_api_key(self):
        for key in (None, "pz_wrong"):
            with self.subTest(key=key):
                status, body, _ = self.call("GET", "/menu", key=key)
                self.assertEqual(status, 401)
                self.assertEqual(body["error"]["code"], "unauthorized")

    def test_full_order_flow(self):
        status, order, _ = self.new_order()
        self.assertEqual(status, 201)
        self.assertEqual(order["total_cents"], 9600)

        status, order, _ = self.call("POST", f"/orders/{order['id']}/status", {"status": "preparing"})
        self.assertEqual((status, order["status"]), (200, "preparing"))

        status, orders, _ = self.call("GET", "/orders?status=preparing")
        self.assertIn(order["id"], [o["id"] for o in orders])

    def test_other_pizzeria_gets_404_not_403(self):
        _, order, _ = self.new_order()
        status, body, _ = self.call("GET", f"/orders/{order['id']}", key=self.other_key)
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")

    def test_invalid_transition_is_409(self):
        _, order, _ = self.new_order()
        status, body, _ = self.call("POST", f"/orders/{order['id']}/status", {"status": "delivered"})
        self.assertEqual(status, 409)
        self.assertIn("allowed", body["error"]["message"])

    def test_validation_error_is_422(self):
        status, body, _ = self.call("POST", "/menu", {"name": "", "price_cents": 10})
        self.assertEqual((status, body["error"]["code"]), (422, "validation_error"))

    def test_bad_json_is_400(self):
        for raw in (b"{not json", b"[1, 2]", b"\xff\xfe"):
            with self.subTest(raw=raw):
                status, body, _ = self.call("POST", "/menu", raw=raw)
                self.assertEqual(status, 400)

    def test_body_too_large_is_413(self):
        status, body, _ = self.call("POST", "/menu", raw=b" " * (MAX_BODY_BYTES + 1))
        self.assertEqual((status, body["error"]["code"]), (413, "payload_too_large"))

    def test_unknown_path_is_404_and_wrong_method_is_405(self):
        status, _, _ = self.call("GET", "/nope")
        self.assertEqual(status, 404)
        status, _, headers = self.call("DELETE", "/menu")
        self.assertEqual(status, 405)
        self.assertEqual(headers["Allow"], "GET, POST")

    def test_non_numeric_id_is_404(self):
        status, _, _ = self.call("GET", "/orders/abc")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
