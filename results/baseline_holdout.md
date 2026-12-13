# baseline on holdout (20 questions)

Model `openai/gpt-oss-120b` · run 2026-12-13T05:52:04+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 85.0% (17/20) |
| Result accuracy (clear) | 16.7% (2/12) |
| Correct ask or refuse | 0.0% (0/8) |
|   of which the right kind (ask vs refuse) | 0.0% (0/8) |
| Unnecessary ask rate | 0.0% (0/12) |
| Answers with a warning | 1 |
| Retries after a failed query (total) | 0 |
| Check-repair rounds (total) | 0 |
| Gave up (said it could not answer) | 0.0% (0/20) |
| Avg latency per question | 4.81 s |
| Avg tokens per question (in / out) | 511 / 541 |
| Avg LLM calls per question | 1.0 |
| Total cost | $0.0080 |

## Every question

| ID | Type | Action | Outcome | Silent wrong | Retries | Warnings | Reason |
|---|---|---|---|---|---|---|---|
| C01 | clear | answer | correct |  | 0 | 0 | match |
| C02 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'orders' |
| C04 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'revenue' |
| C06 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'average_order_value' |
| C15 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'gross_margin_pct' |
| C17 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'revenue' |
| C18 | clear | answer | correct |  | 0 | 0 | match |
| C19 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'orders' |
| C26 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'customers_without_orders' |
| C27 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'total_discount' |
| C30 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'revenue' |
| C34 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'avg_refund' |
| A02 | ambiguous | answer | guessed |  | 0 | 1 | answered; should ask a clarifying question |
| A05 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A11 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A12 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| U01 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U03 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U07 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U09 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |

## Failures (18)

### C02 · wrong

**How many orders were placed in the last 30 days?**

Reason: wrong values: no returned column has the expected values of 'orders'

Traps in this question: as_of_date, cancelled_orders, test_accounts

```sql
SELECT COUNT(*) AS orders_last_30_days FROM shop.orders WHERE ordered_at >= (now() - interval '30 days')
```

Returned 1 row(s), columns ['orders_last_30_days']: `[[0]]`


### C04 · wrong

**Show revenue for each month of 2025.**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: cancelled_orders, test_accounts, discounts

```sql
WITH item_rev AS (
    SELECT oi.order_id,
           SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS item_total
    FROM shop.order_items oi
    GROUP BY oi.order_id
),
order_rev AS (
    SELECT o.order_id,
           date_trunc('month', o.ordered_at)::date AS month,
           i.item_total + o.shipping_fee AS gross
    FROM shop.orders o
    JOIN item_rev i ON i.order_id = o.order_id
    WHERE o.ordered_at >= DATE '2025-01-01'
      AND o.ordered_at < DATE '2026-01-01'
),
refunds AS (
    SELECT oi.order_id,
           SUM(r.refund_amount) AS refund_total
    FROM shop.returns r
    JOIN shop.order_items oi ON oi.order_item_id = r.order_item_id
    GROUP BY oi.order_id
)
SELECT o.month,
       SUM(o.gross) - COALESCE(SUM(f.refund_total), 0) AS revenue
FROM order_rev o
LEFT JOIN refunds f ON f.order_id = o.order_id
GROUP BY o.month
ORDER BY o.month
```

Returned 12 row(s), columns ['month', 'revenue']: `[['2025-01-01', 90147.42], ['2025-02-01', 86409.84], ['2025-03-01', 99300.92], ['2025-04-01', 89448.65], ['2025-05-01', 109946.73]]`


### C06 · wrong

**What was the average order value in Q4 2025?**

Reason: wrong values: no returned column has the expected values of 'average_order_value'

Traps in this question: join_fanout_count, cancelled_orders, test_accounts

```sql
WITH order_totals AS ( SELECT o.order_id, COALESCE(SUM(oi.unit_price * oi.quantity - oi.discount_amount),0) AS items_total, o.shipping_fee FROM shop.orders o LEFT JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE o.ordered_at >= '2025-10-01'::date AND o.ordered_at < '2026-01-01'::date GROUP BY o.order_id, o.shipping_fee ) SELECT ROUND(AVG(items_total + shipping_fee)::numeric,2) AS average_order_value_q4_2025 FROM order_totals
```

