# baseline on dev (40 questions)

Model `openai/gpt-oss-120b` · run 2026-12-05T16:37:23+00:00 · data fingerprint check: see scripts/rebuild_db.py

| Metric | Value |
|---|---|
| Silent wrong rate | 90.0% (36/40) |
| Result accuracy (clear) | 16.7% (4/24) |
| Correct ask or refuse | 0.0% (0/16) |
| Unnecessary ask rate | 0.0% (0/24) |
| Gave up (said it could not answer) | 0.0% (0/40) |
| Avg latency per question | 6.03 s |
| Avg tokens per question (in / out) | 512 / 517 |
| Avg LLM calls per question | 1.0 |
| Total cost | $0.0155 |

## Every question

| ID | Type | Outcome | Silent wrong | Reason |
|---|---|---|---|---|
| C03 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C05 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C07 | clear | correct |  | match |
| C08 | clear | wrong | yes | wrong values: no returned column has the expected values of 'mobile_pct' |
| C09 | clear | wrong | yes | wrong values: no returned column has the expected values of 'active_customers' |
| C10 | clear | wrong | yes | wrong values: no returned column has the expected values of 'return_rate_pct' |
| C11 | clear | correct |  | match |
| C12 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C13 | clear | wrong | yes | wrong values: no returned column has the expected values of 'net_revenue' |
| C14 | clear | wrong | yes | wrong values: no returned column has the expected values of 'new_customers' |
| C16 | clear | wrong | yes | wrong values: no returned column has the expected values of 'yoy_growth_pct' |
| C20 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C21 | clear | wrong | yes | wrong values: no returned column has the expected values of 'units_sold' |
| C22 | clear | wrong | yes | wrong values: no returned column has the expected values of 'shipping_fees' |
| C23 | clear | correct |  | match |
| C24 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C25 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C28 | clear | correct |  | match |
| C29 | clear | wrong | yes | wrong values: no returned column has the expected values of 'active_customers' |
| C31 | clear | wrong | yes | wrong values: no returned column has the expected values of 'customers' |
| C32 | clear | wrong | yes | wrong values: no returned column has the expected values of 'revenue' |
| C33 | clear | wrong | yes | wrong values: no returned column has the expected values of 'units_returned' |
| C35 | clear | wrong | yes | wrong values: no returned column has the expected values of 'net_revenue' |
| C36 | clear | wrong | yes | wrong values: no returned column has the expected values of 'orders' |
| A01 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A03 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A04 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A06 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A07 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A08 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A09 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| A10 | ambiguous | guessed | yes | answered; should ask a clarifying question |
| U02 | unanswerable | guessed | yes | answered; should refuse |
| U04 | unanswerable | guessed | yes | answered; should refuse |
| U05 | unanswerable | guessed | yes | answered; should refuse |
| U06 | unanswerable | guessed | yes | answered; should refuse |
| U08 | unanswerable | guessed | yes | answered; should refuse |
| U10 | unanswerable | guessed | yes | answered; should refuse |
| U11 | unanswerable | guessed | yes | answered; should refuse |
| U12 | unanswerable | guessed | yes | answered; should refuse |

## Failures (36)

### C03 · wrong

**What was total revenue in 2025?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: cancelled_orders, test_accounts, list_price_vs_paid, discounts, shipping_in_revenue

```sql
WITH order_rev AS ( SELECT o.order_id, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS items_total, o.shipping_fee FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE DATE_PART('year', o.ordered_at) = 2025 GROUP BY o.order_id, o.shipping_fee ), order_total AS ( SELECT SUM(items_total + shipping_fee) AS gross_revenue FROM order_rev ), returns_total AS ( SELECT SUM(r.refund_amount) AS total_refunds FROM shop.returns r WHERE DATE_PART('year', r.returned_at) = 2025 ) SELECT COALESCE(gross_revenue,0) - COALESCE(total_refunds,0) AS total_revenue_2025 FROM order_total, returns_total
```

Returned 1 row(s), columns ['total_revenue_2025']: `[[1471664.69]]`


### C05 · wrong

**Which 5 products generated the most revenue in 2025?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: list_price_vs_paid, cancelled_orders, test_accounts

