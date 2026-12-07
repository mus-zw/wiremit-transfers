from app.config import Settings


def test_missing_database_url_does_not_crash(monkeypatch):
    # e.g. a deployment where DATABASE_URL was never set
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert Settings(_env_file=None).database_url == ""
