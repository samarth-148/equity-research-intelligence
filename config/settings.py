"""Central settings loaded from environment variables / .env (never hard-code secrets)."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable {name}. Set it in .env (see README).")
    return value


# Hosted Postgres (Neon, Supabase, ...) provides one connection string; it wins over the individual DB_* parts.
DATABASE_URL = os.getenv("DATABASE_URL")

DB_USER = os.getenv("DB_USER", "equity_admin")
DB_PASSWORD = os.getenv("DB_PASSWORD") if DATABASE_URL else _require("DB_PASSWORD")
DB_SSLMODE = os.getenv("DB_SSLMODE", "prefer")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "equity_research")

# Data-pipeline knobs
PRICE_HISTORY_YEARS = int(os.getenv("PRICE_HISTORY_YEARS", "5"))
MIN_PRICE_ROWS_FOR_TECHNICALS = int(os.getenv("MIN_PRICE_ROWS_FOR_TECHNICALS", "30"))
VALUATION_MAX_PRICE_STALENESS_DAYS = int(os.getenv("VALUATION_MAX_PRICE_STALENESS_DAYS", "10"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