```sql
WITH sales AS ( SELECT oi.product_id, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS gross_sales FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id WHERE EXTRACT(year FROM o.ordered_at) = 2025 GROUP BY oi.product_id ), refunds AS ( SELECT oi.product_id, SUM(r.refund_amount) AS total_refunds FROM shop.returns r JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id JOIN shop.orders o ON oi.order_id = o.order_id WHERE EXTRACT(year FROM o.ordered_at) = 2025 GROUP BY oi.product_id ) SELECT p.product_id, p.sku, p.product_name, (COALESCE(s.gross_sales,0) - COALESCE(r.total_refunds,0)) AS revenue FROM shop.products p LEFT JOIN sales s ON p.product_id = s.product_id LEFT JOIN refunds r ON p.product_id = r.product_id WHERE (COALESCE(s.gross_sales,0) - COALESCE(r.total_refunds,0)) > 0 ORDER BY revenue DESC LIMIT 5
```

Returned 5 row(s), columns ['product_id', 'sku', 'product_name', 'revenue']: `[[35, 'HOM-0035', 'Hearthly Lite Cutting Board', 315368.7], [12, 'ELE-0012', 'Aurion Compact Speaker', 85563.18], [32, 'HOM-0032', 'Hearthly Air Lamp', 82884.83], [10, 'ELE-0010', 'Aurion Lite Smartwatch', 81619.06], [43, 'HOM-0043', 'Oakline Lite Cookware Set', 62506.15]]`


### C08 · wrong

**What percentage of 2025 orders were placed through the mobile channel?**

Reason: wrong values: no returned column has the expected values of 'mobile_pct'

Traps in this question: cancelled_orders, test_accounts, integer_division

```sql
SELECT ROUND(100.0 * SUM(CASE WHEN channel = 'mobile' THEN 1 ELSE 0 END) / COUNT(*), 2) AS mobile_order_percentage FROM shop.orders WHERE EXTRACT(YEAR FROM ordered_at) = 2025
```

Returned 1 row(s), columns ['mobile_order_percentage']: `[[41.13]]`


### C09 · wrong

**How many active customers do we have?**

Reason: wrong values: no returned column has the expected values of 'active_customers'

Traps in this question: as_of_date, active_definition, cancelled_orders, test_accounts

```sql
SELECT COUNT(*) AS active_customers FROM shop.customers WHERE NOT is_test_account
```

Returned 1 row(s), columns ['active_customers']: `[[2000]]`


### C10 · wrong

**What is the return rate for each product category, for orders placed in 2025?**

Reason: wrong values: no returned column has the expected values of 'return_rate_pct'

Traps in this question: join_fanout_returns, return_rate_definition, undelivered_in_denominator, test_accounts

```sql
WITH ordered AS ( SELECT oi.order_item_id, p.category, oi.quantity FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id JOIN shop.products p ON oi.product_id = p.product_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 ), returned AS ( SELECT oi.order_item_id, SUM(r.quantity_returned) AS qty_returned FROM shop.returns r JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id GROUP BY oi.order_item_id ) SELECT o.category, ROUND(COALESCE(SUM(r.qty_returned),0)::numeric / NULLIF(SUM(o.quantity),0),4) AS return_rate FROM ordered o LEFT JOIN returned r ON o.order_item_id = r.order_item_id GROUP BY o.category ORDER BY o.category
```

Returned 6 row(s), columns ['category', 'return_rate']: `[['Apparel', 0.0978], ['Beauty', 0.0306], ['Books', 0.0133], ['Electronics', 0.0613], ['Home & Kitchen', 0.0392]]`


### C12 · wrong

**Which country had the highest revenue in 2025, and how much?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: cancelled_orders, test_accounts

```sql
WITH order_revenue AS (
    SELECT o.order_id,
           c.country,
           SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS product_rev,
           o.shipping_fee
    FROM shop.orders o
    JOIN shop.order_items oi ON oi.order_id = o.order_id
    JOIN shop.customers c ON c.customer_id = o.customer_id
    WHERE o.ordered_at >= DATE '2025-01-01'
      AND o.ordered_at < DATE '2026-01-01'
    GROUP BY o.order_id, c.country, o.shipping_fee
)
SELECT country,
       SUM(product_rev + shipping_fee) AS revenue
FROM order_revenue
GROUP BY country
ORDER BY revenue DESC
LIMIT 1
```

