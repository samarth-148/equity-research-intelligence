import numpy as np
import pandas as pd
import pytest

from src.features.scoring import PILLARS, percentile_score, score_universe


def test_percentile_score_direction_and_nan():
    s = pd.Series([1.0, 2.0, 3.0, np.nan])
    hi = percentile_score(s, True)
    lo = percentile_score(s, False)
    assert hi.iloc[0] == 0 and hi.iloc[2] == 100 and np.isnan(hi.iloc[3])
    assert lo.iloc[0] == 100 and lo.iloc[2] == 0
    assert percentile_score(pd.Series([7.0]), True).iloc[0] == 50


def _universe(n=10, sector="Technology"):
    metrics = {m: np.linspace(1, 2, n) for p in PILLARS.values() for m in p}
    return pd.DataFrame({"company_id": range(n), "sector": sector, **metrics})


def test_better_company_scores_higher_and_lower_is_better_inverted():
    df = _universe()
    for m in ("debt_to_equity", "debt_to_assets", "pe_ratio", "pb_ratio", "ev_ebitda", "volatility_30"):
        df[m] = np.linspace(2, 1, len(df))  # company 9 has the lowest (best) value
    out = score_universe(df).set_index("company_id")
    assert out.loc[9, "profitability_score"] == 100 and out.loc[0, "profitability_score"] == 0
    assert out.loc[9, "valuation_score"] == 100
    assert out["overall_score"].between(0, 100).all()
    assert (out["pillars_available"] == 5).all()


def test_missing_pillar_is_null_and_overall_renormalised():
    df = _universe()
    for m in PILLARS["growth"]:
        df[m] = np.nan
    out = score_universe(df)
    assert out["growth_score"].isna().all()
    assert out["pillars_available"].eq(4).all()
    assert out["overall_score"].notna().all()


def test_too_few_pillars_gives_no_overall():
    df = _universe()
    for pillar in ("growth", "valuation", "momentum"):
        for m in PILLARS[pillar]:
            df[m] = np.nan
    assert score_universe(df)["overall_score"].isna().all()


def test_banks_are_not_scored_on_leverage_and_small_sectors_fall_back_to_universe():
    banks = _universe(10, "Financial Services")
    banks["debt_to_equity"] = np.linspace(50, 100, 10)  # would dominate if it counted
    out = score_universe(banks)
    assert out["financial_health_score"].isna().all()  # every health metric is excluded for banks

    tiny = pd.concat([_universe(10, "A"), _universe(2, "B").assign(company_id=[100, 101])])
    out = score_universe(tiny).set_index("company_id")
    assert out.loc[[100, 101], "profitability_score"].notna().all()  # ranked against whole universe
