# 06 · Errors and validation

## What

- `errors.py` defines exceptions that **carry their own HTTP status**: `ValidationError` → 422, `NotFound` → 404, `Conflict` → 409, and so on.
- Services raise them; `web.py` catches `AppError` in one place and answers with one JSON shape:
  ```json
  { "error": { "code": "validation_error", "message": "'price_cents' must be an integer" } }
  ```
- Any **other** exception becomes a generic 500. The details go to the server log, never to the client.
- Validation uses three small helpers: `_text`, `_int`, `_bool`.

## Why

- **One error format** means the frontend can handle every error the same way. `code` is for programs (stable, never translated); `message` is for people.
- **Status codes mean different things:**
  | Code | When | Example |
  | --- | --- | --- |
  | 400 | the request itself is broken | invalid JSON |
  | 401 | we don't know who you are | missing API key |
  | 404 | not found (or not yours, note 02) | another pizzeria's order |
  | 409 | valid, but conflicts with current state | delivering a cancelled order |
  | 413 | too big | 1 MB body |
  | 422 | well-formed, but the values are wrong | price = -10 |
- **Hide internals on 500.** A stack trace in the response can reveal file paths, SQL and library versions, which are useful to an attacker.
- **The `bool` trap:** in Python, `isinstance(True, int)` is `True`. Without the extra check in `_int`, `"price_cents": true` would be accepted as 1 cent. The test `test_price_must_be_a_positive_integer` covers it.
- **Uniqueness via the database:** `add_menu_item` doesn't check "does this name exist?" before inserting; it inserts and catches `IntegrityError`. Checking first creates a race: two requests can both check, both see "free", and both insert.

## Trade-offs

- Validation stops at the first error. A form would prefer *all* errors at once.
- Hand-written validators don't scale well to big payloads. Pydantic or a JSON Schema would.

## Study

1. Why is `code` separate from `message`? What breaks if the frontend checks `message == "..."`?
2. In `update_menu_item`, an f-string builds the SQL. Why is it still safe from SQL injection? (Hint: where do the column names come from?)
3. **Exercise:** return *all* validation errors of an order at once, as a list.
4. **Exercise:** send `{"price_cents": 1e3}` to `POST /menu`. What happens, and why? (Hint: what type does `json.loads` give `1e3`?)