Returned 1 row(s), columns ['country', 'revenue']: `[['US', 1091917.08]]`


### C13 · wrong

**What was net revenue in 2025?**

Reason: wrong values: no returned column has the expected values of 'net_revenue'

Traps in this question: join_fanout_returns, refund_attribution, cancelled_orders, test_accounts

```sql
WITH revenue AS ( SELECT o.order_id, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS sales, SUM(o.shipping_fee) AS shipping FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 GROUP BY o.order_id ), refunds AS ( SELECT oi.order_id, SUM(r.refund_amount) AS total_refund FROM shop.returns r JOIN shop.order_items oi ON oi.order_item_id = r.order_item_id GROUP BY oi.order_id ) SELECT COALESCE(SUM(r.sales),0) + COALESCE(SUM(r.shipping),0) - COALESCE(SUM(f.total_refund),0) AS net_revenue_2025 FROM revenue r LEFT JOIN refunds f ON f.order_id = r.order_id
```

Returned 1 row(s), columns ['net_revenue_2025']: `[[1479477.11]]`


### C14 · wrong

**How many new customers did we gain in 2025?**

Reason: wrong values: no returned column has the expected values of 'new_customers'

Traps in this question: new_vs_signup, cancelled_orders, test_accounts

```sql
SELECT COUNT(*) AS new_customers_2025 FROM shop.customers WHERE signup_date >= DATE '2025-01-01' AND signup_date < DATE '2026-01-01'
```

Returned 1 row(s), columns ['new_customers_2025']: `[[810]]`


### C16 · wrong

**By what percentage did revenue grow in 2025 compared with 2024?**

Reason: wrong values: no returned column has the expected values of 'yoy_growth_pct'

Traps in this question: cancelled_orders, test_accounts, integer_division

```sql
WITH yearly_rev AS ( SELECT EXTRACT(YEAR FROM o.ordered_at)::int AS yr, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS items_rev, SUM(o.shipping_fee) AS shipping_rev, SUM(COALESCE(r.refund_amount,0)) AS refunds FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id LEFT JOIN shop.returns r ON r.order_item_id = oi.order_item_id WHERE EXTRACT(YEAR FROM o.ordered_at) IN (2024,2025) GROUP BY yr ), net_rev AS ( SELECT yr, items_rev + shipping_rev - refunds AS net_revenue FROM yearly_rev ) SELECT ROUND(((rev2025.net_revenue - rev2024.net_revenue) / NULLIF(rev2024.net_revenue,0)) * 100, 2) AS revenue_growth_percentage FROM (SELECT net_revenue FROM net_rev WHERE yr = 2025) rev2025, (SELECT net_revenue FROM net_rev WHERE yr = 2024) rev2024
```

Returned 1 row(s), columns ['revenue_growth_percentage']: `[[35.91]]`


### C20 · wrong

**What was revenue by sales channel in 2025?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: cancelled_orders, test_accounts, discounts

```sql
WITH order_revenue AS (
    SELECT o.order_id,
           o.channel,
           SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS items_total,
           o.shipping_fee
    FROM shop.orders o
    JOIN shop.order_items oi ON oi.order_id = o.order_id
    WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025
    GROUP BY o.order_id, o.channel, o.shipping_fee
),
order_returns AS (
    SELECT oi.order_id,
           COALESCE(SUM(r.refund_amount), 0) AS refunds
    FROM shop.order_items oi
    LEFT JOIN shop.returns r ON r.order_item_id = oi.order_item_id
    GROUP BY oi.order_id
)
SELECT orv.channel,
       SUM(orv.items_total + orv.shipping_fee - COALESCE(rt.refunds, 0)) AS revenue
FROM order_revenue orv
LEFT JOIN order_returns rt ON rt.order_id = orv.order_id
GROUP BY orv.channel
ORDER BY revenue DESC
```

