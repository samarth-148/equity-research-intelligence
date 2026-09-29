"""Integration checks against the live Postgres database. Skipped automatically if it is unreachable."""
import pytest
from sqlalchemy import text

try:
    from config.database import engine
    with engine.connect() as _c:
        _c.execute(text("SELECT 1"))
    DB_UP = True
except Exception:
    DB_UP = False

pytestmark = pytest.mark.skipif(not DB_UP, reason="database not reachable")


def scalar(sql: str):
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar()


def test_no_nan_in_technicals():
    assert scalar("""SELECT count(*) FROM company_technical_indicators
                     WHERE daily_return='NaN' OR sma_20='NaN' OR sma_50='NaN' OR sma_200='NaN' OR ema_20='NaN'
                        OR ema_50='NaN' OR ema_200='NaN' OR rsi_14='NaN' OR macd='NaN' OR macd_signal='NaN'
                        OR volatility_30='NaN'""") == 0


def test_no_invalid_prices():
    assert scalar("SELECT count(*) FROM daily_prices WHERE close_price IS NULL OR close_price <= 0") == 0


def test_rsi_in_range():
    assert scalar("SELECT count(*) FROM company_technical_indicators WHERE rsi_14 < 0 OR rsi_14 > 100") == 0


def test_every_company_has_prices():
    assert scalar("""SELECT count(*) FROM companies c
                     WHERE NOT EXISTS (SELECT 1 FROM daily_prices d WHERE d.ticker = c.ticker)""") == 0


def test_capex_is_populated():
    # Regression: capex used to be written as 0 for every row because of a wrong yfinance label.
    assert scalar("SELECT count(*) FROM cash_flow WHERE capital_expenditures <> 0") > 0


def test_no_duplicate_periods():
    assert scalar("""SELECT count(*) FROM (SELECT 1 FROM financial_periods
                     GROUP BY company_id, fiscal_year, fiscal_quarter HAVING count(*) > 1) t""") == 0
