"""Database connection pool.

The pool is opened with wait=False, so the app starts even when PostgreSQL is
down. Requests then fail fast (instead of the whole app refusing to start),
which lets /health report the outage with a 503.
"""

from fastapi import Depends
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings

pool = ConnectionPool(
    conninfo=settings.database_url,
    min_size=1,
    max_size=10,
    # row_factory: rows come back as dicts, e.g. {"id": 1, "status": "PENDING"}.
    # connect_timeout: a dead database fails fast instead of hanging requests.
    # TimeZone=UTC: timestamps come back in UTC (ISO-8601 ending +00:00).
    kwargs={
        "row_factory": dict_row,
        "connect_timeout": 2,
        "options": "-c TimeZone=UTC",
    },
    timeout=3,  # seconds to wait for a free connection before raising
    open=False,
)


def open_pool() -> None:
    # wait=False: do not block startup waiting for the database.
    pool.open(wait=False)


def close_pool() -> None:
    pool.close()


def get_pool() -> ConnectionPool:
    """FastAPI dependency returning the pool (tests can override it)."""
    return pool


def get_conn(pool: ConnectionPool = Depends(get_pool)):
    """FastAPI dependency: borrow a connection for one request.

    The `with` block commits on success and rolls back on an exception,
    then returns the connection to the pool.
    """
    with pool.connection() as conn:
        yield conn
