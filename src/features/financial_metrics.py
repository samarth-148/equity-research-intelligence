"""Profitability, leverage and growth ratios per fiscal period, stored in financial_metrics."""
import logging

import numpy as np
import pandas as pd
from sqlalchemy import text

from config.database import engine
from src.common import configure_logging, df_to_records

logger = logging.getLogger(__name__)

# financial_metrics ratio columns are NUMERIC(10, 6): |value| must stay below 10^4 or the whole batch fails.
MAX_ABS_RATIO = 9999.0

METRIC_COLUMNS = [
    "gross_margin", "operating_margin", "ebitda_margin", "net_margin", "roe", "roa", "roce",
    "debt_to_equity", "debt_to_assets", "interest_coverage",
    "revenue_growth_yoy", "net_income_growth_yoy", "ebitda_growth_yoy",
]

SOURCE_QUERY = text("""
    SELECT p.period_id, p.company_id, p.fiscal_year,
           i.revenue, i.gross_profit, i.ebitda, i.ebit, i.net_income, i.interest_expense,
           b.total_assets, b.total_debt, b.total_equity
    FROM financial_periods p
    LEFT JOIN income_statement i ON p.period_id = i.period_id
    LEFT JOIN balance_sheet b ON p.period_id = b.period_id
    ORDER BY p.company_id, p.fiscal_year ASC;
""")

UPSERT_METRICS = text("""
    INSERT INTO financial_metrics (period_id, """ + ", ".join(METRIC_COLUMNS) + """)
    VALUES (:period_id, """ + ", ".join(f":{c}" for c in METRIC_COLUMNS) + """)
    ON CONFLICT (period_id) DO UPDATE SET """ + ", ".join(f"{c} = EXCLUDED.{c}" for c in METRIC_COLUMNS) + ";")


def safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    """Element-wise division returning NaN for zero/missing denominators and out-of-range results."""
    num = pd.to_numeric(num, errors="coerce").astype(float)
    den = pd.to_numeric(den, errors="coerce").astype(float)
    res = num / den.where(den != 0)
    return res.where(res.abs() < MAX_ABS_RATIO)


def yoy_growth(df: pd.DataFrame, col: str) -> pd.Series:
    """Growth vs. the immediately preceding fiscal year of the same company.

    Uses |prior| in the denominator so a recovery from a loss reads as positive growth, and returns NaN when
    the prior year is missing (a gap in years would otherwise be silently treated as one year)."""
    grouped = df.groupby("company_id")
    prior = grouped[col].shift(1)
    consecutive = (df["fiscal_year"] - grouped["fiscal_year"].shift(1)) == 1
    return safe_div(df[col] - prior, prior.abs()).where(consecutive)


def build_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Pure function: raw statement rows -> period_id + METRIC_COLUMNS."""
    df = df.sort_values(["company_id", "fiscal_year"]).reset_index(drop=True).copy()

    df["gross_margin"] = safe_div(df["gross_profit"], df["revenue"])
    df["operating_margin"] = safe_div(df["ebit"], df["revenue"])
    df["ebitda_margin"] = safe_div(df["ebitda"], df["revenue"])
    df["net_margin"] = safe_div(df["net_income"], df["revenue"])
    # Ratios on non-positive equity are meaningless (loss / negative equity looks like a positive ROE).
    positive_equity = df["total_equity"].where(df["total_equity"] > 0)
    df["roe"] = safe_div(df["net_income"], positive_equity)
    df["roa"] = safe_div(df["net_income"], df["total_assets"])
    # Capital employed = equity + debt
    df["roce"] = safe_div(df["ebit"], df["total_equity"] + df["total_debt"].fillna(0))

    df["debt_to_equity"] = safe_div(df["total_debt"], positive_equity)
    df["debt_to_assets"] = safe_div(df["total_debt"], df["total_assets"])
    # Sign conventions for interest expense vary across filers; coverage uses its magnitude.
    df["interest_coverage"] = safe_div(df["ebit"], df["interest_expense"].abs())

    df["revenue_growth_yoy"] = yoy_growth(df, "revenue")
    df["net_income_growth_yoy"] = yoy_growth(df, "net_income")
    df["ebitda_growth_yoy"] = yoy_growth(df, "ebitda")

    return df[["period_id"] + METRIC_COLUMNS]


def compute_and_store_metrics() -> int:
    with engine.connect() as conn:
        df = pd.read_sql(SOURCE_QUERY, conn)
    if df.empty:
        logger.warning("No financial data found to compute metrics.")
        return 0

    # Growth needs neighbouring years, so compute on everything, then drop periods with no statement data.
    metrics = build_metrics(df)
    has_data = df.set_index("period_id")[["revenue", "net_income"]].notna().any(axis=1)
    metrics = metrics[metrics["period_id"].map(has_data).fillna(False).astype(bool)]

    records = df_to_records(metrics)
    with engine.begin() as conn:
        conn.execute(UPSERT_METRICS, records)
    logger.info("Computed metrics for %d periods.", len(records))
    return len(records)


if __name__ == "__main__":
    configure_logging()
    compute_and_store_metrics()
