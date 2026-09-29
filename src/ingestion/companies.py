"""Company master data (name / sector / industry) from yfinance."""
import logging

import yfinance as yf
from sqlalchemy import text

from config.database import engine
from src.common import configure_logging
from src.ingestion.tickers import get_tickers

logger = logging.getLogger(__name__)

UPSERT_COMPANY = text("""
    INSERT INTO companies (ticker, company_name, sector, industry, financial_currency)
    VALUES (:ticker, :company_name, :sector, :industry, :financial_currency)
    ON CONFLICT (ticker) DO UPDATE SET
        company_name = EXCLUDED.company_name,
        financial_currency = COALESCE(EXCLUDED.financial_currency, companies.financial_currency),
        -- a flaky yfinance response must not overwrite good metadata with 'Unknown'
        sector   = CASE WHEN EXCLUDED.sector   = 'Unknown' THEN companies.sector   ELSE EXCLUDED.sector   END,
        industry = CASE WHEN EXCLUDED.industry = 'Unknown' THEN companies.industry ELSE EXCLUDED.industry END;
""")


def fetch_ticker_info(ticker: str) -> dict:
    try:
        return yf.Ticker(ticker).info or {}
    except Exception as e:
        logger.error("Error fetching ticker info for %s: %s", ticker, e)
        return {}


def parse_company_data(ticker: str, raw_info: dict) -> dict:
    return {
        "ticker": ticker,
        "company_name": raw_info.get("longName") or raw_info.get("shortName") or ticker,
        "sector": raw_info.get("sector") or "Unknown",
        "industry": raw_info.get("industry") or "Unknown",
        # None (not INR) when unknown so a failed fetch never overwrites a stored currency
        "financial_currency": (raw_info.get("financialCurrency") or "").upper() or None,
    }


def save_to_db(records: list[dict]) -> None:
    if not records:
        logger.warning("No company records to save.")
        return
    with engine.begin() as conn:
        conn.execute(UPSERT_COMPANY, records)
    logger.info("Saved %d company records.", len(records))


def run_ingestion(tickers: list[str] | None = None) -> None:
    tickers = tickers or get_tickers()
    logger.info("Starting company ingestion for %d tickers...", len(tickers))
    records = []
    for idx, ticker in enumerate(tickers, start=1):
        records.append(parse_company_data(ticker, fetch_ticker_info(ticker)))
        if idx % 10 == 0 or idx == len(tickers):
            logger.info("Processed [%d/%d] tickers", idx, len(tickers))
    save_to_db(records)


if __name__ == "__main__":
    configure_logging()
    run_ingestion()
