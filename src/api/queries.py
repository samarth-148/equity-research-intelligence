"""Read-only database access shared by the REST API and the Streamlit dashboard."""
from decimal import Decimal

import pandas as pd
from sqlalchemy import text

from config.database import engine

SORT_COLUMNS = {
    "overall": "overall_score", "profitability": "profitability_score", "growth": "growth_score",
    "financial_health": "financial_health_score", "valuation": "valuation_score", "momentum": "momentum_score",
    "ticker": "ticker",
}

LATEST_SCORES_CTE = """
    WITH latest AS (
        SELECT DISTINCT ON (company_id) * FROM company_scores ORDER BY company_id, score_date DESC
    )
"""


def _floatify(df: pd.DataFrame) -> pd.DataFrame:
    """Postgres NUMERIC arrives as decimal.Decimal objects; convert those columns to float64."""
    for col in df.columns:
        if df[col].dtype == object:
            non_null = df[col].dropna()
            if len(non_null) and non_null.map(lambda v: isinstance(v, Decimal)).all():
                df[col] = df[col].astype(float)
    return df


def _read(sql: str, **params) -> pd.DataFrame:
    with engine.connect() as conn:
        return _floatify(pd.read_sql(text(sql), conn, params=params))


def list_sectors() -> list[str]:
    return _read("SELECT DISTINCT sector FROM companies ORDER BY 1")["sector"].tolist()


def screener(sector: str | None = None, min_overall: float | None = None, sort_by: str = "overall",
             descending: bool = True, limit: int = 200) -> pd.DataFrame:
    """Latest scores for every company, optionally filtered. `sort_by` is whitelisted (never interpolated raw)."""
    column = SORT_COLUMNS.get(sort_by, "overall_score")
    order = "DESC" if descending else "ASC"
    return _read(f"""
        {LATEST_SCORES_CTE}
        SELECT c.ticker, c.company_name, c.sector, c.industry, s.score_date, s.overall_score,
               s.profitability_score, s.growth_score, s.financial_health_score, s.valuation_score,
               s.momentum_score, s.pillars_available, s.piotroski_f, s.risk_flags
        FROM latest s JOIN companies c USING (company_id)
        WHERE (CAST(:sector AS TEXT) IS NULL OR c.sector = :sector)
          AND (CAST(:min_overall AS NUMERIC) IS NULL OR s.overall_score >= :min_overall)
        ORDER BY {column} {order} NULLS LAST, c.ticker
        LIMIT :limit""", sector=sector, min_overall=min_overall, limit=limit)


def get_company(ticker: str) -> dict | None:
    df = _read("SELECT company_id, ticker, company_name, sector, industry FROM companies WHERE ticker = :t", t=ticker)
    return None if df.empty else df.iloc[0].to_dict()


def score_history(ticker: str) -> pd.DataFrame:
    return _read("""
        SELECT s.score_date, s.overall_score, s.profitability_score, s.growth_score, s.financial_health_score,
               s.valuation_score, s.momentum_score
        FROM company_scores s JOIN companies c USING (company_id)
        WHERE c.ticker = :t ORDER BY s.score_date""", t=ticker)


def financial_history(ticker: str) -> pd.DataFrame:
    """Annual statements + ratios, oldest first."""
    return _read("""
        SELECT p.fiscal_year, p.period_end_date, i.revenue, i.ebitda, i.net_income, cf.operating_cash_flow,
               cf.free_cash_flow, b.total_debt, b.total_equity, m.gross_margin, m.operating_margin, m.net_margin,
               m.roe, m.roa, m.debt_to_equity, m.interest_coverage, m.revenue_growth_yoy, m.net_income_growth_yoy,
               m.pe_ratio, m.pb_ratio, m.ev_ebitda
        FROM financial_periods p JOIN companies c USING (company_id)
        LEFT JOIN income_statement i ON i.period_id = p.period_id
        LEFT JOIN balance_sheet b ON b.period_id = p.period_id
        LEFT JOIN cash_flow cf ON cf.period_id = p.period_id
        LEFT JOIN financial_metrics m ON m.period_id = p.period_id
        WHERE c.ticker = :t ORDER BY p.fiscal_year""", t=ticker)


