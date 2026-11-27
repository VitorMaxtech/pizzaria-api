# 07 · Testing strategy

## What

29 tests with `unittest`, in two files:

- **`test_services.py`** (most tests): business rules called directly, each test with a fresh in-memory database (`connect(":memory:")`). Runs in milliseconds.
- **`test_api.py`** (fewer): a real server on a free port (`port 0`) in a background thread, real HTTP requests with `urllib`. Checks the **HTTP contract**: status codes, error format, auth, 404 vs 405, body limit.

Run everything:

```bash
python3 -m unittest -v
```

## Why

- **Test where the logic is.** The rules are in `services.py`, so that's where most tests go. Testing totals through HTTP would be slower and the failures harder to read.
- **But test the HTTP layer too**, once per behavior. Bugs also hide in glue code: a wrong status code, a missing header.
- **Tests named as sentences:** `test_cannot_cancel_after_it_left_the_kitchen`. When one fails, the name already explains which rule broke.
- **`subTest`** runs one test over many inputs (`0, -100, 45.5, "4500", True, None`) and reports each failing input separately.
- **The isolation tests are the most important** (note 02): a tenant data leak is the worst bug a SaaS can have.

## Trade-offs

- `list_orders` makes one query per order (the "N+1" problem). Fine for one pizzeria's orders of the day; slow for thousands. There's no performance test that would catch it.
- No coverage report (that would need the `coverage` package).
- No test runs two requests at the same time, so the conditional `UPDATE` in note 04 is only reasoned about, not tested.

## Study

1. Pick any rule in `services.py` and find the test that protects it. Is there a rule with no test?
2. Why does `test_api.py` use `setUpClass` (one server for all tests) while `test_services.py` uses `setUp` (fresh database per test)?
3. **Exercise:** rewrite `list_orders` to use two queries in total (orders, then all their items with `IN (...)`). The existing tests must still pass, which is exactly what tests are for.
4. **Exercise:** write a test for an order with 31 lines (`MAX_ITEMS_PER_ORDER` is 30).
