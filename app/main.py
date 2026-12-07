"""Wiremit transfers API."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool

from app import repository
from app.db import close_pool, get_pool, open_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    open_pool()
    yield
    close_pool()


app = FastAPI(title="Wiremit Transfers API", lifespan=lifespan)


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
