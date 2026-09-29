"""Fallback share counts: fills financial_periods.shares_outstanding where the balance sheet had none."""
import logging

import yfinance as yf
from sqlalchemy import text

from config.database import engine
from src.common import configure_logging

logger = logging.getLogger(__name__)

FILL_SHARES = text("""
    UPDATE financial_periods SET shares_outstanding = :shares
    WHERE company_id = :company_id AND shares_outstanding IS NULL;
""")


def update_shares_outstanding() -> None:
    with engine.connect() as conn:
        companies = conn.execute(text("SELECT company_id, ticker FROM companies;")).fetchall()
    logger.info("Filling missing share counts for %d companies...", len(companies))

    for company_id, ticker in companies:
        try:
            shares = (yf.Ticker(ticker).info or {}).get("sharesOutstanding")
            if not shares:
                logger.warning("No share count available for %s", ticker)
                continue
            with engine.begin() as conn:
                conn.execute(FILL_SHARES, {"shares": int(shares), "company_id": company_id})
            logger.info("Filled %s with %s shares where missing.", ticker, f"{int(shares):,}")
        except Exception as e:
            logger.error("Error updating shares for %s: %s", ticker, e)


if __name__ == "__main__":
    configure_logging()
    update_shares_outstanding()
