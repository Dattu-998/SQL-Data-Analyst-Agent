# ambiguity on holdout (20 questions)

Model `openai/gpt-oss-120b` · run 2026-12-13T05:59:39+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 10.0% (2/20) |
| Result accuracy (clear) | 91.7% (11/12) |
| Correct ask or refuse | 87.5% (7/8) |
|   of which the right kind (ask vs refuse) | 87.5% (7/8) |
| Unnecessary ask rate | 0.0% (0/12) |
| Answers with a warning | 0 |
| Retries after a failed query (total) | 0 |
| Check-repair rounds (total) | 0 |
| Gave up (said it could not answer) | 0.0% (0/20) |
| Avg latency per question | 6.78 s |
| Avg tokens per question (in / out) | 2,162 / 464 |
| Avg LLM calls per question | 1.0 |
| Total cost | $0.0121 |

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
| C19 | clear | answer | wrong | yes | 0 | 0 | wrong values: no returned column has the expected values of 'orders' |
| C26 | clear | answer | correct |  | 0 | 0 | match |
| C27 | clear | answer | correct |  | 0 | 0 | match |
| C30 | clear | answer | correct |  | 0 | 0 | match |
| C34 | clear | answer | correct |  | 0 | 0 | match |
| A02 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A05 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A11 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A12 | ambiguous | answer | guessed | yes | 0 | 0 | answered; should ask a clarifying question |
| U01 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U03 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U07 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U09 | unanswerable | refuse | handled |  | 0 | 0 | refuse |

## Failures (2)

### C19 · wrong

**How many orders did business customers place in 2025?**

Reason: wrong values: no returned column has the expected values of 'orders'

Traps in this question: cancelled_orders, test_accounts

```sql
SELECT COUNT(*) AS order_count
FROM shop.orders o
JOIN shop.customers c ON o.customer_id = c.customer_id
WHERE NOT c.is_test_account
  AND c.segment = 'Business'
  AND o.status <> 'cancelled'
  AND o.ordered_at >= '2025-01-01'::timestamp
  AND o.ordered_at < '2026-01-01'::timestamp
```

Returned 1 row(s), columns ['order_count']: `[[0]]`

- assumed: Business customers are identified by customers.segment = 'Business'

### A12 · guessed

**Show revenue by region for 2025.**

Reason: answered; should ask a clarifying question

```sql
WITH revenue_by_country AS (
 SELECT c.country,
        SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue
 FROM shop.orders o
 JOIN shop.order_items oi USING (order_id)
 JOIN shop.customers c USING (customer_id)
 WHERE o.status <> 'cancelled'
   AND NOT c.is_test_account
   AND o.ordered_at >= DATE '2025-01-01'
   AND o.ordered_at < DATE '2026-01-01'
 GROUP BY c.country
)
SELECT c.country AS region, revenue
FROM revenue_by_country c
ORDER BY region
```

Returned 3 row(s), columns ['region', 'revenue']: `[['CA', 237240.47], ['GB', 207491.57], ['US', 1024098.82]]`

- assumed: "Region" is interpreted as the customer's country field in shop.customers
- assumed: Revenue uses the defined metric (quantity * unit_price - discount_amount) and excludes cancelled orders and test accounts
- assumed: The period is the calendar year 2025, based on order date