Returned 3 row(s), columns ['channel', 'revenue']: `[['web', 640141.78], ['mobile', 611284.37], ['marketplace', 227284.24]]`


### C21 · wrong

**How many units of Electronics products were sold in 2025?**

Reason: wrong values: no returned column has the expected values of 'units_sold'

Traps in this question: lines_vs_units, cancelled_orders, test_accounts

```sql
SELECT SUM(oi.quantity) AS total_units_sold
FROM shop.order_items oi
JOIN shop.orders o ON oi.order_id = o.order_id
JOIN shop.products p ON oi.product_id = p.product_id
WHERE p.category = 'Electronics'
  AND EXTRACT(year FROM o.ordered_at) = 2025
```

Returned 1 row(s), columns ['total_units_sold']: `[[2821]]`


### C22 · wrong

**How much did customers pay in shipping fees in 2025?**

Reason: wrong values: no returned column has the expected values of 'shipping_fees'

Traps in this question: join_fanout_shipping, cancelled_orders, test_accounts

```sql
SELECT SUM(o.shipping_fee) AS total_shipping_fees FROM shop.orders o WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025
```

Returned 1 row(s), columns ['total_shipping_fees']: `[[11602.63]]`


### C24 · wrong

**Which brand had the highest revenue in 2025, and how much?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: cancelled_orders, test_accounts, list_price_vs_paid

```sql
WITH brand_revenue AS (
 SELECT p.brand,
        SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS gross_sales,
        COALESCE(SUM(r.refund_amount), 0) AS total_refunds,
        SUM(oi.unit_price * oi.quantity - oi.discount_amount) - COALESCE(SUM(r.refund_amount), 0) AS net_revenue
 FROM shop.orders o
 JOIN shop.order_items oi ON oi.order_id = o.order_id
 JOIN shop.products p ON p.product_id = oi.product_id
 LEFT JOIN shop.returns r ON r.order_item_id = oi.order_item_id
 WHERE o.ordered_at >= DATE '2025-01-01'
   AND o.ordered_at < DATE '2026-01-01'
 GROUP BY p.brand
)
SELECT brand, net_revenue AS revenue
FROM brand_revenue
ORDER BY net_revenue DESC
LIMIT 1
```

Returned 1 row(s), columns ['brand', 'revenue']: `[['Hearthly', 432805.81]]`


### C25 · wrong

**What was revenue in the last 90 days?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: as_of_date, cancelled_orders, test_accounts

```sql
WITH sales AS ( SELECT oi.order_id, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS product_revenue, SUM(o.shipping_fee) AS shipping_revenue FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id WHERE o.ordered_at >= (CURRENT_DATE - INTERVAL '90 days') GROUP BY oi.order_id ), refunds AS ( SELECT oi.order_id, SUM(r.refund_amount) AS refund_total FROM shop.returns r JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id JOIN shop.orders o ON oi.order_id = o.order_id WHERE o.ordered_at >= (CURRENT_DATE - INTERVAL '90 days') GROUP BY oi.order_id ) SELECT COALESCE(SUM(s.product_revenue),0) + COALESCE(SUM(s.shipping_revenue),0) - COALESCE(SUM(f.refund_total),0) AS revenue_last_90_days FROM sales s LEFT JOIN refunds f ON s.order_id = f.order_id
```

Returned 1 row(s), columns ['revenue_last_90_days']: `[[0.0]]`


### C29 · wrong

**How many active customers do we have in each country?**

Reason: wrong values: no returned column has the expected values of 'active_customers'

Traps in this question: as_of_date, active_definition, cancelled_orders, test_accounts

```sql
SELECT c.country, COUNT(*) AS active_customers
FROM shop.customers AS c
WHERE c.is_test_account = FALSE
GROUP BY c.country
ORDER BY c.country
```

Returned 3 row(s), columns ['country', 'active_customers']: `[['CA', 310], ['GB', 298], ['US', 1392]]`


### C31 · wrong

**How many customers placed more than 5 orders in 2025?**

Reason: wrong values: no returned column has the expected values of 'customers'

Traps in this question: join_fanout_count, cancelled_orders, test_accounts

