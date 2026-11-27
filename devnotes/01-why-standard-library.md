# 01 · Why only the standard library

## What

The API uses only what ships with Python: `http.server` for HTTP, `sqlite3` for the database, `json`, `unittest` for tests. There is no `requirements.txt`, so `python3 -m pizzaria` just works.

## Why

- **To show I understand what frameworks do.** Flask and FastAPI hide routing, body parsing and error handling. Here each of those is about 20 lines you can read (see note 05). If you can build it, you can review it, which is the core skill in AI code evaluation.
- **Zero setup.** Anyone can clone and run it in seconds. No virtualenv, no version conflicts.
- **Small surface.** No third-party packages means no dependency vulnerabilities to track.

## Trade-offs

- `http.server` is **not meant for production**: no HTTPS, no thread pool, no protection against slow clients. A real deploy would use FastAPI behind Uvicorn, or put this behind a reverse proxy such as Caddy or Nginx.
- We hand-wrote validation (note 06). A library like Pydantic would do it with less code and better error messages.
- SQLite is perfect for one machine. With many servers, you'd move to PostgreSQL; the SQL here is almost all portable.

## Study

1. List three things FastAPI would give you for free that this project had to write by hand.
2. Open `web.py`. Where exactly would you add request timing (how many ms each request took)?
3. **Exercise:** port one endpoint (`GET /menu`) to FastAPI in a separate file. Compare line counts and what you no longer have to think about.
