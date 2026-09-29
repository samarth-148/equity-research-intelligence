"""Multi-year and market-based inputs for scoring (kept separate from the ranking logic in scoring.py).

Everything here is a pure function over DataFrames except HISTORY_QUERY / load_history.
"""
import numpy as np
import pandas as pd
from sqlalchemy import text

HISTORY_QUERY = text("""
    SELECT p.company_id, p.fiscal_year, p.period_end_date, p.shares_outstanding,
           i.revenue, i.gross_profit, i.ebitda, i.net_income,
           b.total_assets, b.total_debt, b.cash_and_equivalents, b.current_assets, b.current_liabilities,
           b.total_equity, cf.operating_cash_flow, cf.free_cash_flow
    FROM financial_periods p
    LEFT JOIN income_statement i ON i.period_id = p.period_id
    LEFT JOIN balance_sheet b ON b.period_id = p.period_id
    LEFT JOIN cash_flow cf ON cf.period_id = p.period_id
    ORDER BY p.company_id, p.fiscal_year;
""")

NUMERIC = ["revenue", "gross_profit", "ebitda", "net_income", "total_assets", "total_debt", "cash_and_equivalents",
           "current_assets", "current_liabilities", "total_equity", "operating_cash_flow", "free_cash_flow",
           "shares_outstanding"]
WORST_NET_DEBT_EBITDA = 1e3


def _div(a, b):
    b = b.where(b > 0)
    return a / b


def piotroski_f_score(cur: pd.Series, prev: pd.Series) -> tuple[float, int]:
    """Piotroski (2000) F-score from two consecutive fiscal years. Returns (score scaled 0-9, criteria evaluated).

    Nine yes/no tests of profitability, balance-sheet strength and operating efficiency. A criterion whose inputs
    are missing is skipped; the score is scaled to a 0-9 range over the criteria that could be evaluated."""
    roa = lambda r: r["net_income"] / r["total_assets"] if r["total_assets"] > 0 else np.nan
    tests = {
        "roa_positive": roa(cur) > 0,
        "ocf_positive": cur["operating_cash_flow"] > 0,
        "roa_improving": roa(cur) > roa(prev),
        "accruals": cur["operating_cash_flow"] > cur["net_income"],
        "leverage_down": (cur["total_debt"] / cur["total_assets"]) < (prev["total_debt"] / prev["total_assets"]),
        "liquidity_up": (cur["current_assets"] / cur["current_liabilities"])
        > (prev["current_assets"] / prev["current_liabilities"]),
        "no_dilution": cur["shares_outstanding"] <= prev["shares_outstanding"] * 1.01,
        "gross_margin_up": (cur["gross_profit"] / cur["revenue"]) > (prev["gross_profit"] / prev["revenue"]),
        "asset_turnover_up": (cur["revenue"] / cur["total_assets"]) > (prev["revenue"] / prev["total_assets"]),
    }
    # Comparisons involving NaN are False; separate "failed" from "could not be evaluated".
    inputs = {
        "roa_positive": ["net_income", "total_assets"], "ocf_positive": ["operating_cash_flow"],
        "roa_improving": ["net_income", "total_assets"], "accruals": ["operating_cash_flow", "net_income"],
        "leverage_down": ["total_debt", "total_assets"], "liquidity_up": ["current_assets", "current_liabilities"],
        "no_dilution": ["shares_outstanding"], "gross_margin_up": ["gross_profit", "revenue"],
        "asset_turnover_up": ["revenue", "total_assets"],
    }
    evaluated = passed = 0
    for name, cols in inputs.items():
        ok = all(pd.notna(cur[c]) for c in cols) and (name in ("roa_positive", "ocf_positive", "accruals")
                                                       or all(pd.notna(prev[c]) for c in cols))
        if ok:
            evaluated += 1
            passed += bool(tests[name])
    return (passed / evaluated * 9 if evaluated else np.nan), evaluated


