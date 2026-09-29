import numpy as np
import pandas as pd
import pytest

from src.features.financial_metrics import METRIC_COLUMNS, build_metrics, safe_div
from src.features.technicals import calculate_rsi, compute_indicators


def test_safe_div_handles_zero_null_and_overflow():
    res = safe_div(pd.Series([1.0, 1.0, None, 1.0]), pd.Series([2.0, 0.0, 1.0, 1e-9]))
    assert res.iloc[0] == 0.5
    assert res.iloc[1:].isna().all()


def _raw(rows):
    cols = ["period_id", "company_id", "fiscal_year", "revenue", "gross_profit", "ebitda", "ebit",
            "net_income", "interest_expense", "total_assets", "total_debt", "total_equity"]
    return pd.DataFrame(rows, columns=cols)


def test_build_metrics_ratios_and_growth():
    df = _raw([
        [1, 1, 2023, 100.0, 40.0, 30.0, 20.0, 10.0, -5.0, 200.0, 50.0, 100.0],
        [2, 1, 2024, 150.0, 60.0, 45.0, 30.0, 20.0, -5.0, 250.0, 50.0, 120.0],
    ])
    m = build_metrics(df).set_index("period_id")
    assert m.loc[2, "gross_margin"] == pytest.approx(0.4)
    assert m.loc[2, "roe"] == pytest.approx(20 / 120)
    assert m.loc[2, "debt_to_equity"] == pytest.approx(50 / 120)
    assert m.loc[2, "interest_coverage"] == pytest.approx(6.0)  # abs() of negative expense
    assert m.loc[2, "revenue_growth_yoy"] == pytest.approx(0.5)
    assert np.isnan(m.loc[1, "revenue_growth_yoy"])  # no prior year
    assert list(m.columns) == METRIC_COLUMNS


def test_growth_from_loss_is_positive_and_gap_years_are_not_growth():
    df = _raw([
        [1, 1, 2021, 100.0, 0, 0, 0, -10.0, 1.0, 1.0, 1.0, 1.0],
        [2, 1, 2022, 100.0, 0, 0, 0, 5.0, 1.0, 1.0, 1.0, 1.0],
        [3, 1, 2024, 100.0, 0, 0, 0, 9.0, 1.0, 1.0, 1.0, 1.0],  # 2023 missing
    ])
    m = build_metrics(df).set_index("period_id")
    assert m.loc[2, "net_income_growth_yoy"] == pytest.approx(1.5)  # (5 - -10) / |-10|
    assert np.isnan(m.loc[3, "net_income_growth_yoy"])


def test_growth_does_not_leak_across_companies():
    df = _raw([
        [1, 1, 2024, 100.0, 0, 0, 0, 1.0, 1.0, 1.0, 1.0, 1.0],
        [2, 2, 2025, 500.0, 0, 0, 0, 1.0, 1.0, 1.0, 1.0, 1.0],
    ])
    assert build_metrics(df)["revenue_growth_yoy"].isna().all()


def test_rsi_bounds_and_monotonic_series():
    up = pd.Series(np.arange(1, 60, dtype=float))
    assert calculate_rsi(up).iloc[-1] == 100.0
    rng = pd.Series(100 + np.random.default_rng(0).normal(0, 1, 200).cumsum())
    rsi = calculate_rsi(rng).dropna()
    assert ((rsi >= 0) & (rsi <= 100)).all()


def test_compute_indicators_shape_warmup_and_no_infinities():
    n = 260
    prices = pd.DataFrame({
        "trade_date": pd.date_range("2025-01-01", periods=n).date,
        "close_price": 100 + np.random.default_rng(1).normal(0, 1, n).cumsum(),
    })
    out = compute_indicators(prices)
    assert len(out) == n
    assert out["sma_200"].iloc[:199].isna().all() and out["sma_200"].iloc[199:].notna().all()
    assert out["sma_20"].iloc[19] == pytest.approx(prices["close_price"].iloc[:20].mean())
    assert not np.isinf(out.drop(columns="trade_date").to_numpy(dtype=float)).any()


def test_incremental_technicals_write_only_recent_rows():
    from src.features.technicals import REWRITE_DAYS, rows_to_write
    dates = pd.date_range("2026-01-01", periods=100).date
    ind = pd.DataFrame({"trade_date": dates, "rsi_14": 50.0})
    assert len(rows_to_write(ind, None)) == 100                      # first run: everything
    last = dates[-1]
    out = rows_to_write(ind, last)
    assert len(out) == REWRITE_DAYS + 1 and out["trade_date"].iloc[-1] == last
