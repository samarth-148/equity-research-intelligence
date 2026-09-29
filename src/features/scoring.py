"""Pillar scoring engine: turns raw metrics into 0-100 scores per company.

Method
------
1. Take each company's latest fiscal period (not older than MAX_PERIOD_AGE_DAYS) plus its latest price signals.
2. Convert every metric to a 0-100 percentile rank against sector peers (whole universe when the sector has
   fewer than MIN_PEERS companies). Lower-is-better metrics are inverted. Percentiles make the score robust to
   outliers and unit differences, and mean "better than X% of peers".
3. Pillar score = mean of its available metric percentiles (NULL if fewer than half are available).
4. Overall = weighted mean of available pillars, weights renormalised (NULL if fewer than MIN_PILLARS).
Metrics that are not meaningful for a sector (e.g. debt/EBITDA-style ratios for banks) are excluded for it.
"""
import logging
from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import text

from config.database import engine
from src.common import configure_logging, df_to_records
from src.features.score_inputs import (
    HISTORY_QUERY, add_current_valuation, history_features, price_risk_features,
)

logger = logging.getLogger(__name__)

MIN_PEERS = 8
MIN_PILLARS = 3
MAX_PERIOD_AGE_DAYS = 730

# pillar -> {metric: higher_is_better}
PILLARS: dict[str, dict[str, bool]] = {
    "profitability": {"gross_margin": True, "operating_margin": True, "ebitda_margin": True,
                      "net_margin": True, "roe": True, "roa": True, "roce": True},
    "growth": {"revenue_growth_yoy": True, "revenue_cagr_3y": True, "net_income_growth_yoy": True,
               "ebitda_growth_yoy": True},
    "financial_health": {"debt_to_equity": False, "net_debt_ebitda": False, "interest_coverage": True,
                         "current_ratio": True, "fcf_margin": True, "cash_conversion": True, "piotroski_f": True},
    "valuation": {"pe_ratio": False, "pb_ratio": False, "ev_ebitda": False, "fcf_yield": True},
    "momentum": {"return_12_1": True, "return_6m": True, "price_vs_sma200": True, "sma50_vs_sma200": True,
                 "macd_strength": True, "volatility_30": False, "max_drawdown_1y": True},
}
WEIGHTS = {"profitability": 0.25, "growth": 0.20, "financial_health": 0.20, "valuation": 0.20, "momentum": 0.15}

# Leverage / EBITDA / free-cash-flow / working-capital metrics do not describe banks, NBFCs or insurers
# (their "debt" is customer deposits and their core activity is lending).
SECTOR_EXCLUDED_METRICS = {
    "Financial Services": {"gross_margin", "operating_margin", "ebitda_margin", "roce", "debt_to_equity",
                           "net_debt_ebitda", "interest_coverage", "current_ratio", "fcf_margin", "cash_conversion",
                           "piotroski_f", "ebitda_growth_yoy", "ev_ebitda", "fcf_yield"},
}

TABLE_COLUMNS = ["company_id", "score_date", "fiscal_year", "profitability_score", "growth_score",
                 "financial_health_score", "valuation_score", "momentum_score", "overall_score", "pillars_available",
                 "piotroski_f", "risk_flags"]

# Metrics derived from (possibly one-off) earnings; blanked when an earnings spike is detected.
EARNINGS_DERIVED = ["operating_margin", "ebitda_margin", "net_margin", "roe", "roa", "roce", "interest_coverage",
                    "net_income_growth_yoy", "ebitda_growth_yoy", "pe_ratio", "ev_ebitda", "net_debt_ebitda"]
SPIKE_GROWTH = 1.0            # earnings more than doubling ...
SPIKE_MAX_REVENUE_GROWTH = 0.25   # ... without matching revenue growth is treated as a one-off
HIGH_LEVERAGE = 3.0
HIGH_NET_DEBT_EBITDA = 4.0
WEAK_COVERAGE = 1.5
WORST_LEVERAGE_VALUE = 1e6    # negative-equity companies rank last on leverage