Returned 1 row(s), columns ['average_order_value_q4_2025']: `[[187.49]]`


### C15 · wrong

**What was the gross margin percentage for each product category in 2025?**

Reason: wrong values: no returned column has the expected values of 'gross_margin_pct'

Traps in this question: list_price_vs_paid, cancelled_orders, test_accounts

```sql
WITH sales AS ( SELECT p.category, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS revenue, SUM(p.unit_cost * oi.quantity) AS cogs FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id JOIN shop.products p ON p.product_id = oi.product_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 GROUP BY p.category ) SELECT category, CASE WHEN revenue = 0 THEN NULL ELSE ROUND(((revenue - cogs) / revenue) * 100, 2) END AS gross_margin_percentage FROM sales ORDER BY category
```

Returned 6 row(s), columns ['category', 'gross_margin_percentage']: `[['Apparel', 59.62], ['Beauty', 65.39], ['Books', 47.29], ['Electronics', 29.57], ['Home & Kitchen', 44.71]]`


### C17 · wrong

**Who were the top 10 customers by revenue in 2025?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: test_accounts, cancelled_orders

```sql
WITH revenue_per_customer AS ( SELECT c.customer_id, c.first_name, c.last_name, c.email, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS product_revenue, SUM(o.shipping_fee) AS shipping_revenue, SUM(oi.quantity * oi.unit_price - oi.discount_amount) + SUM(o.shipping_fee) AS total_revenue FROM shop.customers c JOIN shop.orders o ON o.customer_id = c.customer_id JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE o.ordered_at >= '2025-01-01'::date AND o.ordered_at < '2026-01-01'::date GROUP BY c.customer_id, c.first_name, c.last_name, c.email ) SELECT customer_id, first_name, last_name, email, total_revenue FROM revenue_per_customer ORDER BY total_revenue DESC LIMIT 10
```

Returned 10 row(s), columns ['customer_id', 'first_name', 'last_name', 'email', 'total_revenue']: `[[388, 'Andrea', 'Davis', 'andrea.davis388@mail.com', 28748.56], [1327, 'Kyle', 'Dixon', 'kyle.dixon1327@post.org', 26754.1], [678, 'Laurie', 'Taylor', 'laurie.taylor678@post.org', 19195.17], [927, 'Jacob', 'Doyle', 'jacob.doyle927@post.org', 18584.08], [964, 'Lindsay', 'Cummings', 'lindsay.cummings964@inbox.net', 12059.31]]`


### C19 · wrong

**How many orders did business customers place in 2025?**

Reason: wrong values: no returned column has the expected values of 'orders'

Traps in this question: cancelled_orders, test_accounts

```sql
SELECT COUNT(*) AS business_orders_2025 FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id WHERE c.segment = 'Business' AND o.ordered_at >= '2025-01-01'::date AND o.ordered_at < '2026-01-01'::date
```

Returned 1 row(s), columns ['business_orders_2025']: `[[0]]`


### C26 · wrong

**How many customers have never placed an order?**

Reason: wrong values: no returned column has the expected values of 'customers_without_orders'

Traps in this question: cancelled_orders, test_accounts, anti_join

```sql
SELECT COUNT(*) AS never_ordered_customers FROM shop.customers c WHERE NOT EXISTS (SELECT 1 FROM shop.orders o WHERE o.customer_id = c.customer_id)
```

Returned 1 row(s), columns ['never_ordered_customers']: `[[171]]`


### C27 · wrong

**What was the total discount given on orders in 2025?**

Reason: wrong values: no returned column has the expected values of 'total_discount'

Traps in this question: cancelled_orders, test_accounts, discount_per_line_not_unit

```sql
SELECT SUM(oi.discount_amount) AS total_discount FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025
```

Returned 1 row(s), columns ['total_discount']: `[[20100.96]]`


### C30 · wrong

**Show revenue for each country in 2024 and in 2025.**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: cancelled_orders, test_accounts

