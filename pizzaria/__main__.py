"""Run the API:  python3 -m pizzaria  [--db FILE] [--port N] [--seed]"""

import argparse
import logging

from . import services
from .app import build_router
from .db import connect
from .web import make_server

DEMO_MENU = [
    ("Margherita", 4500),
    ("Calabresa", 4800),
    ("Quatro Queijos", 5200),
    ("Frango com Catupiry", 5400),
    ("Guaraná 2L", 1200),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-tenant pizzeria orders API")
    parser.add_argument("--db", default="pizzaria.db", help="SQLite file (default: pizzaria.db)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--seed", action="store_true",
                        help="create a demo pizzeria with a menu and print its API key")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    conn = connect(args.db)

    if args.seed:
        pizzeria_id, key = services.create_pizzeria(conn, "Pizzaria Demo")
        for name, price in DEMO_MENU:
            services.add_menu_item(conn, pizzeria_id, {"name": name, "price_cents": price})
        print(f"Demo pizzeria created. API key (shown only once): {key}", flush=True)

    server = make_server(conn, build_router(), args.host, args.port)
    print(f"Listening on http://{args.host}:{args.port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        conn.close()


if __name__ == "__main__":
    main()
