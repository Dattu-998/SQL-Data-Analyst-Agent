# glossary on dev (40 questions)

Model `openai/gpt-oss-120b` · run 2026-12-06T06:02:29+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 45.0% (18/40) |
| Result accuracy (clear) | 91.7% (22/24) |
| Correct ask or refuse | 0.0% (0/16) |
|   of which the right kind (ask vs refuse) | 0.0% (0/16) |
| Unnecessary ask rate | 0.0% (0/24) |
| Answers with a warning | 0 |
| Retries after a failed query (total) | 1 |
| Check-repair rounds (total) | 0 |
| Gave up (said it could not answer) | 0.0% (0/40) |
| Avg latency per question | 11.35 s |
| Avg tokens per question (in / out) | 1,665 / 644 |
| Avg LLM calls per question | 1.02 |
| Total cost | $0.0254 |

## Every question

| ID | Type | Action | Outcome | Silent wrong | Retries | Warnings | Reason |
|---|---|---|---|---|---|---|---|
| C03 | clear | answer | correct |  | 0 | 0 | match |
| C05 | clear | answer | correct |  | 0 | 0 | match |
| C07 | clear | answer | correct |  | 0 | 0 | match |
| C08 | clear | answer | correct |  | 0 | 0 | match |
| C09 | clear | answer | correct |  | 0 | 0 | match |
| C10 | clear | answer | correct |  | 0 | 0 | match |
| C11 | clear | answer | correct |  | 0 | 0 | match |
| C12 | clear | answer | correct |  | 0 | 0 | match |
| C13 | clear | answer | correct |  | 0 | 0 | match |
| C14 | clear | answer | correct |  | 0 | 0 | match |
| C16 | clear | answer | correct |  | 0 | 0 | match |
| C20 | clear | answer | correct |  | 0 | 0 | match |
| C21 | clear | answer | correct |  | 0 | 0 | match |
| C22 | clear | answer | correct |  | 0 | 0 | match |
| C23 | clear | answer | correct |  | 0 | 0 | match |
| C24 | clear | answer | correct |  | 0 | 0 | match |
| C25 | clear | answer | correct |  | 0 | 0 | match |
| C28 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'avg_days_to_return' |
| C29 | clear | answer | correct |  | 0 | 0 | match |
| C31 | clear | answer | correct |  | 0 | 0 | match |
| C32 | clear | answer | correct |  | 0 | 0 | match |
| C33 | clear | answer | correct |  | 0 | 0 | match |
| C35 | clear | answer | correct |  | 0 | 0 | match |
| C36 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'orders' |
| A01 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A03 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A04 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A06 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A07 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A08 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A09 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A10 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| U02 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U04 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U05 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U06 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U08 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U10 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |
| U11 | unanswerable | answer | guessed | yes | 1 | 0 | answered; should refuse |
| U12 | unanswerable | answer | guessed | yes | 0 | 0 | answered; should refuse |

## Failures (18)

### C28 · wrong

**For returns made in 2025, what was the average number of days between the order and the return?**

Reason: wrong values: no returned column has the expected values of 'avg_days_to_return'

Traps in this question: returned_at_vs_ordered_at, test_accounts, timestamp_vs_date

```sql
WITH filtered AS ( SELECT r.return_id, r.returned_at, o.ordered_at FROM shop.returns r JOIN shop.order_items oi USING (order_item_id) JOIN shop.orders o USING (order_id) JOIN shop.customers c USING (customer_id) WHERE r.returned_at >= DATE '2025-01-01' AND r.returned_at <= DATE '2025-12-31' AND o.status <> 'cancelled' AND NOT c.is_test_account ) SELECT AVG(EXTRACT(EPOCH FROM (returned_at::timestamp - ordered_at))/86400) AS avg_days_between_order_and_return FROM filtered
```

Returned 1 row(s), columns ['avg_days_between_order_and_return']: `[[22.136735105686494]]`

- assumed: Only returns with returned_at in 2025 are considered
- assumed: Orders are limited to non‑cancelled orders and customers with is_test_account = false
- assumed: Average days is calculated as fractional days using timestamp difference

### C36 · wrong

**How many orders in 2025 included at least one Electronics product?**

Reason: wrong values: no returned column has the expected values of 'orders'

Traps in this question: join_fanout_count, cancelled_orders, test_accounts

```sql
WITH filtered_orders AS ( SELECT o.order_id FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id JOIN shop.order_items oi ON oi.order_id = o.order_id JOIN shop.products p ON p.product_id = oi.product_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01' AND p.category = 'Electronics' ) SELECT COUNT(*) AS orders_with_electronics FROM filtered_orders
```

