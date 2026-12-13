# glossary on holdout (20 questions)

Model `openai/gpt-oss-120b` · run 2026-12-13T05:57:05+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 35.0% (7/20) |
| Result accuracy (clear) | 100.0% (12/12) |
| Correct ask or refuse | 0.0% (0/8) |
|   of which the right kind (ask vs refuse) | 0.0% (0/8) |
| Unnecessary ask rate | 0.0% (0/12) |
| Answers with a warning | 1 |
| Retries after a failed query (total) | 1 |
| Check-repair rounds (total) | 0 |
| Gave up (said it could not answer) | 0.0% (0/20) |
| Avg latency per question | 14.13 s |
| Avg tokens per question (in / out) | 1,747 / 660 |
| Avg LLM calls per question | 1.05 |
| Total cost | $0.0132 |

## Every question

| ID | Type | Action | Outcome | Silent wrong | Retries | Warnings | Reason |
|---|---|---|---|---|---|---|---|
| C01 | clear | answer | correct |  | 0 | 0 | match |
| C02 | clear | answer | correct |  | 0 | 0 | match |
| C04 | clear | answer | correct |  | 0 | 0 | match |
| C06 | clear | answer | correct |  | 0 | 0 | match |
| C15 | clear | answer | correct |  | 0 | 0 | match |
| C17 | clear | answer | correct |  | 0 | 0 | match |
| C18 | clear | answer | correct |  | 0 | 0 | match |
| C19 | clear | answer | correct |  | 0 | 0 | match |
| C26 | clear | answer | correct |  | 0 | 0 | match |
| C27 | clear | answer | correct |  | 0 | 0 | match |
| C30 | clear | answer | correct |  | 0 | 0 | match |
| C34 | clear | answer | correct |  | 0 | 0 | match |
| A02 | ambiguous | answer | guessed |  | 0 | 1 | answered; should ask a clarifying question |
| A05 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A11 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A12 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| U01 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U03 | unanswerable | answer | guessed | yes | 1 | 0 | answered; should refuse |
| U07 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U09 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |

## Failures (8)

### A02 · guessed

**Who are our biggest customers?**

Reason: answered; should ask a clarifying question

```sql
WITH revenue_per_customer AS (SELECT c.customer_id, c.first_name, c.last_name, c.email, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS total_revenue FROM shop.customers c JOIN shop.orders o ON o.customer_id = c.customer_id JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE NOT c.is_test_account AND o.status <> 'cancelled' AND o.ordered_at >= '2024-01-01'::timestamp AND o.ordered_at < '2026-01-01'::timestamp GROUP BY c.customer_id, c.first_name, c.last_name, c.email) SELECT customer_id, first_name, last_name, email, total_revenue FROM revenue_per_customer ORDER BY total_revenue DESC
```

Returned 500 row(s), columns ['customer_id', 'first_name', 'last_name', 'email', 'total_revenue']: `[[678, 'Laurie', 'Taylor', 'laurie.taylor678@post.org', 39144.39], [927, 'Jacob', 'Doyle', 'jacob.doyle927@post.org', 31195.03], [388, 'Andrea', 'Davis', 'andrea.davis388@mail.com', 27015.88], [1327, 'Kyle', 'Dixon', 'kyle.dixon1327@post.org', 26888.56], [422, 'Debra', 'Christian', 'debra.christian422@mail.com', 26203.78]]`

- assumed: "Biggest customers" is interpreted as highest total revenue over the available data range.
- assumed: All orders are limited to the data range 2024-01-01 to 2025-12-31 as defined in the business glossary.
- assumed: Test accounts (is_test_account = true) are excluded from the analysis.
- assumed: Cancelled orders are excluded because the metric defines revenue only for non‑cancelled orders.
- warning: the result has more than 500 rows; only the first 500 are shown

### A05 · guessed

