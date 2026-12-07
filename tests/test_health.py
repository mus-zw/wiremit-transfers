from psycopg_pool import ConnectionPool

from app.db import get_pool
from app.main import app


def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_database_outage(client):
    # A pool pointing at a port where nothing listens.
    broken = ConnectionPool(
        "postgresql://nobody:nothing@127.0.0.1:1/nowhere",
        kwargs={"connect_timeout": 1},
        timeout=1,
        open=False,
    )
    broken.open(wait=False)
    app.dependency_overrides[get_pool] = lambda: broken
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()
        broken.close()

    assert response.status_code == 503
    assert response.json() == {"status": "error", "detail": "database unreachable"}