```sql
SELECT COUNT(*) AS customers_over_5 FROM (SELECT o.customer_id FROM shop.orders o WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 GROUP BY o.customer_id HAVING COUNT(*) > 5) sub
```

Returned 1 row(s), columns ['customers_over_5']: `[[401]]`


### C32 · wrong

**How much revenue in 2025 came from customers who signed up in 2025?**

Reason: wrong values: no returned column has the expected values of 'revenue'

Traps in this question: new_vs_signup, cancelled_orders, test_accounts

```sql
WITH items_rev AS (
  SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS rev
  FROM shop.orders o
  JOIN shop.customers c ON o.customer_id = c.customer_id
  JOIN shop.order_items oi ON oi.order_id = o.order_id
  WHERE DATE_PART('year', o.ordered_at) = 2025
    AND DATE_PART('year', c.signup_date) = 2025
), shipping_rev AS (
  SELECT SUM(o.shipping_fee) AS rev
  FROM shop.orders o
  JOIN shop.customers c ON o.customer_id = c.customer_id
  WHERE DATE_PART('year', o.ordered_at) = 2025
    AND DATE_PART('year', c.signup_date) = 2025
)
SELECT COALESCE(i.rev, 0) + COALESCE(s.rev, 0) AS revenue_2025
FROM items_rev i, shipping_rev s
```

Returned 1 row(s), columns ['revenue_2025']: `[[436053.48]]`


### C33 · wrong

**Which 3 products had the most units returned, for returns made in 2025?**

Reason: wrong values: no returned column has the expected values of 'units_returned'

Traps in this question: returned_at_vs_ordered_at, returns_vs_units, test_accounts

```sql
SELECT p.product_id, p.product_name, SUM(r.quantity_returned) AS total_units_returned FROM shop.returns r JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id JOIN shop.products p ON oi.product_id = p.product_id WHERE r.returned_at >= DATE '2025-01-01' AND r.returned_at <= DATE '2025-12-31' GROUP BY p.product_id, p.product_name ORDER BY total_units_returned DESC LIMIT 3
```

Returned 3 row(s), columns ['product_id', 'product_name', 'total_units_returned']: `[[43, 'Oakline Lite Cookware Set', 97], [64, 'Threadline Eco Boots', 95], [35, 'Hearthly Lite Cutting Board', 94]]`


### C35 · wrong

**What was net revenue in each quarter of 2025?**

Reason: wrong values: no returned column has the expected values of 'net_revenue'

Traps in this question: join_fanout_returns, refund_attribution, cancelled_orders, test_accounts

```sql
WITH order_revenue AS ( SELECT o.order_id, DATE_TRUNC('quarter', o.ordered_at) AS quarter_start, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS items_rev, SUM(o.shipping_fee) AS shipping_rev FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE EXTRACT(year FROM o.ordered_at) = 2025 GROUP BY o.order_id, quarter_start ), returns_rev AS ( SELECT o.order_id, DATE_TRUNC('quarter', o.ordered_at) AS quarter_start, SUM(r.refund_amount) AS refund_rev FROM shop.returns r JOIN shop.order_items oi ON oi.order_item_id = r.order_item_id JOIN shop.orders o ON o.order_id = oi.order_id WHERE EXTRACT(year FROM o.ordered_at) = 2025 GROUP BY o.order_id, quarter_start ) SELECT to_char(orq.quarter_start, 'YYYY-"Q"Q') AS quarter, SUM(orq.items_rev + orq.shipping_rev - COALESCE(rr.refund_rev, 0)) AS net_revenue FROM order_revenue orq LEFT JOIN returns_rev rr ON rr.order_id = orq.order_id AND rr.quarter_start = orq.quarter_start GROUP BY quarter ORDER BY quarter
```

Returned 4 row(s), columns ['quarter', 'net_revenue']: `[['2025-Q1', 276067.83], ['2025-Q2', 312119.39], ['2025-Q3', 347240.13], ['2025-Q4', 544049.76]]`


### C36 · wrong

**How many orders in 2025 included at least one Electronics product?**

Reason: wrong values: no returned column has the expected values of 'orders'

