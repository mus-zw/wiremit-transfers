"""Test setup.

Tests run against a separate database (TEST_DATABASE_URL, e.g. wiremit_test),
never the seeded dev database. The schema is rebuilt once per test session
from schema.sql, and every test starts from the same small set of rows.
"""

import os
from pathlib import Path

import psycopg
import pytest

TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]

# Point the app at the test database *before* importing it.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "schema.sql"


@pytest.fixture(scope="session", autouse=True)
def create_schema():
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.execute(SCHEMA_FILE.read_text())


@pytest.fixture(autouse=True)
def fixture_data(create_schema):
    """Known rows for every test (ids restart at 1 each time).

    customer 1 owns recipient 1; customer 2 owns recipient 2;
    customer 3 exists but has no recipients or transfers.
    """
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE transfers, recipients, customers RESTART IDENTITY CASCADE")
        conn.execute(
            """
            INSERT INTO customers (full_name, email) VALUES
                ('Test Customer One',   'one@example.com'),
                ('Test Customer Two',   'two@example.com'),
                ('Test Customer Three', 'three@example.com')
            """
        )
        conn.execute(
            """
            INSERT INTO recipients (customer_id, full_name, country) VALUES
                (1, 'Recipient Of One', 'ZW'),
                (2, 'Recipient Of Two', 'ZW')
            """
        )


@pytest.fixture(scope="session")
def client():
    # The `with` block runs the app's startup/shutdown (opens and closes the
    # pool). Session scope because a closed psycopg pool cannot be reopened.
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    """A direct connection, for arranging data the API cannot create (e.g. PAID)."""
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        yield conn
