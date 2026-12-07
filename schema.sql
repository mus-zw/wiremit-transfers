-- Wiremit transfers schema (PostgreSQL 16).
-- This file is the single source of truth for the database structure:
-- Docker applies it to the dev database and the tests apply it to wiremit_test.

CREATE TABLE customers (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Name must not be empty or whitespace only.
    full_name   TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    -- One account per email address.
    email       TEXT NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE recipients (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Every recipient is saved by exactly one customer; RESTRICT stops us
    -- deleting a customer who still has recipients.
    customer_id  BIGINT NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    -- Name must not be empty or whitespace only.
    full_name    TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    phone        TEXT,
    -- ISO 3166-1 alpha-2 country code, e.g. 'ZW'.
    country      CHAR(2) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- (id, customer_id) is unique so transfers can reference the pair.
    UNIQUE (id, customer_id)
);

CREATE TABLE transfers (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    recipient_id  BIGINT NOT NULL,
    -- Money is NUMERIC (exact), never FLOAT. Business limits: USD 10 to 1,000.
    amount        NUMERIC(12, 2) NOT NULL CHECK (amount BETWEEN 10 AND 1000),
    -- 3% of amount with a USD 2.00 minimum, so a fee is never below 2.
    fee           NUMERIC(12, 2) NOT NULL CHECK (fee >= 2),
    total         NUMERIC(12, 2) NOT NULL,
    -- Only these four statuses are valid.
    status        TEXT NOT NULL DEFAULT 'PENDING'
                  CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- The customer pays amount + fee; the database refuses any other total.
    CONSTRAINT transfers_total_chk CHECK (total = amount + fee),
    -- The recipient must belong to the same customer who sends the transfer.
    -- Enforced by the database, not just by the API.
    CONSTRAINT transfers_recipient_owner_fk FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id)
);

-- Serves "list a customer's transfers, newest first".
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);

-- Small index covering only PENDING rows, for "stuck pending" checks (query a).
CREATE INDEX transfers_pending_created_idx ON transfers (created_at) WHERE status = 'PENDING';