SOURCE_QUERY = text("""
    WITH latest AS (
        SELECT DISTINCT ON (p.company_id) p.company_id, p.period_id, p.fiscal_year, p.period_end_date
        FROM financial_periods p JOIN financial_metrics m ON m.period_id = p.period_id
        ORDER BY p.company_id, p.period_end_date DESC
    )
    SELECT c.company_id, c.ticker, c.sector, l.fiscal_year, l.period_end_date,
           m.gross_margin, m.operating_margin, m.ebitda_margin, m.net_margin, m.roe, m.roa, m.roce,
           m.debt_to_equity, m.debt_to_assets, m.interest_coverage,
           m.revenue_growth_yoy, m.net_income_growth_yoy, m.ebitda_growth_yoy,
           m.pe_ratio, m.pb_ratio, m.ev_ebitda,
           i.revenue, i.net_income, i.ebitda, cf.free_cash_flow, cf.operating_cash_flow,
           b.total_equity, b.total_debt, b.cash_and_equivalents
    FROM latest l
    JOIN companies c ON c.company_id = l.company_id
    JOIN financial_metrics m ON m.period_id = l.period_id
    LEFT JOIN income_statement i ON i.period_id = l.period_id
    LEFT JOIN balance_sheet b ON b.period_id = l.period_id
    LEFT JOIN cash_flow cf ON cf.period_id = l.period_id;
""")

PRICE_QUERY = text("""
    SELECT d.ticker, d.trade_date, d.close_price, d.high_price, d.low_price, t.sma_50, t.sma_200, t.rsi_14,
           t.macd, t.macd_signal, t.volatility_30
    FROM daily_prices d
    JOIN company_technical_indicators t ON t.ticker = d.ticker AND t.trade_date = d.trade_date
    WHERE d.trade_date >= CURRENT_DATE - INTERVAL '420 days'
    ORDER BY d.ticker, d.trade_date;
""")

UPSERT_SCORES = text(
    "INSERT INTO company_scores (" + ", ".join(TABLE_COLUMNS) + ") VALUES ("
    + ", ".join(f":{c}" for c in TABLE_COLUMNS) + ") ON CONFLICT (company_id, score_date) DO UPDATE SET "
    + ", ".join(f"{c} = EXCLUDED.{c}" for c in TABLE_COLUMNS if c not in ("company_id", "score_date")) + ";")