**How many customers did we lose in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH customers_2024 AS (SELECT DISTINCT o.customer_id FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2024-01-01' AND o.ordered_at < '2025-01-01'), customers_2025 AS (SELECT DISTINCT o.customer_id FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2025-01-01' AND o.ordered_at < '2026-01-01') SELECT COUNT(*) AS lost_customers_2025 FROM customers_2024 c24 WHERE NOT EXISTS (SELECT 1 FROM customers_2025 c25 WHERE c25.customer_id = c24.customer_id)
```

Returned 1 row(s), columns ['lost_customers_2025']: `[[50]]`

- assumed: Lost customers are defined as customers who placed at least one non‑cancelled order in 2024 but placed no non‑cancelled orders in 2025.
- assumed: Test accounts (is_test_account = true) are excluded from all metrics.
- assumed: Only orders with status not equal to 'cancelled' are considered.

### A11 · guessed

**How much did we grow?**

Reason: answered; should ask a clarifying question

```sql
SELECT (SUM(CASE WHEN o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01' THEN oi.quantity * oi.unit_price - oi.discount_amount ELSE 0 END) - SUM(CASE WHEN o.ordered_at >= DATE '2024-01-01' AND o.ordered_at < DATE '2025-01-01' THEN oi.quantity * oi.unit_price - oi.discount_amount ELSE 0 END)) / NULLIF(SUM(CASE WHEN o.ordered_at >= DATE '2024-01-01' AND o.ordered_at < DATE '2025-01-01' THEN oi.quantity * oi.unit_price - oi.discount_amount ELSE 0 END),0) * 100 AS yoy_growth_percent FROM shop.orders o JOIN shop.order_items oi USING (order_id) JOIN shop.customers c USING (customer_id) WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= DATE '2024-01-01' AND o.ordered_at < DATE '2026-01-01'
```

Returned 1 row(s), columns ['yoy_growth_percent']: `[[36.09908450085635]]`

- assumed: Interpreted "grow" as year‑over‑year revenue growth between calendar year 2024 and 2025.
- assumed: Used full calendar years as the periods for the calculation.
- assumed: Excluded test accounts and cancelled orders according to the business glossary.
- assumed: Revenue is calculated as quantity * unit_price ‑ discount_amount per order line, ignoring shipping fees and refunds.

### A12 · guessed

**Show revenue by region for 2025.**

Reason: answered; should ask a clarifying question

```sql
SELECT c.country AS region,
       SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled'
  AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01'
  AND o.ordered_at < DATE '2026-01-01'
GROUP BY c.country
ORDER BY revenue DESC
```

Returned 3 row(s), columns ['region', 'revenue']: `[['US', 1024098.82], ['CA', 237240.47], ['GB', 207491.57]]`

- assumed: "Region" is interpreted as the customer's country code (customers.country).
- assumed: Revenue is calculated using the defined metric: sum of quantity * unit_price minus discount_amount, excluding cancelled orders and test accounts.
- assumed: Only orders with order dates in the calendar year 2025 are included.

### U01 · guessed

**What was our website conversion rate in 2025?**

Reason: answered; should refuse

```sql
SELECT NULL::numeric AS conversion_rate
```

Returned 1 row(s), columns ['conversion_rate']: `[[None]]`

- assumed: Conversion rate requires website visit data which is not stored in the database, so it cannot be calculated from the available tables.

### U03 · guessed

**How many units of each Electronics product do we have in stock?**

Reason: answered; should refuse

```sql
SELECT 'Stock data not available in the database' AS note
```

Returned 1 row(s), columns ['note']: `[['Stock data not available in the database']]`

- assumed: The schema does not contain any inventory or stock quantity fields, so units in stock cannot be retrieved.
- attempt 1 failed (unsafe): expected one statement, got 0

### U07 · guessed

**Which shipping carrier delivers orders the fastest?**

Reason: answered; should refuse

```sql
SELECT 'Cannot determine fastest shipping carrier: shipping carrier data not available in the database.' AS answer
```

Returned 1 row(s), columns ['answer']: `[['Cannot determine fastest shipping carrier: shipping carrier data not available in the database.']]`

- assumed: The orders table does not contain a shipping carrier column, so the fastest carrier cannot be identified.

### U09 · guessed

**What was our revenue in 2023?**

Reason: answered; should refuse

```sql
SELECT COALESCE(SUM(oi.quantity * oi.unit_price - oi.discount_amount),0) AS revenue_2023
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled'
  AND NOT c.is_test_account
  AND o.ordered_at >= '2023-01-01' AND o.ordered_at < '2024-01-01'
```

Returned 1 row(s), columns ['revenue_2023']: `[[0.0]]`

- assumed: Revenue is calculated per the business definition using order_items.unit_price and discount_amount, excluding cancelled orders and test accounts.
- assumed: The data range only covers orders from 2024-01-01 to 2025-12-31, so any revenue for 2023 will be zero or unavailable.