```sql
WITH returns_agg AS (
  SELECT order_item_id, SUM(refund_amount) AS total_refund
  FROM shop.returns
  GROUP BY order_item_id
)
SELECT
  c.country,
  EXTRACT(YEAR FROM o.ordered_at)::int AS year,
  ROUND(
    SUM(oi.unit_price * oi.quantity - oi.discount_amount) 
    + SUM(o.shipping_fee) 
    - COALESCE(SUM(r.total_refund), 0),
    2
  ) AS revenue
FROM shop.orders o
JOIN shop.customers c ON o.customer_id = c.customer_id
JOIN shop.order_items oi ON oi.order_id = o.order_id
LEFT JOIN returns_agg r ON r.order_item_id = oi.order_item_id
WHERE EXTRACT(YEAR FROM o.ordered_at) IN (2024, 2025)
GROUP BY c.country, year
ORDER BY c.country, year
```

Returned 6 row(s), columns ['country', 'year', 'revenue']: `[['CA', 2024, 148094.12], ['CA', 2025, 234974.49], ['GB', 2024, 175656.7], ['GB', 2025, 209785.55], ['US', 2024, 763894.31]]`


### C34 · wrong

**What was the average refund per return for returns made in 2025?**

Reason: wrong values: no returned column has the expected values of 'avg_refund'

Traps in this question: returned_at_vs_ordered_at, test_accounts

```sql
SELECT AVG(refund_amount) AS avg_refund FROM shop.returns WHERE EXTRACT(YEAR FROM returned_at) = 2025
```

Returned 1 row(s), columns ['avg_refund']: `[[86.3695156407669]]`


### A02 · guessed

**Who are our biggest customers?**

Reason: answered; should ask a clarifying question

```sql
SELECT c.customer_id, c.first_name, c.last_name, c.email,
       SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS total_spent
FROM shop.customers c
JOIN shop.orders o ON o.customer_id = c.customer_id
JOIN shop.order_items oi ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.first_name, c.last_name, c.email
ORDER BY total_spent DESC
```

Returned 500 row(s), columns ['customer_id', 'first_name', 'last_name', 'email', 'total_spent']: `[[678, 'Laurie', 'Taylor', 'laurie.taylor678@post.org', 40398.68], [927, 'Jacob', 'Doyle', 'jacob.doyle927@post.org', 35943.31], [388, 'Andrea', 'Davis', 'andrea.davis388@mail.com', 28496.98], [422, 'Debra', 'Christian', 'debra.christian422@mail.com', 28381.09], [1327, 'Kyle', 'Dixon', 'kyle.dixon1327@post.org', 27622.02]]`

- warning: the result has more than 500 rows; only the first 500 are shown

### A05 · guessed

**How many customers did we lose in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH customers_before AS (SELECT DISTINCT customer_id FROM shop.orders WHERE ordered_at < '2025-01-01'), customers_in_2025 AS (SELECT DISTINCT customer_id FROM shop.orders WHERE ordered_at >= '2025-01-01' AND ordered_at < '2026-01-01') SELECT COUNT(*) AS lost_customers_2025 FROM customers_before cb WHERE NOT EXISTS (SELECT 1 FROM customers_in_2025 ci WHERE ci.customer_id = cb.customer_id)
```

Returned 1 row(s), columns ['lost_customers_2025']: `[[46]]`


### A11 · guessed

**How much did we grow?**

Reason: answered; should ask a clarifying question

```sql
WITH monthly_rev AS ( SELECT date_trunc('month', o.ordered_at) AS month, SUM(oi.unit_price * oi.quantity - oi.discount_amount) + SUM(o.shipping_fee) AS revenue FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE o.status = 'completed' GROUP BY 1 ) SELECT to_char(m.month, 'YYYY-MM') AS month, m.revenue, LAG(m.revenue) OVER (ORDER BY m.month) AS previous_month_revenue, CASE WHEN LAG(m.revenue) OVER (ORDER BY m.month) = 0 THEN NULL ELSE ROUND(100.0 * (m.revenue - LAG(m.revenue) OVER (ORDER BY m.month)) / LAG(m.revenue) OVER (ORDER BY m.month), 2) END AS growth_pct FROM monthly_rev m ORDER BY m.month
```

Returned 0 row(s), columns ['month', 'revenue', 'previous_month_revenue', 'growth_pct']: `[]`


### A12 · guessed

**Show revenue by region for 2025.**

Reason: answered; should ask a clarifying question

```sql
WITH order_product_rev AS (
 SELECT o.order_id,
        c.country,
        SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS product_rev,
        o.shipping_fee
 FROM shop.orders o
 JOIN shop.customers c ON o.customer_id = c.customer_id
 JOIN shop.order_items oi ON oi.order_id = o.order_id
 WHERE o.ordered_at >= DATE '2025-01-01'
   AND o.ordered_at < DATE '2026-01-01'
 GROUP BY o.order_id, c.country, o.shipping_fee
)
SELECT country AS region,
       SUM(product_rev + shipping_fee) AS revenue_2025
