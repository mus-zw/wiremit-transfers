"""All SQL lives here. Plain parameterised queries (%s), no ORM.

Each function takes an open connection and returns dicts (or None).
"""

from decimal import Decimal

from psycopg import Connection

TRANSFER_COLUMNS = "id, customer_id, recipient_id, amount, fee, total, status, created_at"


def ping(conn: Connection) -> None:
    conn.execute("SELECT 1")


def customer_exists(conn: Connection, customer_id: int) -> bool:
    row = conn.execute("SELECT 1 FROM customers WHERE id = %s", (customer_id,)).fetchone()
    return row is not None


def recipient_belongs_to_customer(conn: Connection, recipient_id: int, customer_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM recipients WHERE id = %s AND customer_id = %s",
        (recipient_id, customer_id),
    ).fetchone()
    return row is not None


def insert_transfer(
    conn: Connection,
    customer_id: int,
    recipient_id: int,
    amount: Decimal,
    fee: Decimal,
    total: Decimal,
) -> dict:
    return conn.execute(
        f"""
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
        VALUES (%s, %s, %s, %s, %s, 'PENDING')
        RETURNING {TRANSFER_COLUMNS}
        """,
        (customer_id, recipient_id, amount, fee, total),
    ).fetchone()


def get_transfer(conn: Connection, transfer_id: int) -> dict | None:
    return conn.execute(
        f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE id = %s", (transfer_id,)
    ).fetchone()


def cancel_transfer(conn: Connection, transfer_id: int) -> dict | None:
    """Cancel only if still PENDING. Returns the updated row, or None.

    Checking the status inside the UPDATE makes this atomic: if two requests
    race (or a payment marks it PAID at the same moment), only one can win.
    """
    return conn.execute(
        f"""
        UPDATE transfers SET status = 'CANCELLED'
        WHERE id = %s AND status = 'PENDING'
        RETURNING {TRANSFER_COLUMNS}
        """,
        (transfer_id,),
    ).fetchone()


def list_customer_transfers(conn: Connection, customer_id: int, status: str | None) -> list[dict]:
    """Newest first. id breaks ties when two rows share a created_at."""
    if status is None:
        return conn.execute(
            f"""
            SELECT {TRANSFER_COLUMNS} FROM transfers
            WHERE customer_id = %s
            ORDER BY created_at DESC, id DESC
            """,
            (customer_id,),
        ).fetchall()
    return conn.execute(
        f"""
        SELECT {TRANSFER_COLUMNS} FROM transfers
        WHERE customer_id = %s AND status = %s
        ORDER BY created_at DESC, id DESC
        """,
        (customer_id, status),
    ).fetchall()
