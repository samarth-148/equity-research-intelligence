"""Annual (FY) income statement, balance sheet and cash flow ingestion from yfinance."""
import logging

import pandas as pd
import yfinance as yf
from sqlalchemy import text

from config.database import engine
from src.common import clean_val, configure_logging
from src.ingestion.fx import fx_series, rate_on
from src.ingestion.tickers import get_tickers

logger = logging.getLogger(__name__)


# -------------------------------------------------------------
# Parsers (pure functions: DataFrame column -> dict)
# -------------------------------------------------------------
def get_val(df: pd.DataFrame, possible_keys: list[str], date_col) -> float | None:
    """First non-null value among yfinance row labels, in priority order."""
    if df is None or df.empty or date_col not in df.columns:
        return None
    for key in possible_keys:
        if key in df.index:
            val = df.loc[key, date_col]
            if pd.notna(val):
                return float(val)
    return None


def parse_income_statement(df: pd.DataFrame, date_col) -> dict:
    revenue = get_val(df, ["Total Revenue", "Operating Revenue"], date_col)
    cogs = get_val(df, ["Cost Of Revenue", "Reconciled Cost Of Revenue"], date_col)
    gross_profit = get_val(df, ["Gross Profit"], date_col)
    if gross_profit is None and revenue is not None and cogs is not None:
        gross_profit = revenue - cogs
    return {
        "revenue": revenue,
        "cost_of_good_sold": cogs,
        "gross_profit": gross_profit,
        "operating_expenses": get_val(df, ["Operating Expense", "Total Expenses"], date_col),
        "ebitda": get_val(df, ["EBITDA", "Normalized EBITDA"], date_col),
        "ebit": get_val(df, ["EBIT", "Operating Income"], date_col),
        "interest_expense": get_val(df, ["Interest Expense", "Interest Expense Non Operating"], date_col),
        "tax_expense": get_val(df, ["Tax Provision"], date_col),
        "net_income": get_val(df, ["Net Income", "Net Income Common Stockholders"], date_col),
    }


def parse_balance_sheet(df: pd.DataFrame, date_col) -> dict:
    return {
        "total_assets": get_val(df, ["Total Assets"], date_col),
        "current_assets": get_val(df, ["Current Assets"], date_col),
        "cash_and_equivalents": get_val(
            df, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"], date_col),
        # No fallback to Total Debt: debt is only a subset of liabilities, so it would be mislabelled.
        "total_liabilities": get_val(df, ["Total Liabilities Net Minority Interest"], date_col),
        "current_liabilities": get_val(df, ["Current Liabilities"], date_col),
        "total_debt": get_val(df, ["Total Debt"], date_col),
        "total_equity": get_val(df, ["Stockholders Equity", "Total Equity Gross Minority Interest"], date_col),
    }


def parse_shares(df_bs: pd.DataFrame, date_col) -> int | None:
    """Period-specific share count (avoids applying today's share count to historical periods)."""
    val = get_val(df_bs, ["Ordinary Shares Number", "Share Issued"], date_col)
    return int(val) if val else None


def parse_cash_flow(df: pd.DataFrame, date_col) -> dict:
    ocf = get_val(df, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], date_col)
    # yfinance label is singular "Capital Expenditure" and is reported as a negative outflow.
    capex = get_val(df, ["Capital Expenditure", "Purchase Of PPE"], date_col)
    fcf = get_val(df, ["Free Cash Flow"], date_col)
    if fcf is None and ocf is not None and capex is not None:
        fcf = ocf - abs(capex)
    return {
        "operating_cash_flow": ocf,
        "capital_expenditures": capex,
        "free_cash_flow": fcf,
        "financing_cash_flow": get_val(df, ["Financing Cash Flow"], date_col),
        "investing_cash_flow": get_val(df, ["Investing Cash Flow"], date_col),
    }


# -------------------------------------------------------------
# Load
# -------------------------------------------------------------
UPSERT_PERIOD = text("""
    INSERT INTO financial_periods (company_id, fiscal_year, fiscal_quarter, period_end_date, shares_outstanding)
    VALUES (:company_id, :fiscal_year, 'FY', :period_end_date, :shares_outstanding)
    ON CONFLICT (company_id, fiscal_year, fiscal_quarter) DO UPDATE SET
        period_end_date = EXCLUDED.period_end_date,
        shares_outstanding = COALESCE(EXCLUDED.shares_outstanding, financial_periods.shares_outstanding)
    RETURNING period_id;
""")

