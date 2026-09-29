"""Valuation ratios (market cap, P/E, P/B, EV/EBITDA) at each fiscal period end."""
import logging

from sqlalchemy import text

from config import settings
from config.database import engine
from src.common import configure_logging

logger = logging.getLogger(__name__)

# The price used must be the last close on/before period end AND recent enough to be meaningful.
VALUATION_QUERY = text("""
    WITH price_and_financials AS (
        SELECT fp.period_id, fp.shares_outstanding,
               inc.net_income, inc.ebitda,
               bs.total_equity, bs.total_debt, bs.cash_and_equivalents,
               (SELECT dp.close_price
                FROM daily_prices dp
                JOIN companies c ON c.ticker = dp.ticker
                WHERE c.company_id = fp.company_id
                  AND dp.trade_date <= fp.period_end_date
                  AND dp.trade_date >= fp.period_end_date - make_interval(days => :max_staleness_days)
                ORDER BY dp.trade_date DESC LIMIT 1) AS close_price
        FROM financial_periods fp
        LEFT JOIN income_statement inc ON fp.period_id = inc.period_id
        LEFT JOIN balance_sheet bs ON fp.period_id = bs.period_id
    )
    UPDATE financial_metrics fm
    SET market_cap = p.shares_outstanding * p.close_price,
        pe_ratio = CASE WHEN p.net_income > 0
                        THEN (p.shares_outstanding * p.close_price) / p.net_income END,
        pb_ratio = CASE WHEN p.total_equity > 0
                        THEN (p.shares_outstanding * p.close_price) / p.total_equity END,
        ev_ebitda = CASE WHEN p.ebitda > 0
                         THEN ((p.shares_outstanding * p.close_price)
                               + COALESCE(p.total_debt, 0) - COALESCE(p.cash_and_equivalents, 0)) / p.ebitda END
    FROM price_and_financials p
    WHERE fm.period_id = p.period_id
      AND p.shares_outstanding IS NOT NULL
      AND p.close_price IS NOT NULL;
""")


def compute_valuation_metrics() -> int:
    with engine.begin() as conn:
        result = conn.execute(VALUATION_QUERY, {"max_staleness_days": settings.VALUATION_MAX_PRICE_STALENESS_DAYS})
    logger.info("Valuation metrics updated for %d periods.", result.rowcount)
    return result.rowcount


if __name__ == "__main__":
    configure_logging()
    compute_valuation_metrics()