def price_history(ticker: str, days: int = 365) -> pd.DataFrame:
    return _read("""
        SELECT d.trade_date, d.open_price, d.high_price, d.low_price, d.close_price, d.volume,
               t.sma_50, t.sma_200, t.rsi_14
        FROM daily_prices d
        LEFT JOIN company_technical_indicators t ON t.ticker = d.ticker AND t.trade_date = d.trade_date
        WHERE d.ticker = :t AND d.trade_date >= CURRENT_DATE - make_interval(days => :days)
        ORDER BY d.trade_date""", t=ticker, days=days)


def peers(ticker: str, limit: int = 10) -> pd.DataFrame:
    """Same-sector companies ranked by overall score."""
    return _read(f"""
        {LATEST_SCORES_CTE}
        SELECT c.ticker, c.company_name, s.overall_score, s.profitability_score, s.growth_score,
               s.financial_health_score, s.valuation_score, s.momentum_score
        FROM latest s JOIN companies c USING (company_id)
        WHERE c.sector = (SELECT sector FROM companies WHERE ticker = :t)
        ORDER BY s.overall_score DESC NULLS LAST LIMIT :limit""", t=ticker, limit=limit)


def snapshot_all() -> pd.DataFrame:
    """Every company's latest snapshot + latest scores, one row per company (the screener/compare backbone)."""
    return _read(f"""
        {LATEST_SCORES_CTE}
        SELECT c.ticker, c.company_name, c.sector, c.industry, n.*,
               s.overall_score, s.profitability_score, s.growth_score, s.financial_health_score,
               s.valuation_score, s.momentum_score, s.pillars_available
        FROM company_snapshot n
        JOIN companies c USING (company_id)
        LEFT JOIN latest s USING (company_id)
        ORDER BY c.company_name""").drop(columns=["risk_flags"], errors="ignore").merge(
        _read("""SELECT c.ticker, n.risk_flags FROM company_snapshot n JOIN companies c USING (company_id)"""),
        on="ticker", how="left")


def statements(ticker: str) -> dict[str, pd.DataFrame]:
    """Full income statement, balance sheet and cash flow per fiscal year (oldest first)."""
    base = "FROM financial_periods p JOIN companies c USING (company_id) {joins} WHERE c.ticker = :t ORDER BY p.fiscal_year"
    return {
        "income": _read("SELECT p.fiscal_year, i.revenue, i.cost_of_good_sold, i.gross_profit, i.operating_expenses, "
                        "i.ebitda, i.ebit, i.interest_expense, i.tax_expense, i.net_income "
                        + base.format(joins="LEFT JOIN income_statement i ON i.period_id = p.period_id"), t=ticker),
        "balance": _read("SELECT p.fiscal_year, b.total_assets, b.current_assets, b.cash_and_equivalents, "
                         "b.total_liabilities, b.current_liabilities, b.total_debt, b.total_equity "
                         + base.format(joins="LEFT JOIN balance_sheet b ON b.period_id = p.period_id"), t=ticker),
        "cashflow": _read("SELECT p.fiscal_year, f.operating_cash_flow, f.capital_expenditures, f.free_cash_flow, "
                          "f.investing_cash_flow, f.financing_cash_flow "
                          + base.format(joins="LEFT JOIN cash_flow f ON f.period_id = p.period_id"), t=ticker),
    }


def latest_price_date():
    """Most recent trading day present in daily_prices (what 'data as of' should show)."""
    return _read("SELECT MAX(trade_date) AS d FROM daily_prices")["d"].iloc[0]


def industries(sector: str | None = None) -> list[str]:
    df = _read("SELECT DISTINCT industry FROM companies WHERE industry IS NOT NULL AND industry <> 'Unknown' "
               "AND (CAST(:s AS TEXT) IS NULL OR sector = :s) ORDER BY 1", s=sector)
    return df["industry"].tolist()
