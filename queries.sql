-- Reporting queries. Run with:
--   docker compose exec db psql -U wiremit -d wiremit -f /queries.sql
-- All timestamps are TIMESTAMPTZ; "month" boundaries use the database time zone (UTC).


-- (a) PENDING transfers older than 1 hour, with customer and recipient names,
--     oldest first.
-- Assumption: "older than 1 hour" means created more than 1 hour before now().
--     The partial index transfers_pending_created_idx covers this filter.
SELECT t.id,
       c.full_name AS customer_name,
       r.full_name AS recipient_name,
       t.amount,
       t.fee,
       t.total,
       t.created_at
FROM transfers t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at ASC;


-- (b) Total amount and total fees per customer for the current calendar month.
-- Assumption: only PAID transfers count, because they are the money that
--     actually moved (realised volume) and the fees actually earned (revenue).
--     PENDING may still fail or be cancelled.
-- Half-open range [start of month, start of next month) so no row is counted twice.
SELECT c.id,
       c.full_name,
       SUM(t.amount) AS total_amount,
       SUM(t.fee)    AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status = 'PAID'
  AND t.created_at >= date_trunc('month', now())
  AND t.created_at <  date_trunc('month', now()) + interval '1 month'
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC, total_fees DESC;

-- Variant if PENDING should also count (exclude only FAILED and CANCELLED):
--   replace   WHERE t.status = 'PAID'
--   with      WHERE t.status NOT IN ('FAILED', 'CANCELLED')


-- (c) Customers who have never sent a transfer.
-- Assumption: a transfer in any status (even FAILED or CANCELLED) counts as
--     "sent", so these are customers with no transfer rows at all.
-- NOT EXISTS is clear and handles NULLs safely (unlike NOT IN).
SELECT c.id,
       c.full_name,
       c.email
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM transfers t WHERE t.customer_id = c.id
)
ORDER BY c.id;
