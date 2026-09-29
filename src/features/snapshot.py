"""company_snapshot: one denormalised, always-current row per company for screeners, comparison and company pages.

Combines the latest fiscal-year ratios with TODAY's price (market cap, P/E, P/B ...), 52-week range, per-share
figures and a size bucket. Refreshed by the pipeline after scoring.
"""
import logging
from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import text

from config.database import engine
from src.common import configure_logging, df_to_records
from src.features.scoring import apply_reliability_guards, load_feature_frame

logger = logging.getLogger(__name__)

CRORE = 1e7
# Approximate AMFI/SEBI cut-offs (SEBI ranks ALL listed companies by market cap: top 100 = large, 101-250 = mid,
# the rest = small). Because this universe only holds ~116 of the biggest names, absolute thresholds are used.
LARGE_CAP_MIN = 90_000 * CRORE
MID_CAP_MIN = 30_000 * CRORE
TRADING_DAYS_52W = 252

SNAPSHOT_COLUMNS = [
    "company_id", "snapshot_date", "fiscal_year", "last_close", "prev_close", "day_change_pct", "high_52w",
    "low_52w", "pct_from_high_52w", "market_cap", "cap_category", "pe_ratio", "sector_median_pe", "pb_ratio",
    "ev_ebitda", "fcf_yield", "eps", "book_value_ps", "roe", "roce", "roa", "debt_to_equity", "net_debt_ebitda",
    "interest_coverage", "current_ratio", "gross_margin", "operating_margin", "net_margin", "revenue_growth_yoy",
    "revenue_cagr_3y", "net_income_growth_yoy", "piotroski_f", "rsi_14", "volatility_30", "price_vs_sma200",
    "risk_flags",
]

UPSERT_SNAPSHOT = text(
    "INSERT INTO company_snapshot (" + ", ".join(SNAPSHOT_COLUMNS) + ") VALUES ("
    + ", ".join(f":{c}" for c in SNAPSHOT_COLUMNS) + ") ON CONFLICT (company_id) DO UPDATE SET "
    + ", ".join(f"{c} = EXCLUDED.{c}" for c in SNAPSHOT_COLUMNS if c != "company_id") + ";")


def cap_category(market_cap: float | None) -> str | None:
    if market_cap is None or pd.isna(market_cap) or market_cap <= 0:
        return None
    if market_cap >= LARGE_CAP_MIN:
        return "Large"
    return "Mid" if market_cap >= MID_CAP_MIN else "Small"


def price_stats(prices: pd.DataFrame) -> pd.DataFrame:
    """Latest close, previous close, day change, 52-week high/low (intraday) and latest RSI per ticker."""
    rows = []
    for ticker, g in prices.groupby("ticker"):
        g = g.sort_values("trade_date")
        window = g.iloc[-TRADING_DAYS_52W:]
        last = float(g["close_price"].iloc[-1])
        prev = float(g["close_price"].iloc[-2]) if len(g) > 1 else np.nan
        high = pd.to_numeric(window["high_price"], errors="coerce").max()
        low = pd.to_numeric(window["low_price"], errors="coerce").min()
        rsi = g["rsi_14"].iloc[-1]
        rows.append({
            "ticker": ticker, "prev_close": prev,
            "day_change_pct": (last / prev - 1) * 100 if prev and prev > 0 else np.nan,
            "high_52w": high, "low_52w": low,
            "pct_from_high_52w": (last / high - 1) * 100 if high and high > 0 else np.nan,
            "rsi_14": float(rsi) if pd.notna(rsi) else np.nan,
        })
    return pd.DataFrame(rows, columns=["ticker", "prev_close", "day_change_pct", "high_52w", "low_52w",
                                       "pct_from_high_52w", "rsi_14"])


def build_snapshot(features: pd.DataFrame, prices: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Pure function: scoring feature frame + raw prices -> rows matching SNAPSHOT_COLUMNS."""
    df = features.merge(price_stats(prices), on="ticker", how="left")
    num = lambda c: pd.to_numeric(df[c], errors="coerce").astype(float) if c in df else pd.Series(np.nan, index=df.index)

    shares = num("shares_outstanding").where(num("shares_outstanding") > 0)
    df["eps"] = num("net_income") / shares
    df["book_value_ps"] = (num("total_equity") / shares).where(num("total_equity") > 0)
    df["market_cap"] = num("market_cap_now")
    df["cap_category"] = df["market_cap"].map(cap_category)

    positive_pe = df["pe_ratio"].where(num("pe_ratio") > 0)
    df["sector_median_pe"] = positive_pe.groupby(df["sector"]).transform(
        lambda s: s.median() if s.notna().sum() >= 3 else np.nan)

    df["risk_flags"] = apply_reliability_guards(df)["risk_flags"].replace("", None)
    df["snapshot_date"] = as_of
    for col in SNAPSHOT_COLUMNS:
        if col not in df:
            df[col] = np.nan
    # NUMERIC columns are bounded; keep the extreme/garbage ratios out instead of failing the whole insert.
    for col in ("pe_ratio", "pb_ratio", "ev_ebitda", "sector_median_pe"):
        df[col] = df[col].where(df[col].abs() < 1e5)
    return df[SNAPSHOT_COLUMNS]


def compute_and_store_snapshot(as_of: date | None = None) -> int:
    as_of = as_of or date.today()
    features, prices = load_feature_frame(as_of)
    if features is None:
        return 0
    snap = build_snapshot(features, prices, as_of)
    records = df_to_records(snap)
    with engine.begin() as conn:
        conn.execute(UPSERT_SNAPSHOT, records)
    logger.info("Snapshot stored for %d companies.", len(records))
    return len(records)


if __name__ == "__main__":
    configure_logging()
    compute_and_store_snapshot()