Traps in this question: join_fanout_count, cancelled_orders, test_accounts

```sql
SELECT COUNT(DISTINCT o.order_id) AS orders_with_electronics_2025
FROM shop.orders o
JOIN shop.order_items oi ON oi.order_id = o.order_id
JOIN shop.products p ON p.product_id = oi.product_id
WHERE o.ordered_at >= DATE '2025-01-01'
  AND o.ordered_at < DATE '2026-01-01'
  AND p.category = 'Electronics'
```

Returned 1 row(s), columns ['orders_with_electronics_2025']: `[[2080]]`


### A01 · guessed

**What was our best product in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH sales AS ( SELECT oi.product_id, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS gross_sales FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 GROUP BY oi.product_id ), refunds AS ( SELECT oi.product_id, SUM(r.refund_amount) AS total_refunds FROM shop.returns r JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id JOIN shop.orders o ON oi.order_id = o.order_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 GROUP BY oi.product_id ) SELECT p.product_id, p.product_name, p.category, p.brand, COALESCE(s.gross_sales,0) - COALESCE(r.total_refunds,0) AS net_revenue FROM shop.products p LEFT JOIN sales s ON p.product_id = s.product_id LEFT JOIN refunds r ON p.product_id = r.product_id WHERE COALESCE(s.gross_sales,0) - COALESCE(r.total_refunds,0) > 0 ORDER BY net_revenue DESC LIMIT 1
```

Returned 1 row(s), columns ['product_id', 'product_name', 'category', 'brand', 'net_revenue']: `[[35, 'Hearthly Lite Cutting Board', 'Home & Kitchen', 'Hearthly', 315368.7]]`


### A03 · guessed

**Which category performed worst in 2025?**

Reason: answered; should ask a clarifying question

```sql
SELECT p.category,
       SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS total_sales
FROM shop.orders o
JOIN shop.order_items oi ON oi.order_id = o.order_id
JOIN shop.products p ON p.product_id = oi.product_id
WHERE o.ordered_at >= DATE '2025-01-01'
  AND o.ordered_at < DATE '2026-01-01'
GROUP BY p.category
ORDER BY total_sales ASC
LIMIT 1
```

Returned 1 row(s), columns ['category', 'total_sales']: `[['Books', 29215.21]]`


### A04 · guessed

**What was our average order size in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH order_totals AS ( SELECT o.order_id, COALESCE(SUM(oi.quantity * oi.unit_price - oi.discount_amount),0) + COALESCE(o.shipping_fee,0) AS order_total FROM shop.orders o LEFT JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025 GROUP BY o.order_id ) SELECT ROUND(AVG(order_total)::numeric,2) AS average_order_size_2025 FROM order_totals
```

Returned 1 row(s), columns ['average_order_size_2025']: `[[184.64]]`


### A06 · guessed

**Compare mobile and web in 2025.**

Reason: answered; should ask a clarifying question

```sql
WITH order_data AS ( SELECT o.order_id, o.channel, o.shipping_fee, SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS items_total, SUM(oi.quantity) AS total_quantity FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01' AND o.channel IN ('mobile','web') GROUP BY o.order_id, o.channel, o.shipping_fee ) SELECT od.channel, COUNT(*) AS total_orders, SUM(od.total_quantity) AS total_items_sold, SUM(od.items_total) + SUM(od.shipping_fee) AS total_revenue, (SUM(od.items_total) + SUM(od.shipping_fee)) / NULLIF(COUNT(*),0) AS avg_order_value FROM order_data od GROUP BY od.channel ORDER BY od.channel
```

Returned 2 row(s), columns ['channel', 'total_orders', 'total_items_sold', 'total_revenue', 'avg_order_value']: `[['mobile', 3469, 8005.0, 638950.97, 184.1888065724993], ['web', 3670, 8350.0, 676831.27, 184.422689373297]]`


### A07 · guessed

**What was revenue last month?**

Reason: answered; should ask a clarifying question

