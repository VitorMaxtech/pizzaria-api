# 🍕 pizzaria-api

A **multi-tenant orders API for pizzerias**, written in Python using **only the standard library** (`http.server`, `sqlite3`, `unittest`). Many pizzerias share one database, and none of them can ever see another's data.

It's small on purpose: about 600 lines of code, 29 tests, and a [devnotes](devnotes/) folder explaining every decision.

## Highlights

- **Tenant isolation:** every query is scoped to the pizzeria that owns the API key; another tenant's order is a 404, never a 403 ([note 02](devnotes/02-multi-tenancy.md)).
- **Money done right:** integer cents, totals computed by the server, and price snapshots so old orders never change ([note 03](devnotes/03-money-and-snapshots.md)).
- **Order status as a state machine:** `received → preparing → out_for_delivery → delivered`, with cancellation only before the order leaves the kitchen ([note 04](devnotes/04-order-state-machine.md)).
- **A tiny HTTP layer from scratch:** routing with typed path params, a JSON body size limit, correct 404/405/409/413/422 responses ([note 05](devnotes/05-http-from-scratch.md), [note 06](devnotes/06-errors-and-validation.md)).
- **Tests at two levels:** business rules, plus the HTTP contract against a real server ([note 07](devnotes/07-testing-strategy.md)).

## Run it

Python 3.10 or newer, nothing to install.

```bash
python3 -m pizzaria --seed        # creates a demo pizzeria and prints its API key
python3 -m unittest -v            # runs the 29 tests
```

## Try it

```bash
KEY=pz_...   # the key printed by --seed

curl -s localhost:8000/menu -H "X-Api-Key: $KEY"

curl -s localhost:8000/orders -H "X-Api-Key: $KEY" \
  -d '{"customer_name": "Ana", "items": [{"menu_item_id": 1, "quantity": 2}]}'

curl -s localhost:8000/orders/1/status -H "X-Api-Key: $KEY" -d '{"status": "preparing"}'
```

## Endpoints

All endpoints except `/health` require the `X-Api-Key` header.

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | Health check (public) |
| GET | `/menu` | List the menu |
| POST | `/menu` | Add an item: `{"name", "price_cents"}` |
| PATCH | `/menu/{id}` | Change `price_cents` and/or `available` |
| GET | `/orders?status=` | List orders, optionally by status |
| POST | `/orders` | Create an order: `{"customer_name", "items": [{"menu_item_id", "quantity"}]}` |
| GET | `/orders/{id}` | Get one order with its items |
| POST | `/orders/{id}/status` | Move the order: `{"status": "preparing"}` |

Errors always look like `{"error": {"code": "...", "message": "..."}}`.

## Structure

```
pizzaria/
  db.py         schema and connection (SQLite)
  services.py   business rules: menu, orders, status, tenants
  errors.py     exceptions that carry their HTTP status
  web.py        mini HTTP framework: router, JSON, errors
  app.py        the endpoints (1–3 lines each)
  __main__.py   command line: python3 -m pizzaria
tests/
  test_services.py   business rules (fast, in-memory DB)
  test_api.py        HTTP contract (real server, real requests)
devnotes/            what was done and why, with study exercises
```

## Not production-ready, on purpose

`http.server` has no HTTPS and handles one request at a time. For real traffic, this would move to FastAPI + PostgreSQL behind a reverse proxy. [Note 01](devnotes/01-why-standard-library.md) explains the trade-off.
