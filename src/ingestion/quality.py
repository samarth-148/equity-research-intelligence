"""Data-quality checks: completeness, duplicates, range and cross-statement consistency.

Each check returns a row {check, table, failed, total, pct_failed}. `run_checks` reads the live database;
`consistency_checks` is pure so it can be unit-tested on small frames.
"""
import pandas as pd
from sqlalchemy import text

from config.database import engine

TOLERANCE = 0.02  # 2% relative tolerance for accounting identities (rounding, minority interests, etc.)

COMPLETENESS_COLUMNS = {
    "income_statement": ["revenue", "gross_profit", "ebitda", "ebit", "net_income"],
    "balance_sheet": ["total_assets", "total_debt", "total_equity", "current_assets", "current_liabilities"],
    "cash_flow": ["operating_cash_flow", "capital_expenditures", "free_cash_flow"],
    "financial_metrics": ["roe", "roce", "net_margin", "debt_to_equity", "pe_ratio"],
}

RANGE_CHECKS = {  # name: (table, SQL condition that identifies a BAD row)
    "negative revenue": ("income_statement", "revenue < 0"),
    "negative total assets": ("balance_sheet", "total_assets < 0"),
    "current assets > total assets": ("balance_sheet", "current_assets > total_assets * 1.001"),
    "gross margin outside [-1, 1]": ("financial_metrics", "gross_margin NOT BETWEEN -1 AND 1"),
    "RSI outside [0, 100]": ("company_technical_indicators", "rsi_14 NOT BETWEEN 0 AND 100"),
    "non-positive close price": ("daily_prices", "close_price <= 0 OR close_price IS NULL"),
    "high < low price": ("daily_prices", "high_price < low_price"),
}

DUPLICATE_CHECKS = {
    "duplicate periods": ("financial_periods", "company_id, fiscal_year, fiscal_quarter"),
    "duplicate prices": ("daily_prices", "ticker, trade_date"),
    "duplicate tickers": ("companies", "ticker"),
}


def _row(check: str, table: str, failed: int, total: int) -> dict:
    return {"check": check, "table": table, "failed": int(failed), "total": int(total),
            "pct_failed": round(100 * failed / total, 2) if total else 0.0}


def consistency_checks(df: pd.DataFrame) -> list[dict]:
    """Cross-statement identities on a frame with revenue, cogs, gross_profit, assets, liabilities, equity, ocf, capex, fcf."""
    def broken(a, b):
        both = a.notna() & b.notna()
        scale = pd.concat([a.abs(), b.abs()], axis=1).max(axis=1).clip(lower=1)
        return both, (a - b).abs() > TOLERANCE * scale

    rows = []
    for name, a, b in (
        ("gross profit = revenue - cost of goods", df["gross_profit"], df["revenue"] - df["cost_of_good_sold"]),
        ("assets = liabilities + equity", df["total_assets"], df["total_liabilities"] + df["total_equity"]),
        ("free cash flow = operating cash flow + capex", df["free_cash_flow"],
         df["operating_cash_flow"] + df["capital_expenditures"]),
    ):
        both, bad = broken(a, b)
        rows.append(_row(name, "cross-statement", (both & bad).sum(), both.sum()))
    return rows


def run_checks() -> pd.DataFrame:
    rows = []
    with engine.connect() as conn:
        one = lambda sql: conn.execute(text(sql)).scalar()
        for table, cols in COMPLETENESS_COLUMNS.items():
            total = one(f"SELECT count(*) FROM {table}")
            for col in cols:
                rows.append(_row(f"missing {col}", table, one(f"SELECT count(*) FROM {table} WHERE {col} IS NULL"), total))
        for name, (table, cond) in RANGE_CHECKS.items():
            rows.append(_row(name, table, one(f"SELECT count(*) FROM {table} WHERE {cond}"),
                             one(f"SELECT count(*) FROM {table}")))
        for name, (table, keys) in DUPLICATE_CHECKS.items():
            dups = one(f"SELECT coalesce(sum(n - 1), 0) FROM (SELECT count(*) n FROM {table} GROUP BY {keys} HAVING count(*) > 1) t")
            rows.append(_row(name, table, dups, one(f"SELECT count(*) FROM {table}")))
        joined = pd.read_sql(text("""
            SELECT i.revenue, i.cost_of_good_sold, i.gross_profit, b.total_assets, b.total_liabilities, b.total_equity,
                   c.operating_cash_flow, c.capital_expenditures, c.free_cash_flow
            FROM financial_periods p LEFT JOIN income_statement i USING (period_id)
            LEFT JOIN balance_sheet b USING (period_id) LEFT JOIN cash_flow c USING (period_id)"""), conn)
    rows += consistency_checks(joined.astype(float))
    return pd.DataFrame(rows)


def to_markdown(report: pd.DataFrame) -> str:
    lines = ["# Data quality report", "", "| Check | Table | Failed | Total | % failed |", "|---|---|---|---|---|"]
    for r in report.itertuples():
        flag = " **!**" if r.pct_failed >= 10 else ""
        lines.append(f"| {r.check} | {r.table} | {r.failed} | {r.total} | {r.pct_failed}{flag} |")
    lines += ["", "`missing` rows show how much data a column lacks (yfinance does not report every line for every "
              "company). `!` marks 10%+ failures. Accounting identities use a 2% tolerance.",
              "", "Known explanation: `assets = liabilities + equity` fails where a company has minority interests, "
              "because `total_equity` stores equity attributable to the company's own shareholders only."]
    return "\n".join(lines) + "\n"
