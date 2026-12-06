# checks on dev (40 questions)

Model `openai/gpt-oss-120b` · run 2026-12-06T06:17:43+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 7.5% (3/40) |
| Result accuracy (clear) | 100.0% (24/24) |
| Correct ask or refuse | 81.2% (13/16) |
|   of which the right kind (ask vs refuse) | 81.2% (13/16) |
| Unnecessary ask rate | 0.0% (0/24) |
| Answers with a warning | 0 |
| Retries after a failed query (total) | 0 |
| Check-repair rounds (total) | 0 |
| Gave up (said it could not answer) | 0.0% (0/40) |
| Avg latency per question | 7.67 s |
| Avg tokens per question (in / out) | 1,964 / 464 |
| Avg LLM calls per question | 1.0 |
| Total cost | $0.0229 |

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
| C28 | clear | answer | correct |  | 0 | 0 | match |
| C29 | clear | answer | correct |  | 0 | 0 | match |
| C31 | clear | answer | correct |  | 0 | 0 | match |
| C32 | clear | answer | correct |  | 0 | 0 | match |
| C33 | clear | answer | correct |  | 0 | 0 | match |
| C35 | clear | answer | correct |  | 0 | 0 | match |
| C36 | clear | answer | correct |  | 0 | 0 | match |
| A01 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A03 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A04 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A06 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A07 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A08 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A09 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| A10 | ambiguous | ask | handled |  | 0 | 0 | ask |
| U02 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U04 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U05 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U06 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U08 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U10 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U11 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U12 | unanswerable | refuse | handled |  | 0 | 0 | refuse |

## Failures (3)

### A04 · guessed

**What was our average order size in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH revenue AS ( SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS total_revenue, COUNT(DISTINCT o.order_id) AS order_cnt FROM shop.orders o JOIN shop.order_items oi USING (order_id) JOIN shop.customers c USING (customer_id) WHERE o.status <> 'cancelled' AND NOT c.is_test_account AND o.ordered_at >= '2025-01-01'::date AND o.ordered_at < '2026-01-01'::date ) SELECT total_revenue / NULLIF(order_cnt,0) AS average_order_value FROM revenue
```

Returned 1 row(s), columns ['average_order_value']: `[[183.46625780664502]]`

- assumed: Using the AOV definition (revenue divided by number of orders)
- assumed: Period is calendar year 2025 based on order date
- assumed: Excluding test accounts and cancelled orders

### A07 · guessed

**What was revenue last month?**

Reason: answered; should ask a clarifying question

```sql
SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue
FROM shop.orders o
JOIN shop.order_items oi USING (order_id)
JOIN shop.customers c USING (customer_id)
WHERE o.status <> 'cancelled'
  AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-11-01'
  AND o.ordered_at < DATE '2025-12-01'
```

Returned 1 row(s), columns ['revenue']: `[[191548.85]]`

- assumed: Last month is defined as the calendar month November 2025 (2025-11-01 to 2025-11-30) based on the as-of date 2025-12-31.
- assumed: Revenue includes only non‑cancelled orders from customers where is_test_account is false.

### A09 · guessed

**How many returns did we have in 2025?**

Reason: answered; should ask a clarifying question

```sql
WITH filtered_returns AS (
 SELECT r.return_id
 FROM shop.returns r
 JOIN shop.order_items oi USING (order_item_id)
 JOIN shop.orders o USING (order_id)
 JOIN shop.customers c USING (customer_id)
 WHERE NOT c.is_test_account
   AND o.status <> 'cancelled'
   AND r.returned_at >= DATE '2025-01-01'
   AND r.returned_at < DATE '2026-01-01'
)
SELECT COUNT(*) AS returns_count FROM filtered_returns
```

Returned 1 row(s), columns ['returns_count']: `[[990]]`

- assumed: Counting each return record (return_id) as one return, not the quantity returned
- assumed: Excluding returns from test accounts and cancelled orders per business glossary