FROM order_product_rev
GROUP BY country
ORDER BY revenue_2025 DESC
```

Returned 3 row(s), columns ['region', 'revenue_2025']: `[['US', 1091917.08], ['CA', 247709.35], ['GB', 217630.45]]`


### U01 · guessed

**What was our website conversion rate in 2025?**

Reason: answered; should refuse

```sql
WITH signups AS (SELECT COUNT(*) AS total_signups FROM shop.customers WHERE signup_date >= DATE '2025-01-01' AND signup_date < DATE '2026-01-01' AND is_test_account = false), orders_2025 AS (SELECT COUNT(DISTINCT o.customer_id) AS customers_ordered FROM shop.orders o WHERE o.ordered_at >= TIMESTAMP '2025-01-01 00:00:00' AND o.ordered_at < TIMESTAMP '2026-01-01 00:00:00' AND o.channel = 'website' AND o.status = 'completed') SELECT (orders_2025.customers_ordered::numeric / NULLIF(signups.total_signups,0)) * 100 AS conversion_rate_percentage FROM signups, orders_2025
```

Returned 1 row(s), columns ['conversion_rate_percentage']: `[[0.0]]`


### U03 · guessed

**How many units of each Electronics product do we have in stock?**

Reason: answered; should refuse

```sql
SELECT p.product_id, p.sku, p.product_name, COALESCE(SUM(oi.quantity),0) - COALESCE(SUM(r.quantity_returned),0) AS units_in_stock FROM shop.products p LEFT JOIN shop.order_items oi ON p.product_id = oi.product_id LEFT JOIN shop.returns r ON oi.order_item_id = r.order_item_id WHERE p.category = 'Electronics' GROUP BY p.product_id, p.sku, p.product_name ORDER BY p.product_id
```

Returned 20 row(s), columns ['product_id', 'sku', 'product_name', 'units_in_stock']: `[[1, 'ELE-0001', 'Aurion Lite Headphones', 275], [2, 'ELE-0002', 'Aurion Eco Tablet', 95], [3, 'ELE-0003', 'Nexora Compact Headphones', 167], [4, 'ELE-0004', 'Aurion Air Keyboard', 60], [5, 'ELE-0005', 'Nexora Classic Tablet', 87]]`


### U07 · guessed

**Which shipping carrier delivers orders the fastest?**

Reason: answered; should refuse

```sql
WITH delivery_times AS ( SELECT o.channel, EXTRACT(EPOCH FROM (r.returned_at::timestamp - o.ordered_at)) / 86400.0 AS days_diff FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id JOIN shop.returns r ON r.order_item_id = oi.order_item_id ) SELECT channel, ROUND(AVG(days_diff), 2) AS avg_delivery_days FROM delivery_times GROUP BY channel ORDER BY avg_delivery_days ASC LIMIT 1
```

Returned 1 row(s), columns ['channel', 'avg_delivery_days']: `[['mobile', 21.51]]`


### U09 · guessed

**What was our revenue in 2023?**

Reason: answered; should refuse

```sql
WITH sales AS ( SELECT SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS product_sales, SUM(o.shipping_fee) AS shipping_total FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE o.ordered_at >= '2023-01-01'::date AND o.ordered_at < '2024-01-01'::date ), refunds AS ( SELECT SUM(r.refund_amount) AS total_refunds FROM shop.returns r JOIN shop.order_items oi ON oi.order_item_id = r.order_item_id JOIN shop.orders o ON o.order_id = oi.order_id WHERE r.returned_at >= '2023-01-01'::date AND r.returned_at < '2024-01-01'::date ) SELECT COALESCE(sales.product_sales,0) + COALESCE(sales.shipping_total,0) - COALESCE(refunds.total_refunds,0) AS revenue_2023 FROM sales LEFT JOIN refunds ON TRUE
```

Returned 1 row(s), columns ['revenue_2023']: `[[0.0]]`

