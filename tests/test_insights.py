import numpy as np
import pandas as pd

from src.features.scoring import apply_reliability_guards, score_universe
from src.intelligence.insights import build_insight, format_insight, score_band


def test_score_bands():
    assert score_band(80) == "Strong" and score_band(50) == "Average" and score_band(10) == "Weak"
    assert "Not enough" in score_band(None)


def test_cheap_but_slow_growth_tradeoff_and_strengths():
    s = dict(profitability=50, growth=20, financial_health=60, valuation=90, momentum=50, overall=55)
    ins = build_insight("X.NS", "X Ltd", "Utilities", s, [])
    assert any("cheap" in t for t in ins["tradeoffs"])
    assert any("Valuation" in t for t in ins["strengths"])
    assert any("Growth" in t for t in ins["weaknesses"])


def test_risk_flags_shown_and_caution_added_for_high_score():
    s = dict(profitability=90, growth=90, financial_health=None, valuation=90, momentum=60, overall=80)
    ins = build_insight("X.NS", "X", "Tech", s, ["negative_equity", "earnings_spike"])
    assert len(ins["risks"]) == 2 and "caution" in ins["headline"]
    assert "Financial health" in ins["notes"][0]
    assert "not investment advice" in format_insight(ins)


def _base(n=12):
    cols = ["gross_margin", "operating_margin", "ebitda_margin", "net_margin", "roe", "roa", "roce",
            "debt_to_equity", "debt_to_assets", "interest_coverage", "revenue_growth_yoy", "net_income_growth_yoy",
            "ebitda_growth_yoy", "pe_ratio", "pb_ratio", "ev_ebitda", "fcf_margin", "cash_conversion",
            "return_6m", "price_vs_sma200", "sma50_vs_sma200", "macd_strength", "volatility_30"]
    df = pd.DataFrame({c: np.linspace(1, 2, n) for c in cols})
    df["company_id"] = range(n)
    df["sector"] = "Industrials"
    df["interest_coverage"] = 5.0
    df["debt_to_equity"] = 1.0
    df["total_equity"] = 100.0
    df["net_income"] = 10.0
    df["free_cash_flow"] = 5.0
    df["revenue_growth_yoy"] = 0.05
    df["ebitda_growth_yoy"] = 0.05
    df["net_income_growth_yoy"] = 0.05
    return df


def test_negative_equity_company_ranks_worst_on_leverage_and_has_no_roe_or_pb():
    df = _base()
    df["debt_to_equity"] = np.linspace(2.0, 1.0, len(df))  # unlevered-ish, all healthy
    df.loc[0, ["total_equity", "debt_to_equity", "roe", "pb_ratio"]] = [-50.0, -5.0, 0.4, 1.0]
    g = apply_reliability_guards(df)
    assert "negative_equity" in g.loc[0, "risk_flags"]
    assert np.isnan(g.loc[0, "roe"]) and np.isnan(g.loc[0, "pb_ratio"])
    scores = score_universe(g).set_index("company_id")
    # D/E is worst-ranked (0), so its health score cannot be inflated by the negative ratio
    assert scores.loc[0, "financial_health_score"] <= scores["financial_health_score"].median()


def test_earnings_spike_is_flagged_and_excluded_from_scores():
    df = _base()
    df.loc[3, ["ebitda_growth_yoy", "net_income_growth_yoy", "revenue_growth_yoy"]] = [3.0, 2.2, 0.03]
    g = apply_reliability_guards(df)
    assert "earnings_spike" in g.loc[3, "risk_flags"]
    assert g.loc[3, ["net_margin", "pe_ratio", "ev_ebitda", "ebitda_growth_yoy"]].isna().all()
    assert g.drop(index=3)["risk_flags"].eq("").all()
    # genuine growth (revenue also surging) is not flagged
    df2 = _base()
    df2.loc[3, ["ebitda_growth_yoy", "net_income_growth_yoy", "revenue_growth_yoy"]] = [3.0, 2.2, 0.8]
    assert apply_reliability_guards(df2).loc[3, "risk_flags"] == ""
