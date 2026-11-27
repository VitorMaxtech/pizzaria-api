"""A tiny HTTP + JSON layer on top of the standard library.

DEVNOTE 05: this is what frameworks like Flask or FastAPI do for you:
routing, reading the body, turning errors into responses.
"""

import json
import logging
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import services
from .errors import AppError, BadRequest, PayloadTooLarge, Unauthorized

log = logging.getLogger("pizzaria")

MAX_BODY_BYTES = 64 * 1024  # DEVNOTE 05: never read an unbounded body


@dataclass
class Request:
    conn: sqlite3.Connection
    pizzeria_id: int | None
    params: dict[str, int]                       # from the path: /orders/{order_id}
    query: dict[str, str] = field(default_factory=dict)  # from ?status=received
    body: dict[str, Any] = field(default_factory=dict)


Handler = Callable[[Request], tuple[int, Any]]


@dataclass
class Route:
    method: str
    pattern: re.Pattern[str]
    handler: Handler
    public: bool


class Router:
    def __init__(self) -> None:
        self.routes: list[Route] = []

    def add(self, method: str, path: str, handler: Handler, public: bool = False) -> None:
        # "/orders/{order_id}" -> r"^/orders/(?P<order_id>\d+)$"
        # Only digits match, so "/orders/abc" is a 404 and handlers get real ints.
        regex = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>\\d+)", path) + "$"
        self.routes.append(Route(method, re.compile(regex), handler, public))

    def match(self, method: str, path: str) -> tuple[Route | None, dict[str, int], set[str]]:
        """Returns (route, path params, methods allowed for this path)."""
        allowed: set[str] = set()
        for route in self.routes:
            m = route.pattern.match(path)
            if not m:
                continue
            if route.method == method:
                return route, {k: int(v) for k, v in m.groupdict().items()}, allowed
            allowed.add(route.method)
        return None, {}, allowed


def _error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def make_handler(conn: sqlite3.Connection, router: Router) -> type[BaseHTTPRequestHandler]:
    """Build a request handler class bound to this connection and router."""

    class JSONHandler(BaseHTTPRequestHandler):
        server_version = "PizzariaAPI/1.0"

        def do_GET(self) -> None:
            self._dispatch()

        def do_POST(self) -> None:
            self._dispatch()

        def do_PATCH(self) -> None:
            self._dispatch()

        def do_DELETE(self) -> None:
            self._dispatch()

        def _dispatch(self) -> None:
            url = urlsplit(self.path)
            route, params, allowed = router.match(self.command, url.path)

            if route is None:
                if allowed:  # DEVNOTE 05: path exists, wrong method -> 405, not 404
                    self._send(405, _error_body("method_not_allowed", "method not allowed"),
                               {"Allow": ", ".join(sorted(allowed))})
                else:
                    self._send(404, _error_body("not_found", "no such endpoint"))
                return

            try:
                pizzeria_id = None if route.public else self._authenticate()
                body = self._read_json() if self.command in ("POST", "PATCH") else {}
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                status, payload = route.handler(
                    Request(conn, pizzeria_id, params, query, body)
                )
            except AppError as e:
                self._send(e.status, _error_body(e.code, e.message))
            except Exception:
                # DEVNOTE 06: log the details for us, show nothing internal to the client.
                log.exception("unexpected error on %s %s", self.command, url.path)
                self._send(500, _error_body("internal_error", "something went wrong"))
            else:
                self._send(status, payload)

        def _authenticate(self) -> int:
            key = self.headers.get("X-Api-Key", "")
            pizzeria_id = services.pizzeria_id_for_key(conn, key) if key else None
            if pizzeria_id is None:
                raise Unauthorized("missing or invalid X-Api-Key header")
            return pizzeria_id

        def _read_json(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise BadRequest("invalid Content-Length") from None
            if length < 0:
                raise BadRequest("invalid Content-Length")
            if length > MAX_BODY_BYTES:
                # We answer without reading the body, so the connection can't be reused.
                self.close_connection = True
                raise PayloadTooLarge(f"body must be at most {MAX_BODY_BYTES} bytes")
            raw = self.rfile.read(length) if length else b""
            try:
                data = json.loads(raw or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                raise BadRequest("body must be valid JSON") from None
            if not isinstance(data, dict):
                raise BadRequest("body must be a JSON object")
            return data

        def _send(self, status: int, payload: Any, headers: dict | None = None) -> None:
            body = b"" if status == 204 else json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            if body:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args: Any) -> None:
            log.info("%s - %s", self.address_string(), fmt % args)

    return JSONHandler


def make_server(conn: sqlite3.Connection, router: Router, host: str, port: int) -> HTTPServer:
    # DEVNOTE 05: HTTPServer (not ThreadingHTTPServer) handles one request at
    # a time, which keeps the single SQLite connection safe.
    return HTTPServer((host, port), make_handler(conn, router))