UPSERT_INCOME = text("""
    INSERT INTO income_statement (period_id, revenue, cost_of_good_sold, gross_profit, operating_expenses,
                                  ebitda, ebit, interest_expense, tax_expense, net_income)
    VALUES (:period_id, :revenue, :cost_of_good_sold, :gross_profit, :operating_expenses,
            :ebitda, :ebit, :interest_expense, :tax_expense, :net_income)
    ON CONFLICT (period_id) DO UPDATE SET
        revenue = EXCLUDED.revenue, cost_of_good_sold = EXCLUDED.cost_of_good_sold,
        gross_profit = EXCLUDED.gross_profit, operating_expenses = EXCLUDED.operating_expenses,
        ebitda = EXCLUDED.ebitda, ebit = EXCLUDED.ebit, interest_expense = EXCLUDED.interest_expense,
        tax_expense = EXCLUDED.tax_expense, net_income = EXCLUDED.net_income;
""")

UPSERT_BALANCE = text("""
    INSERT INTO balance_sheet (period_id, total_assets, current_assets, cash_and_equivalents,
                               total_liabilities, current_liabilities, total_debt, total_equity)
    VALUES (:period_id, :total_assets, :current_assets, :cash_and_equivalents,
            :total_liabilities, :current_liabilities, :total_debt, :total_equity)
    ON CONFLICT (period_id) DO UPDATE SET
        total_assets = EXCLUDED.total_assets, current_assets = EXCLUDED.current_assets,
        cash_and_equivalents = EXCLUDED.cash_and_equivalents, total_liabilities = EXCLUDED.total_liabilities,
        current_liabilities = EXCLUDED.current_liabilities, total_debt = EXCLUDED.total_debt,
        total_equity = EXCLUDED.total_equity;
""")

UPSERT_CASH_FLOW = text("""
    INSERT INTO cash_flow (period_id, operating_cash_flow, capital_expenditures, free_cash_flow,
                           financing_cash_flow, investing_cash_flow)
    VALUES (:period_id, :operating_cash_flow, :capital_expenditures, :free_cash_flow,
            :financing_cash_flow, :investing_cash_flow)
    ON CONFLICT (period_id) DO UPDATE SET
        operating_cash_flow = EXCLUDED.operating_cash_flow, capital_expenditures = EXCLUDED.capital_expenditures,
        free_cash_flow = EXCLUDED.free_cash_flow, financing_cash_flow = EXCLUDED.financing_cash_flow,
        investing_cash_flow = EXCLUDED.investing_cash_flow;
""")


def get_company_id_map() -> dict[str, int]:
    with engine.connect() as conn:
        return {row.ticker: row.company_id for row in conn.execute(text("SELECT ticker, company_id FROM companies;"))}


def purge_empty_periods() -> int:
    """Remove fiscal periods that hold no income-statement data at all (cascades to their empty child rows)."""
    with engine.begin() as conn:
        res = conn.execute(text("""
            DELETE FROM financial_periods p WHERE NOT EXISTS (
                SELECT 1 FROM income_statement i WHERE i.period_id = p.period_id
                  AND (i.revenue IS NOT NULL OR i.net_income IS NOT NULL))"""))
    if res.rowcount:
        logger.info("Purged %d empty fiscal periods.", res.rowcount)
    return res.rowcount


def get_currency_map() -> dict[str, str]:
    with engine.connect() as conn:
        return {r.ticker: (r.financial_currency or "INR") for r in
                conn.execute(text("SELECT ticker, financial_currency FROM companies;"))}


def to_inr(values: dict, rate: float) -> dict:
    """Convert every monetary amount in a parsed statement dict to INR."""
    return {k: (None if v is None else v * rate) for k, v in values.items()}