def percentile_score(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
    """0-100 percentile rank (best = 100, worst = 0). NaN stays NaN; a lone value scores 50."""
    values = pd.to_numeric(values, errors="coerce")
    n = values.notna().sum()
    if n == 0:
        return values * np.nan
    if n == 1:
        return values.where(values.isna(), 50.0)
    rank = values.rank(method="average", ascending=higher_is_better)
    return (rank - 1) / (n - 1) * 100


def add_derived_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ("revenue", "net_income", "free_cash_flow", "operating_cash_flow"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["fcf_margin"] = (df["free_cash_flow"] / df["revenue"].where(df["revenue"] > 0))
    # Cash conversion only meaningful for profitable companies.
    df["cash_conversion"] = (df["operating_cash_flow"] / df["net_income"].where(df["net_income"] > 0)).clip(upper=5)
    return df


def apply_reliability_guards(df: pd.DataFrame) -> pd.DataFrame:
    """Adds a `risk_flags` column and blanks metrics that would mislead the percentile ranking.

    - negative_equity: ROE / P/B are meaningless, and leverage must rank WORST, not best (D/E is negative).
    - earnings_spike:  earnings more than doubled with flat revenue -> likely one-off; earnings-derived metrics
                       are blanked so the score is not driven by it.
    Other flags (loss_making, negative_fcf, high_leverage, weak_interest_cover) are informational and feed the
    intelligence layer; they do not change scores on their own.
    """
    df = df.copy()
    num = lambda c: pd.to_numeric(df[c], errors="coerce") if c in df else pd.Series(np.nan, index=df.index)
    financial = df["sector"].eq("Financial Services")

    negative_equity = num("total_equity") <= 0
    spike = ((num("ebitda_growth_yoy") > SPIKE_GROWTH) | (num("net_income_growth_yoy") > SPIKE_GROWTH)) \
        & (num("revenue_growth_yoy") < SPIKE_MAX_REVENUE_GROWTH)
    flags = {
        "negative_equity": negative_equity,
        "earnings_spike": spike,
        "loss_making": num("net_income") < 0,
        "negative_fcf": num("free_cash_flow") < 0,
        "high_leverage": ((num("debt_to_equity") > HIGH_LEVERAGE) | (num("net_debt_ebitda") > HIGH_NET_DEBT_EBITDA))
        & ~financial,
        "weak_interest_cover": (num("interest_coverage") < WEAK_COVERAGE) & ~financial,
    }
    df["risk_flags"] = pd.DataFrame(flags).apply(lambda r: ";".join(k for k, v in r.items() if v), axis=1)

    for col in EARNINGS_DERIVED:
        if col in df:
            df[col] = df[col].mask(spike)
    if "roe" in df:
        df["roe"] = df["roe"].mask(negative_equity)
    if "pb_ratio" in df:
        df["pb_ratio"] = df["pb_ratio"].mask(negative_equity)
    if "debt_to_equity" in df:
        df["debt_to_equity"] = df["debt_to_equity"].mask(negative_equity & ~financial, WORST_LEVERAGE_VALUE)
    return df


def score_universe(df: pd.DataFrame) -> pd.DataFrame:
    """Pure function. df: one row per company with company_id, sector and every metric in PILLARS.
    Returns company_id + pillar scores + overall_score + pillars_available."""
    df = df.reset_index(drop=True)
    sector_size = df.groupby("sector")["company_id"].transform("count")
    peer_group = df["sector"].where(sector_size >= MIN_PEERS, "__universe__")

    out = pd.DataFrame({"company_id": df["company_id"]})
    for pillar, metrics in PILLARS.items():
        metric_scores = pd.DataFrame(index=df.index)
        for metric, higher in metrics.items():
            if metric not in df:
                metric_scores[metric] = np.nan
                continue
            values = pd.to_numeric(df[metric], errors="coerce")
            # Non-meaningful metrics for a sector are blanked before ranking.
            excluded = df["sector"].map(lambda s: metric in SECTOR_EXCLUDED_METRICS.get(s, ()))
            values = values.mask(excluded)
            metric_scores[metric] = values.groupby(peer_group, group_keys=False).apply(
                lambda s, h=higher: percentile_score(s, h))
        # Sectors that exclude most of a pillar's metrics (e.g. banks) need only what remains.
        allowed = df["sector"].map(lambda s: len(set(metrics) - SECTOR_EXCLUDED_METRICS.get(s, set())))
        enough = metric_scores.notna().sum(axis=1) >= np.maximum(1, np.ceil(allowed / 2))
        out[f"{pillar}_score"] = metric_scores.mean(axis=1).where(enough).round(2)

    pillar_cols = [f"{p}_score" for p in PILLARS]
    scores = out[pillar_cols]
    weights = pd.Series({f"{p}_score": w for p, w in WEIGHTS.items()})
    available = scores.notna()
    weighted = (scores.fillna(0) * weights).sum(axis=1) / (available * weights).sum(axis=1).replace(0, np.nan)
    out["pillars_available"] = available.sum(axis=1).astype(int)
    out["overall_score"] = weighted.where(out["pillars_available"] >= MIN_PILLARS).round(2)
    return out


def load_feature_frame(as_of: date | None = None) -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
    """One row per company with every metric scoring/snapshots need (latest fiscal year + today's price).
    Returns (features, raw_prices) or (None, None) when no financial data exists."""
    as_of = as_of or date.today()
    with engine.connect() as conn:
        fin = pd.read_sql(SOURCE_QUERY, conn)
        prices = pd.read_sql(PRICE_QUERY, conn)
        hist = pd.read_sql(HISTORY_QUERY, conn)
    if fin.empty:
        logger.warning("No financial metrics available; run the full pipeline first.")
        return None, None

    fin["period_end_date"] = pd.to_datetime(fin["period_end_date"])
    fin = fin[(pd.Timestamp(as_of) - fin["period_end_date"]).dt.days <= MAX_PERIOD_AGE_DAYS]
    df = fin.merge(history_features(hist), on="company_id", how="left")
    df = df.merge(price_risk_features(prices), on="ticker", how="left")
    return add_derived_metrics(add_current_valuation(df)), prices


def compute_and_store_scores(as_of: date | None = None) -> int:
    as_of = as_of or date.today()
    df, _ = load_feature_frame(as_of)
    if df is None:
        return 0

    guarded = apply_reliability_guards(df)
    scores = score_universe(guarded)
    scores = scores.merge(guarded[["company_id", "fiscal_year", "risk_flags", "piotroski_f"]], on="company_id")
    scores.loc[guarded.set_index("company_id")["sector"].reindex(scores["company_id"]).eq("Financial Services").values,
               "piotroski_f"] = np.nan
    scores["risk_flags"] = scores["risk_flags"].astype(object).where(scores["risk_flags"] != "", None)
    scores["score_date"] = as_of
    scores = scores[TABLE_COLUMNS]

    with engine.begin() as conn:
        conn.execute(UPSERT_SCORES, df_to_records(scores))
    logger.info("Stored scores for %d companies (%d with an overall score).",
                len(scores), scores["overall_score"].notna().sum())
    return len(scores)


if __name__ == "__main__":
    configure_logging()
    compute_and_store_scores()