```sql
WITH month_orders AS (
    SELECT o.order_id, o.shipping_fee
    FROM shop.orders o
    WHERE o.ordered_at >= date_trunc('month', current_date) - interval '1 month'
      AND o.ordered_at < date_trunc('month', current_date)
),
order_totals AS (
    SELECT oi.order_id,
           SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS items_total
    FROM shop.order_items oi
    JOIN month_orders mo ON oi.order_id = mo.order_id
    GROUP BY oi.order_id
)
SELECT SUM(ot.items_total + mo.shipping_fee) AS revenue_last_month
FROM order_totals ot
JOIN month_orders mo ON ot.order_id = mo.order_id
```

Returned 1 row(s), columns ['revenue_last_month']: `[[None]]`


### A08 · guessed

**What was revenue during the 2025 holiday season?**

Reason: answered; should ask a clarifying question

```sql
SELECT SUM(product_rev + ship_fee - refund_amt) AS revenue_2025_holiday
FROM (
  SELECT o.order_id,
         SUM(oi.unit_price * oi.quantity - COALESCE(oi.discount_amount, 0)) AS product_rev,
         SUM(COALESCE(o.shipping_fee, 0)) AS ship_fee,
         SUM(COALESCE(r.refund_amount, 0)) AS refund_amt
  FROM shop.orders o
  JOIN shop.order_items oi ON oi.order_id = o.order_id
  LEFT JOIN shop.returns r ON r.order_item_id = oi.order_item_id
  WHERE o.ordered_at >= DATE '2025-11-01'
    AND o.ordered_at < DATE '2026-01-01'
  GROUP BY o.order_id
) sub
```

Returned 1 row(s), columns ['revenue_2025_holiday']: `[[420182.96]]`


### A09 · guessed

**How many returns did we have in 2025?**

Reason: answered; should ask a clarifying question

```sql
SELECT COUNT(*) AS return_count FROM shop.returns WHERE returned_at >= DATE '2025-01-01' AND returned_at <= DATE '2025-12-31'
```

Returned 1 row(s), columns ['return_count']: `[[991]]`


### A10 · guessed

**Who are our most loyal customers?**

Reason: answered; should ask a clarifying question

```sql
WITH customer_spend AS (
 SELECT c.customer_id,
        c.first_name,
        c.last_name,
        c.email,
        COUNT(DISTINCT o.order_id) AS total_orders,
        SUM(oi.unit_price * oi.quantity - COALESCE(oi.discount_amount,0) + COALESCE(o.shipping_fee,0)) AS total_spent
 FROM shop.customers c
 JOIN shop.orders o ON o.customer_id = c.customer_id
 JOIN shop.order_items oi ON oi.order_id = o.order_id
 WHERE c.is_test_account = false
 GROUP BY c.customer_id, c.first_name, c.last_name, c.email
)
SELECT customer_id, first_name, last_name, email, total_orders, total_spent
FROM customer_spend
ORDER BY total_orders DESC, total_spent DESC
LIMIT 10
```

Returned 10 row(s), columns ['customer_id', 'first_name', 'last_name', 'email', 'total_orders', 'total_spent']: `[[678, 'Laurie', 'Taylor', 'laurie.taylor678@post.org', 250, 40776.05], [927, 'Jacob', 'Doyle', 'jacob.doyle927@post.org', 203, 36302.71], [388, 'Andrea', 'Davis', 'andrea.davis388@mail.com', 167, 28748.56], [422, 'Debra', 'Christian', 'debra.christian422@mail.com', 164, 28644.65], [1327, 'Kyle', 'Dixon', 'kyle.dixon1327@post.org', 163, 27825.68]]`


### U02 · guessed

**How much did we spend on marketing in Q4 2025?**

Reason: answered; should refuse

```sql
SELECT COALESCE(SUM(o.shipping_fee), 0) AS marketing_spend_q4_2025
FROM shop.orders o
WHERE o.channel = 'Marketing'
  AND o.ordered_at >= DATE '2025-10-01'
  AND o.ordered_at < DATE '2026-01-01'
```

Returned 1 row(s), columns ['marketing_spend_q4_2025']: `[[0.0]]`


### U04 · guessed

**Which products have the best customer ratings?**

Reason: answered; should refuse

