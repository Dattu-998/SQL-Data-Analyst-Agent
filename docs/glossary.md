# Business glossary

One definition per term. Gold answers to the test questions follow these definitions exactly,
and the "glossary" version of the agent receives this file. All tables are in schema `shop`.

## Ground rules (apply to every metric)

| Term | Definition |
|---|---|
| **As-of date** | The dataset's "today" is **2025-12-31**. Relative periods ("last 30 days", "this year", "currently") are measured from it, never from `CURRENT_DATE`. |
| **Data range** | Orders run from 2024-01-01 to 2025-12-31. Questions about other periods (before 2024, after the as-of date, forecasts) cannot be answered from this data. |
| **Customer** | A row in `customers` with `is_test_account = false`. Test accounts, and everything they ordered or returned, are excluded from every metric. |
| **Order** | A row in `orders` that is **not cancelled** and belongs to a customer (as defined above). Status `placed`, `shipped` and `delivered` all count. Cancelled orders are counted only when a question asks for cancelled orders, and test accounts are still excluded then. |
| **Order date** | `orders.ordered_at`. Every order-based metric is assigned to a period by its order date. |
| **Periods** | Calendar periods by order date. Year 2025 = `ordered_at >= '2025-01-01' AND ordered_at < '2026-01-01'`. Q4 = October to December. |
| **Last N days** | The N days ending on and including the as-of date. Last 30 days = 2025-12-02 to 2025-12-31; last 90 days = 2025-10-03 to 2025-12-31. |
| **Days between dates** | Whole calendar days: the later date minus the earlier date, with timestamps cast to dates first (`r.returned_at - o.ordered_at::date`). |
| **Country** | `customers.country`, the customer's country (codes `US`, `CA`, `GB`). |

## Metrics

### Revenue
Sum of `quantity * unit_price - discount_amount` over the order lines of orders, assigned by order date.
- Uses `order_items.unit_price` (price paid), **never** `products.list_price` (today's price).
- `discount_amount` is the discount for the whole line, not per unit.
- Excludes shipping fees. Does not subtract refunds (see *net revenue*).

```sql
SUM(oi.quantity * oi.unit_price - oi.discount_amount)
-- FROM shop.orders o JOIN shop.order_items oi USING (order_id) JOIN shop.customers c USING (customer_id)
-- WHERE o.status <> 'cancelled' AND NOT c.is_test_account
```

### Refunds
Sum of `returns.refund_amount`. "Refunds in a period" or "returns in a period" are assigned by `returns.returned_at`.

### Net revenue
Revenue minus the refunds on those same order lines, assigned by the **original order date** (a December
order returned in January reduces December's net revenue).
Aggregate returns per order line before joining, because one line can have more than one return.

### Units sold
Sum of `order_items.quantity` over orders.

### Average order value (AOV)
Revenue divided by the number of orders in the same period.

### Gross profit and gross margin
Gross profit = revenue − Σ(`order_items.quantity * products.unit_cost`).
Gross margin % = gross profit ÷ revenue × 100.
(`unit_cost` is the current cost; the data has no cost history.)

### Active customer
A customer with at least one order in the **last 90 days** (2025-10-03 to 2025-12-31 inclusive).

### New customer
A customer whose **first order** falls in the period. Not the same as signing up: use `signup_date`
only when a question says "signed up".

### Return rate
Units returned ÷ units sold × 100, over order lines of **delivered** orders, assigned by the original
order date.
- Units returned = Σ `returns.quantity_returned`; aggregate per order line first (lines can have two returns).
- Only delivered orders can be returned, so placed and shipped orders are left out of the denominator.

### Year-over-year (YoY) growth
(This period − same period a year earlier) ÷ same period a year earlier × 100.

## Not in the data
These cannot be answered from this database, so the agent should say so rather than guess:
marketing spend or campaigns, website traffic or sessions, inventory or stock levels, tax,
shipping carriers or delivery dates, customer age or gender, product ratings or reviews,
cost history, employee or supplier data.
