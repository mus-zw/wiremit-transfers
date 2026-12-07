# Wiremit Transfers Service

[![CI](https://github.com/mus-zw/wiremit-transfers/actions/workflows/ci.yml/badge.svg)](https://github.com/mus-zw/wiremit-transfers/actions/workflows/ci.yml)

A small transfers API: customers send USD to their saved recipients.
**Fee = 3% of the amount, minimum USD 2.00. The customer pays amount + fee. Amount must be USD 10 to 1,000.**

Python 3.12 · FastAPI · PostgreSQL 16 · psycopg 3 (plain SQL, no ORM) · pytest · Docker Compose · GitHub Actions

## 1. Overview

| Task | What | Status |
|---|---|---|
| 1 | Database: `schema.sql`, `seed.sql`, `queries.sql` | Done |
| 2 | Fix the colleague's fee function (`app/fees.py`) | Done |
| 3 | REST API + automated tests (50 tests) | Done |
| 4 | Docker Compose (api + db) and CI | Done |

```
schema.sql  seed.sql  queries.sql      database (single source of truth)
db/00-create-test-db.sql               creates the separate wiremit_test database
app/main.py         endpoints
app/repository.py   all SQL, parameterised
app/fees.py         fee calculation (Decimal)
app/schemas.py      request/response models (camelCase JSON)
app/errors.py       one error format + 422 -> 400 mapping
app/db.py           connection pool
app/config.py       settings from environment
tests/              pytest suite (runs against wiremit_test)
```

## 2. Quick start

Requires Docker (with Compose).

```bash
cp .env.example .env
docker compose up --build -d --wait
curl localhost:8000/health        # {"status":"ok"}
```

On first start Postgres runs `db/00-create-test-db.sql`, `schema.sql` and `seed.sql`.
**Init scripts only run on an empty volume**, so to reset to fresh seed data:

```bash
docker compose down -v && docker compose up --build -d --wait
```

Interactive API docs: <http://localhost:8000/docs>

Hosted API docs (Vercel): <https://wiremit-transfers.vercel.app/docs>. No database is attached to the hosted copy, so it
shows the API's endpoints and models, but `/health` reports 503 and the transfer endpoints don't work there. Run it
locally with Docker (above) for the full service.

## 3. API

| Endpoint | Success | Errors |
|---|---|---|
| `GET /health` | 200 `{"status":"ok"}` | 503 `{"status":"error","detail":"database unreachable"}` |
| `POST /transfers` | 201 transfer | 400 `VALIDATION_ERROR`, `CUSTOMER_NOT_FOUND`, `RECIPIENT_NOT_FOUND` |
| `GET /transfers/{id}` | 200 transfer | 400 invalid id, 404 `TRANSFER_NOT_FOUND` |
| `PATCH /transfers/{id}/cancel` | 200 transfer (`CANCELLED`) | 404 `TRANSFER_NOT_FOUND`, 409 `TRANSFER_NOT_CANCELLABLE` |
| `GET /customers/{id}/transfers?status=` | 200 list, newest first | 400 `INVALID_STATUS`, 404 `CUSTOMER_NOT_FOUND` |

Every error has the same shape:

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Request is invalid",
           "details": [{"field": "amount", "message": "Input should be greater than or equal to 10"}]}}
```

Create a transfer:

```bash
curl -s -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": "100.00"}'
# 201 {"id":14,"customerId":1,"recipientId":1,"amount":"100.00","fee":"3.00","total":"103.00",
#      "status":"PENDING","createdAt":"2026-12-07T20:29:57.258206Z"}
```

Invalid amount:

```bash
curl -s -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": "9.99"}'
# 400 {"error":{"code":"VALIDATION_ERROR", ... "field":"amount" ...}}
```

Cancel, then cancel again:

```bash
curl -s -X PATCH localhost:8000/transfers/14/cancel   # 200, status CANCELLED
curl -s -X PATCH localhost:8000/transfers/14/cancel   # 409 TRANSFER_NOT_CANCELLABLE
```

List a customer's transfers:

```bash
curl -s 'localhost:8000/customers/1/transfers?status=paid'
```

## 4. Running tests

Tests use a **separate database, `wiremit_test`**, never the seeded dev data. The schema is rebuilt from
`schema.sql` at the start of the run and every test starts from the same small fixture set.

In Docker (after `docker compose up`):

```bash
docker compose run --rm api pytest -v
```

Locally (Python 3.12, with the compose `db` running on port 5432):

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
TEST_DATABASE_URL=postgresql://wiremit:change-me@localhost:5432/wiremit_test pytest -v
```

CI (GitHub Actions) runs the suite against a `postgres:16` service on every push and pull request, then checks
that `docker build .` succeeds.

## 5. Running the queries

```bash
docker compose exec db psql -U wiremit -d wiremit -f /queries.sql
```

- **(a)** PENDING transfers older than 1 hour, with customer and recipient names, oldest first.
- **(b)** Total amount and fees per customer for the current calendar month (PAID only).
- **(c)** Customers who have never sent a transfer.

