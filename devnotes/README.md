# Devnotes: pizzaria-api

Short notes on **what** was done and **why**. Read them in order the first time; later, jump from a `# DEVNOTE NN` comment in the code straight to the note.

| # | Note | Where in the code |
| --- | --- | --- |
| 01 | [Why only the standard library](01-why-standard-library.md) | the whole project |
| 02 | [Multi-tenancy: many pizzerias, one database](02-multi-tenancy.md) | `db.py`, `services.py` |
| 03 | [Money in cents, and price snapshots](03-money-and-snapshots.md) | `db.py`, `create_order` |
| 04 | [The order status as a state machine](04-order-state-machine.md) | `TRANSITIONS`, `change_status` |
| 05 | [HTTP from scratch: routing, bodies, 404 vs 405](05-http-from-scratch.md) | `web.py` |
| 06 | [Errors and validation](06-errors-and-validation.md) | `errors.py`, `_text`, `_int` |
| 07 | [Testing strategy](07-testing-strategy.md) | `tests/` |

Each note ends with a **Study** section: questions to answer out loud and small changes to try. Doing those exercises is the best preparation for code-evaluation tests on AI training platforms, because they ask exactly this: *is this code right, and why?*
