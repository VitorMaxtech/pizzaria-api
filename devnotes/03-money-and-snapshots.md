# 03 · Money in cents, and price snapshots

## What

Three rules for money:

1. **Prices are integers in cents.** R$ 45,00 is stored as `4500`.
2. **The server computes the total.** The client sends only item ids and quantities, never prices.
3. **Each order item stores a snapshot** of the name and unit price at the moment of the sale (`order_items.name`, `order_items.unit_price_cents`).

The order and its items are written in **one transaction** (`with conn:`).

## Why

1. **Floats can't represent most decimals exactly:**
   ```python
   >>> 0.1 + 0.2
   0.30000000000000004
   ```
   Add thousands of prices and the cents drift. Integers are exact. (Python's `Decimal` also works; integers are simpler and map to any database.)
2. **Never trust the client with prices.** Anyone can edit a request and send `"price": 1`. The client says *what* it wants; the server decides *how much* it costs.
3. **History must not change.** If the Margherita goes from R$ 45 to R$ 49 tomorrow, yesterday's order must still say R$ 45. Without a snapshot, the report would recompute old orders with new prices. The test `test_order_keeps_the_price_it_was_sold_for` proves this.
4. **Transaction:** if saving the third item fails, we don't want an order with two items and a wrong total. `with conn:` commits only if everything succeeds; otherwise it rolls back.

## Trade-offs

- Snapshots duplicate data (the name is in two tables). That's intended: it's a historical record, not a copy to keep in sync.
- No currency field: we assume BRL. Supporting several currencies would need a `currency` column, and never adding amounts in different currencies.

## Study

1. Why doesn't the order store only `menu_item_id` and look up the price when needed?
2. What would happen to the total if a client sent the same item twice? Find where `create_order` handles it.
3. **Exercise:** add a delivery fee per pizzeria (`delivery_fee_cents`), included in the total and saved on the order. Write the test first.
4. **Exercise:** add a 10% discount coupon. Where does rounding happen, and in whose favor? (Hint: `total * 90 // 100` rounds down.)
