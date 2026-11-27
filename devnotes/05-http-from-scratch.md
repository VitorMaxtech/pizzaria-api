# 05 · HTTP from scratch: routing, bodies, 404 vs 405

## What

`web.py` is a mini framework in about 150 lines:

- **Router:** turns `"/orders/{order_id}"` into the regex `^/orders/(?P<order_id>\d+)$`. Only digits match, so handlers always get a real `int`, and `/orders/abc` is a 404.
- **Dispatch:** find the route → authenticate (unless public) → read the JSON body → call the handler → send JSON.
- **Body limit:** at most 64 KB, checked with `Content-Length` *before* reading.
- **404 vs 405:** an unknown path is 404; a known path with the wrong method (`DELETE /menu`) is **405** with an `Allow: GET, POST` header.
- **One request at a time:** `HTTPServer`, not `ThreadingHTTPServer`.

## Why

- **Handlers stay tiny.** Every endpoint in `app.py` is 1–3 lines, because the HTTP details are solved once in `web.py`, and the business rules live in `services.py`. Three layers, each with one job:
  ```
  web.py (HTTP)  →  app.py (endpoints)  →  services.py (rules)  →  SQLite
  ```
- **Why limit the body?** Without a limit, one request with a 2 GB body would fill the server's memory. Rejecting early is a basic defense.
- **Why 405 and `Allow`?** It's what the HTTP spec says, and it tells the client what *would* work, which helps whoever is integrating.
- **Why single-threaded?** A single `sqlite3` connection is not safe to share between threads that write at the same time. One request at a time is simple and correct. A pizzeria's order rate is tiny compared with what this handles.

## Trade-offs

- One slow client blocks everyone else. Fine for a demo, not for production (note 01).
- No CORS headers, so a browser app on another domain couldn't call it yet.
- Query strings are reduced to their first value (`?status=a&status=b` keeps only `a`).

## Study

1. Trace a `POST /orders` request through `_dispatch` line by line. Where would a missing API key stop it?
2. What happens if a client sends `Content-Length: 10` but only 5 bytes? (Look up "slowloris".)
3. **Exercise:** add CORS: answer `OPTIONS` requests and send `Access-Control-Allow-Origin` for one allowed origin.
4. **Exercise:** switch to `ThreadingHTTPServer` and make it safe: one connection per request, or a `threading.Lock` around database work. Which do you prefer and why?
