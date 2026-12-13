# checks on dev (40 questions)

Model `openai/gpt-oss-120b` · run 2026-12-13T05:43:31+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 7.5% (3/40) |
| Result accuracy (clear) | 100.0% (24/24) |
| Correct ask or refuse | 81.2% (13/16) |
|   of which the right kind (ask vs refuse) | 81.2% (13/16) |
| Unnecessary ask rate | 0.0% (0/24) |
| Answers with a warning | 1 |
| Retries after a failed query (total) | 0 |
| Check-repair rounds (total) | 1 |
| Gave up (said it could not answer) | 0.0% (0/40) |
| Avg latency per question | 9.87 s |
| Avg tokens per question (in / out) | 2,119 / 501 |
| Avg LLM calls per question | 1.02 |
| Total cost | $0.0247 |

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
| C36 | clear | answer | correct |  | 0 | 1 | match |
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
SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount) / COUNT(DISTINCT o.order_id) AS average_order_value
FROM shop.orders o
JOIN shop.order_items oi ON o.order_id = oi.order_id
JOIN shop.customers c ON o.customer_id = c.customer_id
WHERE o.status <> 'cancelled'
  AND NOT c.is_test_account
  AND o.ordered_at >= DATE '2025-01-01'
  AND o.ordered_at < DATE '2026-01-01'
```

Returned 1 row(s), columns ['average_order_value']: `[[183.46625780664502]]`

- assumed: "Average order size" is interpreted as average order value (revenue per order) as defined in the business glossary.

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

- assumed: "last month" is interpreted as the calendar month November 2025 (2025-11-01 to 2025-11-30) based on the as-of date 2025-12-31.

### A09 · guessed

**How many returns did we have in 2025?**

Reason: answered; should ask a clarifying question

```sql
SELECT COUNT(r.return_id) AS returns_count
FROM shop.returns r
JOIN shop.order_items oi ON r.order_item_id = oi.order_item_id
JOIN shop.orders o ON oi.order_id = o.order_id
JOIN shop.customers c ON o.customer_id = c.customer_id
WHERE r.returned_at >= DATE '2025-01-01'
  AND r.returned_at < DATE '2026-01-01'
  AND NOT c.is_test_account
  AND o.status <> 'cancelled'
```

Returned 1 row(s), columns ['returns_count']: `[[990]]`

- assumed: Counting each return record (row) as one return
- assumed: Using returns.returned_at to define the 2025 period
- assumed: Excluding test accounts and cancelled orders from the count
