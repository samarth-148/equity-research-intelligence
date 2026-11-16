"""SQLAlchemy engine shared by every module."""
from pathlib import Path

from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import make_url

from config import settings



def build_url() -> URL:
    """DATABASE_URL (hosted Postgres) if set, otherwise assembled from the DB_* settings."""
    if settings.DATABASE_URL:
        url = make_url(settings.DATABASE_URL)
        return url.set(drivername="postgresql+psycopg2")  # accept postgres:// and postgresql:// forms
    return URL.create(
        "postgresql+psycopg2",
        username=settings.DB_USER,
        password=settings.DB_PASSWORD,  # URL.create escapes special characters safely
        host=settings.DB_HOST,
        port=int(settings.DB_PORT),
        database=settings.DB_NAME,
        query={"sslmode": settings.DB_SSLMODE},
    )


DATABASE_URL = build_url()

engine = create_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_recycle=300,
    executemany_mode="values_plus_batch",
    executemany_batch_page_size=1000,
    connect_args={
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 5,
    },
)
SCHEMA_FILE = settings.PROJECT_ROOT / "sql" / "schema.sql"


def init_schema(schema_file: Path = SCHEMA_FILE) -> None:
    """Apply sql/schema.sql (idempotent: every statement is IF NOT EXISTS)."""
    with engine.begin() as conn:
        conn.exec_driver_sql(schema_file.read_text(encoding="utf-8"))


def ping() -> bool:
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1")).scalar() == 1
