# 02 · Multi-tenancy: many pizzerias, one database

## What

A **tenant** is a customer of the SaaS, here a pizzeria. All pizzerias share the same tables, and every business row carries a `pizzeria_id`:

```
pizzerias ──< menu_items
          └─< orders ──< order_items
```

Each request sends an `X-Api-Key` header. The server finds which pizzeria owns that key, and **every query filters by that `pizzeria_id`**:

```sql
SELECT * FROM orders WHERE id = ? AND pizzeria_id = ?
```

## Why

- **Shared tables** (instead of one database per pizzeria) is the simplest model and the most common in small SaaS: one schema to migrate, one backup, cheap to add customers.
- **The biggest risk of this model is a data leak between tenants.** Forget `AND pizzeria_id = ?` in one query and pizzeria A sees pizzeria B's orders. That's why:
  - the services layer receives `pizzeria_id` as an explicit argument in every function;
  - there is a whole test class just for isolation (`TenantIsolationTests`).
- **404, not 403**, for another tenant's order. A 403 says "this exists, but it's not yours", which lets an attacker discover which ids exist. A 404 reveals nothing. For the same reason, ordering an item from another pizzeria's menu says "does not exist".
- **API keys are stored hashed** (SHA-256), like passwords. If the database leaks, the keys in it don't work. The key is shown only once, at creation.

## Trade-offs

- Every query depends on the developer remembering the filter. PostgreSQL offers **Row-Level Security**, where the database itself enforces the filter, which is safer.
- A fast hash (SHA-256) is fine for long random keys like ours. It would **not** be fine for human passwords, which need slow hashes (bcrypt, argon2).
- No key rotation or revocation yet.

## Study

1. Find every SQL query in `services.py`. Does each one that touches tenant data filter by `pizzeria_id`? (This is exactly how you'd review AI-generated code.)
2. Why is `UNIQUE (pizzeria_id, name)` better than `UNIQUE (name)` on `menu_items`?
3. **Exercise:** delete `AND pizzeria_id = ?` from `get_order` and run the tests. Which ones fail? Put it back.
4. **Exercise:** add `POST /keys/rotate`, which creates a new key for the current pizzeria and invalidates the old one.
