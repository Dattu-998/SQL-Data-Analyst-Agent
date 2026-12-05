# Gold answer review

Check each result by hand against docs/glossary.md, then set `reviewed: true` for that question in the YAML file.

## C01 · easy · not reviewed

**How many customers signed up in 2025?**

Traps: test_accounts

```sql
SELECT count(*) AS customers
FROM shop.customers
WHERE NOT is_test_account
  AND signup_date >= DATE '2025-01-01' AND signup_date < DATE '2026-01-01';
```

| customers |
|---|
| 810 |

## C02 · easy · not reviewed

**How many orders were placed in the last 30 days?**

Traps: as_of_date, cancelled_orders, test_accounts

```sql
SELECT count(*) AS orders
FROM shop.orders o
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-12-02' AND o.ordered_at < DATE '2026-01-01';
```

| orders |
|---|
| 1069 |

## C03 · easy · not reviewed

**What was total revenue in 2025?**

Traps: cancelled_orders, test_accounts, list_price_vs_paid, discounts, shipping_in_revenue

```sql
SELECT round(sum(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01';
```

| revenue |
|---|
| 1,468,830.86 |

## C04 · easy · not reviewed

**Show revenue for each month of 2025.**

Traps: cancelled_orders, test_accounts, discounts

```sql
SELECT date_trunc('month', o.ordered_at)::date AS month,
       round(sum(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01'
GROUP BY 1
ORDER BY 1;
```

| month | revenue |
|---|---|
| 2025-01-01 | 87,285.19 |
| 2025-02-01 | 88,212.68 |
| 2025-03-01 | 95,127.51 |
| 2025-04-01 | 92,501.35 |
| 2025-05-01 | 109,583.07 |
| 2025-06-01 | 111,192.97 |
| 2025-07-01 | 123,273.92 |
| 2025-08-01 | 128,516.03 |
| 2025-09-01 | 95,434.24 |
| 2025-10-01 | 125,656.19 |
| 2025-11-01 | 191,548.85 |
| 2025-12-01 | 220,498.86 |

## C05 · medium · not reviewed

**Which 5 products generated the most revenue in 2025?**

Traps: list_price_vs_paid, cancelled_orders, test_accounts

```sql
SELECT p.product_id, p.product_name,
       round(sum(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
JOIN shop.products p USING (product_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01'
GROUP BY p.product_id, p.product_name
ORDER BY revenue DESC
LIMIT 5;
```

| product_id | product_name | revenue |
|---|---|---|
| 35 | Hearthly Lite Cutting Board | 310,809.01 |
| 12 | Aurion Compact Speaker | 85,554.57 |
| 32 | Hearthly Air Lamp | 83,171.68 |
| 10 | Aurion Lite Smartwatch | 82,499.05 |
| 43 | Oakline Lite Cookware Set | 61,705.42 |

## C06 · medium · not reviewed

**What was the average order value in Q4 2025?**

Traps: join_fanout_count, cancelled_orders, test_accounts

```sql
SELECT round(sum(oi.quantity * oi.unit_price - oi.discount_amount)
             / count(DISTINCT o.order_id), 2) AS average_order_value
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-10-01' AND o.ordered_at < DATE '2026-01-01';
```

| average_order_value |
|---|
| 188.07 |

## C07 · easy · not reviewed

**How many orders were cancelled in 2025?**

Traps: test_accounts

```sql
SELECT count(*) AS cancelled_orders
FROM shop.orders o
JOIN shop.customers c USING (customer_id)
WHERE o.status = 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01';
```

| cancelled_orders |
|---|
| 408 |

## C08 · easy · not reviewed

**What percentage of 2025 orders were placed through the mobile channel?**

Traps: cancelled_orders, test_accounts, integer_division

```sql
SELECT round(100.0 * count(*) FILTER (WHERE o.channel = 'mobile') / count(*), 2) AS mobile_pct
FROM shop.orders o
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01';
```

| mobile_pct |
|---|
| 41.03 |

## C09 · medium · not reviewed

**How many active customers do we have?**

Traps: as_of_date, active_definition, cancelled_orders, test_accounts

```sql
SELECT count(DISTINCT o.customer_id) AS active_customers
FROM shop.orders o
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-10-03' AND o.ordered_at < DATE '2026-01-01';
```

| active_customers |
|---|
| 1248 |

## C10 · hard · not reviewed

**What is the return rate for each product category, for orders placed in 2025?**

Traps: join_fanout_returns, return_rate_definition, undelivered_in_denominator, test_accounts

```sql
WITH returned AS (
    SELECT order_item_id, sum(quantity_returned) AS units_returned
    FROM shop.returns
    GROUP BY order_item_id
)
SELECT p.category,
       round(100.0 * coalesce(sum(r.units_returned), 0) / sum(oi.quantity), 2) AS return_rate_pct
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
JOIN shop.products p USING (product_id)
LEFT JOIN returned r USING (order_item_id)
WHERE o.status = 'delivered' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01'
GROUP BY p.category
ORDER BY p.category;
```

| category | return_rate_pct |
|---|---|
| Apparel | 10.66 |
| Beauty | 3.28 |
| Books | 1.43 |
| Electronics | 6.68 |
| Home & Kitchen | 4.20 |
| Sports & Outdoors | 5.48 |

## C11 · medium · not reviewed