Seed dates are relative to `now()`, so the results look the same on any day: (a) returns 2 rows (a 10-minute-old
PENDING transfer is correctly excluded), (b) returns 3 customers and ignores last month's transfers,
(c) returns 2 customers.

## 6. Where I focused and why

I put most of the time into **backend API validation and automated tests**, then **Docker and CI**.
In a transfers service the core risk is getting money wrong: a wrong fee, a rounding error, or a transfer
to someone else's recipient. These are also my strongest areas, so I made sure every rule is enforced and
tested, and that the whole thing runs with one command.

## 7. Design decisions

- **Decimal from end to end.** The amount is parsed as `Decimal`, the fee is calculated in `Decimal`, it is
  stored as `NUMERIC(12,2)`, and it is returned as a string (`"3.00"`), so there is no float rounding anywhere.
- **NUMERIC, not FLOAT**, in the database for the same reason.
- **The database enforces the rules too**, not just the API:
  - a two-column foreign key `(recipient_id, customer_id) → recipients(id, customer_id)` makes it impossible to
    store a transfer to another customer's recipient;
  - `CHECK (total = amount + fee)`, `CHECK (amount BETWEEN 10 AND 1000)`, `CHECK (fee >= 2)`;
  - `CHECK` on the allowed statuses.
- **Plain SQL with `schema.sql` as the single source of truth.** Docker, the tests and CI all use the same file.
  All queries are parameterised (`%s`), so they are safe from SQL injection.
- **Atomic cancel.** `UPDATE ... WHERE id = %s AND status = 'PENDING' RETURNING ...` does the check and the change
  in one statement, so two concurrent cancels (or a cancel racing a payment) cannot both succeed.
- **The pool opens without waiting** (`open(wait=False)`, `connect_timeout=2`), so the API starts even when the
  database is down and `/health` can report the outage with a 503.
- **Relative seed dates**, so the reporting queries demo correctly on any day.

## 8. The fee bugs

Original:

```python
def calculate_fee(amount):
    fee = amount * 0.3
    if fee < 2:
        fee == 2
    return round(fee)
```

| # | Bug | Fix | Tests that prove it |
|---|---|---|---|
| 1 | Rate `0.3` is 30%, not 3% | `FEE_RATE = Decimal("0.03")` | 100.00 → 3.00, 1000.00 → 30.00 |
| 2 | `fee == 2` compares and throws the result away, so the minimum is never applied | `max(fee, MIN_FEE)` | 10.00 → 2.00, 50.00 → 2.00, 66.66 → 2.00 |
| 3 | `round(fee)` rounds to whole dollars, and on floats uses banker's rounding (half to even) | `quantize(Decimal("0.01"), ROUND_HALF_UP)` | 83.50 → 2.51 (2.505 rounds up; banker's/float gives 2.50), 66.84 → 2.01, 66.67 → 2.00 (we round, not ceil) |
| 4 | Money held as float (inexact) | `Decimal` throughout; floats converted via `Decimal(str(x))` | float 66.67 → 2.00; result is always a 2-dp `Decimal` |

It also now raises `ValueError` for amounts outside 10–1,000 and for NaN or infinity.
See `tests/test_fees.py`. The git history shows the original committed with failing tests, then the fix.

## 9. Assumptions

- The amount range 10–1,000 is **inclusive**.
- Amounts with **more than 2 decimal places are rejected** (`10.001` → 400), not rounded.
- The fee is **rounded half-up to the cent first, then the USD 2.00 minimum is applied**.
- **Unknown customer on create → 400** (it's a problem with the request body, as the brief says); unknown customer
  on the list endpoint → 404 (it's in the path).
- A missing recipient and another customer's recipient get the **same error message**, so a caller can't find out
  which recipient ids exist.
- **Money is returned as strings** (`"103.00"`) so it stays exact. The amount can be sent as a JSON number or string.
- **USD only.**
- Only **PENDING → CANCELLED** is exposed. PAID and FAILED would be set by a payment processor (not built).
- **Query (b) counts PAID only** (money that actually moved and fees actually earned), for the calendar month in the
  database time zone (UTC). A commented variant counts everything except FAILED/CANCELLED.
- The **status filter is case-insensitive** (`?status=paid` works).
- **No authentication.** In production `customerId` would come from the access token, not the request body.
- **No pagination** on the list endpoint.
- Customers and recipients come from the **seed data only** (no endpoints to create them).
- All timestamps are stored as `TIMESTAMPTZ` and **returned in UTC** (ISO-8601).

## 10. Not done / what I'd do next

- **Authentication**, taking the customer from the token.
- An **`Idempotency-Key` header** on `POST /transfers`, so a retried request can't create two transfers.
- **Migrations** (Alembic or similar) instead of a single `schema.sql`.
- **Pagination** for the list endpoint.
- A **payment-provider webhook** to move transfers to PAID or FAILED.
- A **status-history / audit table** recording every status change.
- **Storing the fee rate on each transfer**, so a future rate change doesn't make old transfers confusing.
- **Structured logging** and request ids, plus **rate limiting**.

## 11. Tools used

I used an AI coding assistant (Claude Code) to help write and review this code. I reviewed all of it and can
explain every line and every decision above.
