# 04 · The order status as a state machine

## What

An order moves through fixed steps. The allowed moves are a plain dictionary:

```
received ──> preparing ──> out_for_delivery ──> delivered
   │             │
   └──> cancelled <┘
```

```python
TRANSITIONS = {
    "received": {"preparing", "cancelled"},
    "preparing": {"out_for_delivery", "cancelled"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}
```

`change_status` checks the move against this table and answers **409 Conflict** with the allowed options when the move is invalid.

The update itself is conditional:

```sql
UPDATE orders SET status = ? WHERE id = ? AND pizzeria_id = ? AND status = ?  -- the status we just read
```

## Why

- **The rules live in one place you can read.** Compare with a chain of `if status == ... and new == ...` scattered around the code. A business person can read the table and confirm it.
- **Invalid states become impossible.** A pizza can't be "delivered" before being "prepared", and can't be cancelled once the driver left.
- **409, not 422.** The request is well-formed (422 is for bad input); it just conflicts with the *current state* of the resource.
- **The conditional `UPDATE`** is a light form of *optimistic locking*. If two people change the same order at the same time, only the first wins; the second updates 0 rows and gets a clear error instead of silently overwriting.

## Trade-offs

- We don't record *when* each change happened. A real system would keep an `order_events` table (who, when, from, to), which is great for metrics like "average preparation time".
- Cancelling has no reason field or refund logic.

## Study

1. Why is `"delivered": set()` in the table at all? What would `change_status` do on a delivered order if that line were missing? (Hint: `TRANSITIONS[current]`, and which status code would the client get?)
2. Draw the diagram above from memory, then compare it with the table.
3. **Exercise:** add an `order_events` table and save every transition. Then add `GET /orders/{id}/events`.
4. **Exercise:** add a new status `ready_for_pickup` (for customers who pick up at the counter). Which lines change? Which tests do you add?