**How much was refunded for each return reason, for returns made in 2025?**

Traps: returned_at_vs_ordered_at, test_accounts

```sql
SELECT r.reason, round(sum(r.refund_amount), 2) AS refunded
FROM shop.returns r
JOIN shop.order_items oi USING (order_item_id)
JOIN shop.orders o USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE NOT c.is_test_account
  AND r.returned_at >= DATE '2025-01-01' AND r.returned_at < DATE '2026-01-01'
GROUP BY r.reason
ORDER BY r.reason;
```

| reason | refunded |
|---|---|
| changed_mind | 25,066.15 |
| damaged | 17,011.92 |
| late_delivery | 8,028.15 |
| not_as_described | 24,487.68 |
| wrong_item | 10,998.29 |

## C12 · medium · not reviewed

**Which country had the highest revenue in 2025, and how much?**

Traps: cancelled_orders, test_accounts

```sql
SELECT c.country,
       round(sum(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01'
GROUP BY c.country
ORDER BY revenue DESC
LIMIT 1;
```

| country | revenue |
|---|---|
| US | 1,024,098.82 |

## C13 · hard · not reviewed

**What was net revenue in 2025?**

Traps: join_fanout_returns, refund_attribution, cancelled_orders, test_accounts

```sql
WITH refunded AS (
    SELECT order_item_id, sum(refund_amount) AS refund
    FROM shop.returns
    GROUP BY order_item_id
)
SELECT round(sum(oi.quantity * oi.unit_price - oi.discount_amount)
             - coalesce(sum(r.refund), 0), 2) AS net_revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
LEFT JOIN refunded r USING (order_item_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01';
```

| net_revenue |
|---|
| 1,390,284.37 |

## C14 · hard · not reviewed

**How many new customers did we gain in 2025?**

Traps: new_vs_signup, cancelled_orders, test_accounts

```sql
WITH first_order AS (
    SELECT o.customer_id, min(o.ordered_at) AS first_ordered_at
    FROM shop.orders o
    JOIN shop.customers c USING (customer_id)
    WHERE o.status <> 'cancelled' AND NOT c.is_test_account
    GROUP BY o.customer_id
)
SELECT count(*) AS new_customers
FROM first_order
WHERE first_ordered_at >= DATE '2025-01-01' AND first_ordered_at < DATE '2026-01-01';
```

| new_customers |
|---|
| 772 |

## C15 · medium · not reviewed

**What was the gross margin percentage for each product category in 2025?**

Traps: list_price_vs_paid, cancelled_orders, test_accounts

```sql
SELECT p.category,
       round(100.0 * sum(oi.quantity * oi.unit_price - oi.discount_amount - oi.quantity * p.unit_cost)
             / sum(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS gross_margin_pct
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
JOIN shop.products p USING (product_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01'
GROUP BY p.category
ORDER BY p.category;
```

| category | gross_margin_pct |
|---|---|
| Apparel | 59.62 |
| Beauty | 65.37 |
| Books | 47.31 |
| Electronics | 29.59 |
| Home & Kitchen | 44.71 |
| Sports & Outdoors | 49.73 |

## C16 · medium · not reviewed

**By what percentage did revenue grow in 2025 compared with 2024?**

Traps: cancelled_orders, test_accounts, integer_division

```sql
WITH yearly AS (
    SELECT extract(year FROM o.ordered_at) AS yr,
           sum(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue
    FROM shop.orders o
    JOIN shop.order_items oi USING (order_id)
    JOIN shop.customers c USING (customer_id)
    WHERE o.status <> 'cancelled' AND NOT c.is_test_account
    GROUP BY 1
)
SELECT round(100.0 * (cur.revenue - prev.revenue) / prev.revenue, 2) AS yoy_growth_pct
FROM yearly cur
JOIN yearly prev ON prev.yr = 2024
WHERE cur.yr = 2025;
```

| yoy_growth_pct |
|---|
| 36.10 |

## C17 · medium · not reviewed

**Who were the top 10 customers by revenue in 2025?**

Traps: test_accounts, cancelled_orders

```sql
SELECT c.customer_id, c.first_name, c.last_name,
       round(sum(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01'
GROUP BY c.customer_id, c.first_name, c.last_name
ORDER BY revenue DESC
LIMIT 10;
```

| customer_id | first_name | last_name | revenue |
|---|---|---|---|
| 388 | Andrea | Davis | 27,015.88 |
| 1327 | Kyle | Dixon | 26,002.51 |
| 678 | Laurie | Taylor | 18,432.51 |
| 927 | Jacob | Doyle | 16,630.25 |
| 964 | Lindsay | Cummings | 11,087.61 |
| 1286 | Lisa | Mcneil | 10,929.71 |
| 422 | Debra | Christian | 10,396.33 |
| 814 | Scott | Washington | 9,660.96 |
| 698 | Mary | Dunn | 8,166.58 |
| 662 | Benjamin | Rogers | 8,138.85 |

## C18 · easy · not reviewed

**On average, how many units were in each order in 2025?**

Traps: lines_vs_units, join_fanout_count, cancelled_orders, test_accounts

```sql
SELECT round(sum(oi.quantity)::numeric / count(DISTINCT o.order_id), 2) AS avg_units_per_order
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled' AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01';
```

| avg_units_per_order |
|---|
| 2.30 |