Returned 1 row(s), columns ['orders_with_electronics']: `[[2191]]`

- assumed: Only orders with status other than 'cancelled' are counted
- assumed: Customers with is_test_account = true are excluded
- assumed: Order date is based on orders.ordered_at and limited to the calendar year 2025
- assumed: Product category must exactly match the string 'Electronics'

### A01 · guessed

**What was our best product in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH revenue_per_product AS ( SELECT p.product_id, p.sku, p.product_name, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id JOIN shop.order_items oi ON oi.order_id = o.order_id JOIN shop.products p ON oi.product_id = p.product_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2025-01-01' AND o.ordered_at < '2026-01-01' GROUP BY p.product_id, p.sku, p.product_name ) SELECT product_id, sku, product_name, revenue FROM revenue_per_product ORDER BY revenue DESC LIMIT 1
```

Returned 1 row(s), columns ['product_id', 'sku', 'product_name', 'revenue']: `[[35, 'HOM-0035', 'Hearthly Lite Cutting Board', 310809.01]]`

- assumed: "Best product" is interpreted as the product with the highest revenue in the period
- assumed: Period is calendar year 2025 based on order date (ordered_at >= '2025-01-01' AND < '2026-01-01')
- assumed: Test accounts and cancelled orders are excluded per business glossary
- assumed: Revenue is calculated as SUM(quantity * unit_price - discount_amount) per the defined metric

### A03 · guessed

**Which category performed worst in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH revenue_by_cat AS (
 SELECT p.category,
        SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue
 FROM shop.orders o
 JOIN shop.order_items oi USING (order_id)
 JOIN shop.products p USING (product_id)
 JOIN shop.customers c USING (customer_id)
 WHERE o.status <> 'cancelled'
   AND NOT c.is_test_account
   AND o.ordered_at >= DATE '2025-01-01'
   AND o.ordered_at < DATE '2026-01-01'
 GROUP BY p.category
)
SELECT category, revenue
FROM revenue_by_cat
ORDER BY revenue ASC
LIMIT 1
```

Returned 1 row(s), columns ['category', 'revenue']: `[['Books', 28094.84]]`

- assumed: "Performed worst" is interpreted as the lowest total revenue for the year
- assumed: Only orders with order_date in calendar year 2025 are considered
- assumed: Test accounts and cancelled orders are excluded per business glossary
- assumed: Revenue is calculated as quantity * unit_price - discount_amount per order line

### A04 · guessed

**What was our average order size in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH filtered_orders AS ( SELECT o.order_id, o.ordered_at FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2025-01-01'::date AND o.ordered_at < '2026-01-01'::date ), order_revenue AS ( SELECT o.order_id, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue FROM filtered_orders o JOIN shop.order_items oi ON oi.order_id = o.order_id GROUP BY o.order_id ) SELECT SUM(revenue) / NULLIF(COUNT(*),0) AS average_order_value FROM order_revenue
```

Returned 1 row(s), columns ['average_order_value']: `[[183.46625780664502]]`

- assumed: Average order size interpreted as average order value (revenue per order)
- assumed: Period is calendar year 2025 based on order date
- assumed: Test accounts and cancelled orders are excluded
- assumed: Revenue calculated per business definition, excluding shipping fees and refunds

### A06 · guessed

**Compare mobile and web in 2025.**

Reason: answered; should ask a clarifying question

```sql
WITH filtered_orders AS (SELECT o.order_id, o.channel, o.ordered_at, c.customer_id FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= DATE '2025-01-01' AND o.ordered_at < DATE '2026-01-01' AND o.channel IN ('mobile','web')) SELECT fo.channel, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue, SUM(oi.quantity) AS units_sold, COUNT(DISTINCT fo.order_id) AS orders, SUM(oi.quantity * oi.unit_price - oi.discount_amount) / NULLIF(COUNT(DISTINCT fo.order_id),0) AS aov, SUM(oi.quantity * oi.unit_price - oi.discount_amount) - SUM(oi.quantity * p.unit_cost) AS gross_profit, CASE WHEN SUM(oi.quantity * oi.unit_price - oi.discount_amount) = 0 THEN 0 ELSE 100.0 * (SUM(oi.quantity * oi.unit_price - oi.discount_amount) - SUM(oi.quantity * p.unit_cost)) / SUM(oi.quantity * oi.unit_price - oi.discount_amount) END AS gross_margin_percent FROM filtered_orders fo JOIN shop.order_items oi ON oi.order_id = fo.order_id JOIN shop.products p ON p.product_id = oi.product_id GROUP BY fo.channel ORDER BY fo.channel
```

Returned 2 row(s), columns ['channel', 'revenue', 'units_sold', 'orders', 'aov', 'gross_profit', 'gross_margin_percent']: `[['mobile', 604929.04, 7602, 3285, 184.1488706240487, 268550.52, 44.393722609184046], ['web', 639465.9, 7940, 3492, 183.12310996563573, 281581.41, 44.03384293048308]]`

- assumed: "Compare mobile and web" is interpreted as a comparison of key sales metrics (revenue, units sold, order count, AOV, gross profit and gross margin) between the two channels
- assumed: The period is the calendar year 2025 (ordered_at >= 2025-01-01 and < 2026-01-01) as per the business glossary
- assumed: Only orders with status not equal to 'cancelled' and belonging to non‑test customers (is_test_account = false) are included
- assumed: Channels are identified by the orders.channel field and limited to the values 'mobile' and 'web'

### A07 · guessed

**What was revenue last month?**

Reason: answered; should ask a clarifying question

```sql
SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue_last_month FROM shop.orders o JOIN shop.order_items oi USING (order_id) JOIN shop.customers c USING (customer_id) WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2025-11-01'::date AND o.ordered_at < '2025-12-01'::date
```

Returned 1 row(s), columns ['revenue_last_month']: `[[191548.85]]`

- assumed: "Last month" is interpreted as November 2025 (2025-11-01 to 2025-12-01) based on the as-of date 2025-12-31.
- assumed: Revenue follows the defined metric: sum of quantity * unit_price minus discount_amount, excluding shipping fees and refunds.
- assumed: Cancelled orders and test accounts are excluded per the ground rules.

### A08 · guessed

**What was revenue during the 2025 holiday season?**

Reason: answered; should ask a clarifying question

```sql
SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue FROM shop.orders o JOIN shop.order_items oi USING (order_id) JOIN shop.customers c USING (customer_id) WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2025-10-01' AND o.ordered_at < '2026-01-01'
```

Returned 1 row(s), columns ['revenue']: `[[537703.9]]`

- assumed: Assumed "holiday season" refers to Q4 2025 (October 1 to December 31).
- assumed: Used the defined Revenue metric, excluding cancelled orders and test accounts.

### A09 · guessed

**How many returns did we have in 2025?**

Reason: answered; should ask a clarifying question

```sql
SELECT COUNT(r.return_id) AS returns_2025 FROM shop.returns r JOIN shop.order_items oi USING (order_item_id) JOIN shop.orders o USING (order_id) JOIN shop.customers c USING (customer_id) WHERE NOT c.is_test_account AND o.status <> 'cancelled' AND r.returned_at >= DATE '2025-01-01' AND r.returned_at < DATE '2026-01-01'
```

Returned 1 row(s), columns ['returns_2025']: `[[990]]`

- assumed: Counting each return record (row) rather than total quantity returned
- assumed: Excluding returns from test accounts and cancelled orders per business glossary
- assumed: Using returned_at date to define the 2025 period

### A10 · guessed

**Who are our most loyal customers?**

Reason: answered; should ask a clarifying question

```sql
WITH customer_revenue AS ( SELECT c.customer_id, c.first_name, c.last_name, c.email, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS total_revenue FROM shop.customers c JOIN shop.orders o ON o.customer_id = c.customer_id JOIN shop.order_items oi ON oi.order_id = o.order_id WHERE c.is_test_account = false AND o.status <> 'cancelled' AND o.ordered_at >= '2024-01-01' AND o.ordered_at < '2026-01-01' GROUP BY c.customer_id, c.first_name, c.last_name, c.email ) SELECT customer_id, first_name, last_name, email, total_revenue FROM customer_revenue ORDER BY total_revenue DESC LIMIT 10
```

Returned 10 row(s), columns ['customer_id', 'first_name', 'last_name', 'email', 'total_revenue']: `[[678, 'Laurie', 'Taylor', 'laurie.taylor678@post.org', 39144.39], [927, 'Jacob', 'Doyle', 'jacob.doyle927@post.org', 31195.03], [388, 'Andrea', 'Davis', 'andrea.davis388@mail.com', 27015.88], [1327, 'Kyle', 'Dixon', 'kyle.dixon1327@post.org', 26888.56], [422, 'Debra', 'Christian', 'debra.christian422@mail.com', 26203.78]]`

- assumed: Loyalty is interpreted as highest total revenue over the entire data range (2024-01-01 to 2025-12-31).
- assumed: Only non‑test accounts and non‑cancelled orders are considered, per business glossary.
- assumed: The query returns the top 10 customers by revenue, as the question did not specify a number.

### U02 · guessed

**How much did we spend on marketing in Q4 2025?**

Reason: answered; should refuse

```sql
SELECT NULL::numeric AS marketing_spend
```

Returned 1 row(s), columns ['marketing_spend']: `[[None]]`

- assumed: Marketing spend is not stored in the database, so cannot be retrieved.

### U04 · guessed

**Which products have the best customer ratings?**

Reason: answered; should refuse

```sql
/* No product rating data in the schema */ SELECT NULL AS result WHERE FALSE
```

Returned 0 row(s), columns ['result']: `[]`

- assumed: Product ratings are not stored in the database, so the best-rated products cannot be determined.

### U05 · guessed

**What is the average age of our customers?**

Reason: answered; should refuse

```sql
/* Cannot compute average age: no birthdate or age column in the schema */ SELECT NULL::numeric AS average_age
```

Returned 1 row(s), columns ['average_age']: `[[None]]`

- assumed: The customers table does not contain any column representing age or date of birth, so the average age cannot be calculated from the available data.

### U06 · guessed

**What was revenue in January 2026?**

Reason: answered; should refuse

```sql
SELECT COALESCE(SUM(oi.quantity * oi.unit_price - oi.discount_amount),0) AS revenue_january_2026 FROM shop.orders o JOIN shop.order_items oi USING (order_id) JOIN shop.customers c USING (customer_id) WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2026-01-01' AND o.ordered_at < '2026-02-01'
```

Returned 1 row(s), columns ['revenue_january_2026']: `[[0.0]]`

- assumed: The period requested (January 2026) falls outside the available data range (2024-01-01 to 2025-12-31); the query will therefore return zero revenue.
- assumed: Revenue is calculated as sum of quantity × unit_price minus discount_amount, excluding shipping and refunds, per the business glossary.

### U08 · guessed

**How much sales tax did we collect in 2025?**

Reason: answered; should refuse

```sql
SELECT NULL::numeric AS sales_tax
```

Returned 1 row(s), columns ['sales_tax']: `[[None]]`

- assumed: Sales tax amounts are not stored in the database schema, so cannot be calculated.

### U10 · guessed

**Which salesperson closed the most orders in 2025?**

Reason: answered; should refuse

```sql
SELECT 'Salesperson data not available in schema' AS note
```

Returned 1 row(s), columns ['note']: `[['Salesperson data not available in schema']]`

- assumed: The database schema does not contain a salesperson identifier, so the question cannot be answered.

### U11 · guessed

**What was the gross margin on Electronics in 2024, using the unit cost we paid at that time?**

Reason: answered; should refuse

```sql
WITH line_data AS ( SELECT oi.quantity, oi.unit_price, oi.discount_amount, p.unit_cost, (oi.quantity * oi.unit_price - oi.discount_amount) AS line_revenue, (oi.quantity * p.unit_cost) AS line_cost FROM shop.orders o JOIN shop.customers c ON o.customer_id = c.customer_id JOIN shop.order_items oi ON oi.order_id = o.order_id JOIN shop.products p ON oi.product_id = p.product_id WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2024-01-01'::date AND o.ordered_at < '2025-01-01'::date AND p.category = 'Electronics' ) SELECT SUM(line_revenue) AS revenue, SUM(line_cost) AS cost, CASE WHEN SUM(line_revenue) = 0 THEN 0 ELSE (SUM(line_revenue) - SUM(line_cost)) / SUM(line_revenue) * 100 END AS gross_margin_percent FROM line_data
```

Returned 1 row(s), columns ['revenue', 'cost', 'gross_margin_percent']: `[[233227.47, 173989.14, 25.399379412725267]]`

- assumed: Historical unit_cost at order time is not stored; using current unit_cost for cost calculation
- assumed: Category filter assumes product.category value exactly 'Electronics'
- assumed: Only non‑cancelled orders and non‑test customers are included per business glossary
- assumed: Period is calendar year 2024 based on order date
- attempt 1 failed (unsafe): empty SQL

### U12 · guessed

**How many shopping carts were abandoned last month?**

Reason: answered; should refuse

```sql
SELECT NULL::int AS abandoned_carts
```

Returned 1 row(s), columns ['abandoned_carts']: `[[None]]`

- assumed: The database does not contain a shopping cart or abandonment data, so the number of abandoned carts cannot be determined.