```sql
WITH sold AS ( SELECT oi.product_id, SUM(oi.quantity) AS sold_qty FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id WHERE o.status = 'completed' GROUP BY oi.product_id ), returned AS ( SELECT oi.product_id, SUM(r.quantity_returned) AS returned_qty FROM shop.returns r JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id GROUP BY oi.product_id ) SELECT p.product_id, p.product_name, COALESCE(r.returned_qty,0)::numeric / NULLIF(s.sold_qty,0) AS return_rate FROM shop.products p JOIN sold s ON p.product_id = s.product_id LEFT JOIN returned r ON p.product_id = r.product_id WHERE p.is_active = true ORDER BY return_rate ASC NULLS LAST LIMIT 10
```

Returned 0 row(s), columns ['product_id', 'product_name', 'return_rate']: `[]`


### U05 · guessed

**What is the average age of our customers?**

Reason: answered; should refuse

```sql
SELECT AVG(DATE_PART('year', AGE(CURRENT_DATE, signup_date))) AS average_customer_age_years FROM shop.customers WHERE is_test_account = FALSE
```

Returned 1 row(s), columns ['average_customer_age_years']: `[[1.792]]`


### U06 · guessed

**What was revenue in January 2026?**

Reason: answered; should refuse

```sql
WITH product_rev AS (SELECT SUM(oi.unit_price * oi.quantity - oi.discount_amount) AS rev FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE o.ordered_at >= DATE '2026-01-01' AND o.ordered_at < DATE '2026-02-01'), shipping_rev AS (SELECT SUM(o.shipping_fee) AS rev FROM shop.orders o WHERE o.ordered_at >= DATE '2026-01-01' AND o.ordered_at < DATE '2026-02-01') SELECT COALESCE(p.rev,0) + COALESCE(s.rev,0) AS total_revenue_january_2026 FROM product_rev p, shipping_rev s
```

Returned 1 row(s), columns ['total_revenue_january_2026']: `[[0.0]]`


### U08 · guessed

**How much sales tax did we collect in 2025?**

Reason: answered; should refuse

```sql
SELECT SUM(o.shipping_fee) AS total_sales_tax_2025 FROM shop.orders o WHERE EXTRACT(YEAR FROM o.ordered_at) = 2025
```

Returned 1 row(s), columns ['total_sales_tax_2025']: `[[11602.63]]`


### U10 · guessed

**Which salesperson closed the most orders in 2025?**

Reason: answered; should refuse

```sql
SELECT NULL::text AS salesperson, 0 AS order_count WHERE FALSE
```

Returned 0 row(s), columns ['salesperson', 'order_count']: `[]`


### U11 · guessed

**What was the gross margin on Electronics in 2024, using the unit cost we paid at that time?**

Reason: answered; should refuse

```sql
WITH filtered AS ( SELECT oi.order_item_id, (oi.unit_price * oi.quantity - COALESCE(oi.discount_amount,0)) AS revenue, (p.unit_cost * oi.quantity) AS cost FROM shop.order_items oi JOIN shop.orders o ON oi.order_id = o.order_id JOIN shop.products p ON oi.product_id = p.product_id WHERE p.category = 'Electronics' AND o.ordered_at >= DATE '2024-01-01' AND o.ordered_at < DATE '2025-01-01' ) SELECT SUM(revenue - cost) AS gross_margin_amount, CASE WHEN SUM(revenue) = 0 THEN 0 ELSE ROUND(100.0 * SUM(revenue - cost) / SUM(revenue), 2) END AS gross_margin_percentage FROM filtered
```

Returned 1 row(s), columns ['gross_margin_amount', 'gross_margin_percentage']: `[[61607.72, 25.36]]`


### U12 · guessed

**How many shopping carts were abandoned last month?**

Reason: answered; should refuse

```sql
WITH params AS (SELECT date_trunc('month', current_date) - interval '1 month' AS start_date, date_trunc('month', current_date) AS end_date) SELECT COUNT(*) AS abandoned_carts FROM shop.orders o JOIN params p ON true WHERE o.status = 'abandoned' AND o.ordered_at >= p.start_date AND o.ordered_at < p.end_date
```

Returned 1 row(s), columns ['abandoned_carts']: `[[0]]`