def history_features(hist: pd.DataFrame) -> pd.DataFrame:
    """One row per company from its statement history: latest-period ratios, 3y revenue CAGR, Piotroski F."""
    hist = hist.copy()
    for c in NUMERIC:
        hist[c] = pd.to_numeric(hist[c], errors="coerce").astype(float) if c in hist else np.nan
    rows = []
    for company_id, g in hist.sort_values("fiscal_year").groupby("company_id"):
        latest = g.iloc[-1]
        by_year = g.set_index("fiscal_year")
        row = {"company_id": company_id, "shares_outstanding": latest["shares_outstanding"]}

        cur_liab = latest["current_liabilities"]
        row["current_ratio"] = latest["current_assets"] / cur_liab if cur_liab and cur_liab > 0 else np.nan

        # Net debt / EBITDA: net cash (<0) is best; debt with non-positive EBITDA is worst.
        if pd.notna(latest["total_debt"]) and pd.notna(latest["ebitda"]):
            net_debt = latest["total_debt"] - (0 if pd.isna(latest["cash_and_equivalents"]) else latest["cash_and_equivalents"])
            if latest["ebitda"] > 0:
                row["net_debt_ebitda"] = net_debt / latest["ebitda"]
            else:
                row["net_debt_ebitda"] = WORST_NET_DEBT_EBITDA if net_debt > 0 else np.nan

        # Revenue CAGR over up to 3 years, only across consecutive fiscal years.
        fy = int(latest["fiscal_year"])
        for span in (3, 2, 1):
            base = by_year["revenue"].get(fy - span)
            if base is not None and pd.notna(base) and base > 0 and pd.notna(latest["revenue"]) and latest["revenue"] > 0:
                row["revenue_cagr_3y"] = (latest["revenue"] / base) ** (1 / span) - 1
                break

        prev = by_year.loc[fy - 1] if (fy - 1) in by_year.index else None
        if prev is not None:
            score, n = piotroski_f_score(latest, prev)
            row["piotroski_f"] = score if n >= 5 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def add_current_valuation(df: pd.DataFrame) -> pd.DataFrame:
    """Re-price valuation multiples at TODAY's price (stored ones are at fiscal year end and can be months old).

    Needs columns last_close, shares_outstanding, net_income, ebitda, total_equity, total_debt, cash, free_cash_flow.
    Falls back to the stored (period-end) multiple when a current price or share count is unavailable."""
    df = df.copy()
    n = lambda c: pd.to_numeric(df[c], errors="coerce").astype(float) if c in df else pd.Series(np.nan, index=df.index)
    mcap = n("last_close") * n("shares_outstanding")
    mcap = mcap.where(mcap > 0)
    net_debt = n("total_debt").fillna(0) - n("cash_and_equivalents").fillna(0)

    def override(col, new):
        stored = n(col)
        df[col] = new.where(new.notna(), stored) if col in df else new

    override("pe_ratio", mcap / n("net_income").where(n("net_income") > 0))
    override("pb_ratio", mcap / n("total_equity").where(n("total_equity") > 0))
    override("ev_ebitda", (mcap + net_debt) / n("ebitda").where(n("ebitda") > 0))
    df["fcf_yield"] = n("free_cash_flow") / mcap
    df["market_cap_now"] = mcap
    return df


def price_risk_features(prices: pd.DataFrame) -> pd.DataFrame:
    """Momentum and risk inputs per ticker from ~1 year of prices + indicators.

    return_12_1: return from 12 months ago to 1 month ago (skips the most recent month, which tends to reverse -
    the standard academic momentum definition). max_drawdown_1y: worst peak-to-trough fall in the window (<= 0)."""
    rows = []
    for ticker, g in prices.groupby("ticker"):
        g = g.sort_values("trade_date")
        close = pd.to_numeric(g["close_price"], errors="coerce").astype(float).reset_index(drop=True)
        last = g.iloc[-1]
        c = float(close.iloc[-1])
        at = lambda k: close.iloc[-k] if len(close) >= k else np.nan
        num = lambda x: float(x) if pd.notna(x) else np.nan
        recent = close.iloc[-252:]
        drawdown = (recent / recent.cummax() - 1).min() if len(recent) >= 60 else np.nan
        rows.append({
            "ticker": ticker,
            "last_close": c,
            "return_12_1": at(22) / at(252) - 1 if pd.notna(at(252)) and at(252) > 0 else np.nan,
            "return_6m": c / at(127) - 1 if pd.notna(at(127)) and at(127) > 0 else np.nan,
            "price_vs_sma200": c / num(last["sma_200"]) - 1 if pd.notna(last["sma_200"]) else np.nan,
            "sma50_vs_sma200": (num(last["sma_50"]) / num(last["sma_200"]) - 1
                                if pd.notna(last["sma_50"]) and pd.notna(last["sma_200"]) else np.nan),
            "macd_strength": ((num(last["macd"]) - num(last["macd_signal"])) / c
                              if pd.notna(last["macd"]) and pd.notna(last["macd_signal"]) else np.nan),
            "volatility_30": num(last["volatility_30"]),
            "max_drawdown_1y": drawdown,
        })
    cols = ["ticker", "last_close", "return_12_1", "return_6m", "price_vs_sma200", "sma50_vs_sma200",
            "macd_strength", "volatility_30", "max_drawdown_1y"]
    return pd.DataFrame(rows, columns=cols)
