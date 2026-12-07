"""All SQL lives here. Plain parameterised queries (%s), no ORM.

Each function takes an open connection and returns dicts (or None).
"""

from psycopg import Connection


def ping(conn: Connection) -> None:
    conn.execute("SELECT 1")