def resolve_statement_currency(declared: str, statement_net_income: float | None, eps: float | None,
                               shares: float | None, fx_rate: float | None) -> str:
    """Decide which currency the statements are REALLY in. Yahoo's `financialCurrency` label is unreliable
    (HCLTech is labelled USD but reports INR), so it is verified against EPS x shares, which is in INR.

    Returns 'INR' (no conversion) or `declared` (convert). Raises if neither reconciles, so bad data is never stored."""
    if declared == "INR":
        return "INR"
    if not (statement_net_income and eps and shares and fx_rate):
        raise ValueError(f"Cannot verify {declared} statement currency (missing net income / EPS / shares / FX)")
    expected_inr = eps * shares
    if 0.5 <= statement_net_income / expected_inr <= 2:
        return "INR"
    if 0.5 <= statement_net_income * fx_rate / expected_inr <= 2:
        return declared
    raise ValueError(f"Statements do not reconcile with EPS in INR or {declared}; skipping to avoid bad data")


def ingest_ticker(company_id: int, ticker: str, currency: str = "INR") -> int:
    """Fetch and upsert all annual periods for one ticker in a single transaction. Returns periods written.
    Statements reported in a foreign currency are converted to INR at the period-end rate."""
    stock = yf.Ticker(ticker)
    df_inc, df_bs, df_cf = stock.financials, stock.balance_sheet, stock.cashflow
    if df_inc is None or df_inc.empty:
        logger.info("No income statement data for %s", ticker)
        return 0

    fx = None
    if currency != "INR":
        dates = [pd.to_datetime(c).date() for c in df_inc.columns]
        fx = fx_series(currency, min(dates), max(dates))
        info = stock.info or {}
        latest_ni = get_val(df_inc, ["Net Income", "Net Income Common Stockholders"], df_inc.columns[0])
        actual = resolve_statement_currency(currency, latest_ni, info.get("trailingEps"),
                                            info.get("sharesOutstanding"), rate_on(fx, max(dates)))
        if actual == "INR":
            logger.info("%s is labelled %s but its statements are already in INR: no conversion", ticker, currency)
            fx = None
        else:
            logger.info("%s reports in %s: converting statements to INR", ticker, currency)

    with engine.begin() as conn:
        for date_col in df_inc.columns:
            period_end = pd.to_datetime(date_col).date()
            income = parse_income_statement(df_inc, date_col)
            if income["revenue"] is None and income["net_income"] is None:
                continue  # yfinance pads the oldest year with an empty column; do not store phantom periods
            rate = rate_on(fx, period_end) if fx is not None else 1.0
            period_id = conn.execute(UPSERT_PERIOD, {
                "company_id": company_id,
                "fiscal_year": period_end.year,
                "period_end_date": period_end,
                "shares_outstanding": parse_shares(df_bs, date_col),
            }).scalar()

            def params(d):
                return {"period_id": period_id, **{k: clean_val(v) for k, v in to_inr(d, rate).items()}}

            conn.execute(UPSERT_INCOME, params(income))
            if df_bs is not None and date_col in df_bs.columns:
                conn.execute(UPSERT_BALANCE, params(parse_balance_sheet(df_bs, date_col)))
            if df_cf is not None and date_col in df_cf.columns:
                conn.execute(UPSERT_CASH_FLOW, params(parse_cash_flow(df_cf, date_col)))
    return len(df_inc.columns)


def run_fundamentals_ingestion(tickers: list[str] | None = None) -> None:
    company_map = get_company_id_map()
    currencies = get_currency_map()
    tickers = tickers or get_tickers()
    logger.info("Starting fundamentals ingestion for %d tickers...", len(tickers))
    failures = []
    for idx, ticker in enumerate(tickers, start=1):
        company_id = company_map.get(ticker)
        if not company_id:
            logger.warning("Ticker %s not in companies table. Skipping (run companies ingestion first).", ticker)
            continue
        try:
            n = ingest_ticker(company_id, ticker, currencies.get(ticker, "INR"))
            logger.info("[%d/%d] %s: %d periods", idx, len(tickers), ticker, n)
        except Exception as e:
            failures.append(ticker)
            logger.error("[%d/%d] Failed fundamentals for %s: %s", idx, len(tickers), ticker, e)
    if failures:
        logger.warning("Fundamentals failed for %d tickers: %s", len(failures), ", ".join(failures))
    logger.info("Fundamentals ingestion complete.")


if __name__ == "__main__":
    configure_logging()
    run_fundamentals_ingestion()
