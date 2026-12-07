"""Wiremit transfers API."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Path, Query
from fastapi.responses import JSONResponse
from psycopg import Connection
from psycopg_pool import ConnectionPool

from app import repository
from app.db import close_pool, get_conn, get_pool, open_pool
from app.errors import ApiError, register_error_handlers
from app.fees import calculate_fee
from app.schemas import CreateTransferRequest, TransferOut

VALID_STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}

# Ids are BIGINT in PostgreSQL; anything larger can never exist.
MAX_ID = 2**63 - 1
TransferId = Path(gt=0, le=MAX_ID)
CustomerId = Path(gt=0, le=MAX_ID)


@asynccontextmanager
async def lifespan(app: FastAPI):
    open_pool()
    yield
    close_pool()


app = FastAPI(title="Wiremit Transfers API", lifespan=lifespan)
register_error_handlers(app)


@app.get("/health")
def health(pool: ConnectionPool = Depends(get_pool)):
    # Uses the pool directly (not get_conn) so a database outage becomes a
    # 503 response here instead of an error before the function runs.
    try:
        with pool.connection() as conn:
            repository.ping(conn)
    except Exception:
        return JSONResponse(
            status_code=503, content={"status": "error", "detail": "database unreachable"}
        )
    return {"status": "ok"}


@app.post("/transfers", status_code=201, response_model=TransferOut)
def create_transfer(body: CreateTransferRequest, conn: Connection = Depends(get_conn)):
    if not repository.customer_exists(conn, body.customer_id):
        raise ApiError(400, "CUSTOMER_NOT_FOUND", "Customer not found")

    # Same message whether the recipient does not exist or belongs to someone
    # else, so a caller cannot probe other customers' recipient ids.
    if not repository.recipient_belongs_to_customer(conn, body.recipient_id, body.customer_id):
        raise ApiError(400, "RECIPIENT_NOT_FOUND", "Recipient not found for this customer")

    fee = calculate_fee(body.amount)
    total = body.amount + fee
    return repository.insert_transfer(
        conn, body.customer_id, body.recipient_id, body.amount, fee, total
    )


@app.get("/transfers/{transfer_id}", response_model=TransferOut)
def get_transfer(transfer_id: int = TransferId, conn: Connection = Depends(get_conn)):
    transfer = repository.get_transfer(conn, transfer_id)
    if transfer is None:
        raise ApiError(404, "TRANSFER_NOT_FOUND", f"Transfer {transfer_id} not found")
    return transfer


@app.patch("/transfers/{transfer_id}/cancel", response_model=TransferOut)
def cancel_transfer(transfer_id: int = TransferId, conn: Connection = Depends(get_conn)):
    cancelled = repository.cancel_transfer(conn, transfer_id)
    if cancelled is not None:
        return cancelled

    # Nothing was updated: either it does not exist, or it is not PENDING.
    existing = repository.get_transfer(conn, transfer_id)
    if existing is None:
        raise ApiError(404, "TRANSFER_NOT_FOUND", f"Transfer {transfer_id} not found")
    raise ApiError(
        409,
        "TRANSFER_NOT_CANCELLABLE",
        f"Only PENDING transfers can be cancelled; this transfer is {existing['status']}",
    )


@app.get("/customers/{customer_id}/transfers", response_model=list[TransferOut])
def list_customer_transfers(
    customer_id: int = CustomerId,
    status: str | None = Query(default=None),
    conn: Connection = Depends(get_conn),
):
    if status is not None:
        status = status.upper()  # ?status=pending works too
        if status not in VALID_STATUSES:
            raise ApiError(
                400,
                "INVALID_STATUS",
                f"status must be one of {', '.join(sorted(VALID_STATUSES))}",
            )

    if not repository.customer_exists(conn, customer_id):
        raise ApiError(404, "CUSTOMER_NOT_FOUND", f"Customer {customer_id} not found")

    return repository.list_customer_transfers(conn, customer_id, status)
