import numpy as np
import pandas as pd

from src.intelligence.compare import verdict
from src.intelligence.glossary import GOOD, OK, POOR, describe_metric, format_value, rate
from src.intelligence.screening import PRESETS, Criteria, apply_criteria, diagnose, reasons


def _df():
    return pd.DataFrame({
        "ticker": ["A", "B", "C", "D"], "company_name": ["A Ltd", "B Ltd", "C Ltd", "D Bank"],
        "sector": ["Tech", "Tech", "Energy", "Financial Services"], "industry": ["Soft", "Soft", "Oil", "Bank"],
        "cap_category": ["Large", "Mid", "Small", "Large"], "pe_ratio": [12.0, 40.0, 8.0, 11.0],
        "pb_ratio": [2, 9, 1, 1.5], "roe": [0.20, 0.10, 0.25, 0.14], "roce": [0.2, 0.1, 0.2, np.nan],
        "debt_to_equity": [0.2, 0.3, 2.0, np.nan], "eps": [5.0, 3.0, 2.0, 4.0], "overall_score": [70, 40, 55, 60],
        "revenue_growth_yoy": [0.2, 0.05, 0.1, 0.12], "net_margin": [0.2, 0.1, 0.05, 0.25], "fcf_yield": [.05] * 4,
        "piotroski_f": [8, 5, 6, np.nan], "risk_flags": [None, "earnings_spike", "negative_fcf", None]})


def test_size_and_pe_filters_and_missing_values_fail_active_filters():
    df = _df()
    out = apply_criteria(df, Criteria(sizes=["Large"], pe_max=15))
    assert out["ticker"].tolist() == ["A", "D"]
    assert apply_criteria(df, Criteria(roce_min=15))["ticker"].tolist() == ["A", "C"]  # bank has no ROCE -> excluded


def test_debt_and_strength_filters_exempt_banks():
    df = _df()
    assert set(apply_criteria(df, Criteria(de_max=0.5))["ticker"]) == {"A", "B", "D"}
    assert "D" in apply_criteria(df, Criteria(piotroski_min=7))["ticker"].tolist()


def test_avoid_warnings_ignores_only_informational_negative_fcf():
    out = apply_criteria(_df(), Criteria(avoid_warnings=True))
    assert set(out["ticker"]) == {"A", "C", "D"}  # B has earnings_spike; C only has negative_fcf


def test_diagnose_names_most_restrictive_filter_first_when_nothing_matches():
    c = Criteria(sizes=["Small"], pe_max=5, roe_min=40)
    assert apply_criteria(_df(), c).empty
    hints = diagnose(_df(), c)
    assert len(hints) == 3 and hints[0].endswith("leaves 0 of 4 companies")


def test_presets_are_valid_criteria_and_run():
    for name, (description, criteria) in PRESETS.items():
        assert description and isinstance(criteria, Criteria)
        apply_criteria(_df(), criteria)  # must not raise


def test_reasons_show_the_numbers_that_matched():
    row = _df().iloc[0]
    text = ", ".join(reasons(row, Criteria(sizes=["Large"], pe_max=15, roe_min=15)))
    assert "Large-cap" in text and "P/E 12.0" in text and "ROE 20%" in text


def test_rating_thresholds_and_bank_overrides():
    assert rate("pe_ratio", 10) == GOOD and rate("pe_ratio", 20) == OK and rate("pe_ratio", 50) == POOR
    assert rate("roe", 0.2) == GOOD and rate("roe", 0.05) == POOR
    assert rate("roa", 0.015, "Financial Services") == GOOD and rate("roa", 0.015, "Tech") == POOR
    assert rate("roe", None) == "na"


def test_describe_metric_is_plain_english_and_handles_missing():
    d = describe_metric("pe_ratio", 12.0, "Tech", 24.0)
    assert "Rs 12.0 for every Rs 1" in d["sentence"] and "cheaper than" in d["sentence"]
    assert "does not apply to banks" in describe_metric("debt_to_equity", None, "Financial Services")["sentence"]
    assert format_value("market_cap", 7.5e11) == "Rs 75,000 crore"
    assert format_value("market_cap", 7.5e12) == "Rs 7.50 lakh crore"
    assert format_value("roe", 0.456) == "45.6%"


def test_compare_verdict_flags_sector_difference_and_handles_missing_flags():
    df = _df().set_index("ticker", drop=False)
    for c in ("profitability_score", "growth_score", "financial_health_score", "valuation_score", "momentum_score"):
        df[c] = [80, 30, 50, 60]
    df["market_cap"] = [1e12, 1e11, 5e11, 8e11]
    v = verdict(df.loc["A"], df.loc["C"])
    text = " ".join(v["points"])
    assert "Heads-up" in text and " nan" not in text.lower() and ": nan" not in text.lower()
    assert v["tally"]["a"] > v["tally"]["b"]
    assert any("Caution on B Ltd" in p for p in verdict(df.loc["A"], df.loc["B"])["points"])
