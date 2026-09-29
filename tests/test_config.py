import importlib


def _reload(monkeypatch, **env):
    for k in ("DATABASE_URL", "DB_SSLMODE"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import config.settings as settings
    importlib.reload(settings)
    import config.database as database
    return importlib.reload(database)


def test_url_from_parts_escapes_password_and_sets_sslmode(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "p@ss/w:rd")
    db = _reload(monkeypatch, DB_SSLMODE="require")
    url = db.build_url()
    assert url.password == "p@ss/w:rd" and url.query["sslmode"] == "require"
    assert url.drivername == "postgresql+psycopg2"


def test_database_url_takes_priority_and_accepts_postgres_scheme(monkeypatch):
    db = _reload(monkeypatch, DATABASE_URL="postgres://u:secret@ep-x.neon.tech/neondb?sslmode=require")
    url = db.build_url()
    assert url.host == "ep-x.neon.tech" and url.drivername == "postgresql+psycopg2"
    assert url.query["sslmode"] == "require"
    _reload(monkeypatch)  # restore module state for other tests
