import numpy as np
import pandas as pd
import pytest

from src.features.score_inputs import (
    add_current_valuation, history_features, piotroski_f_score, price_risk_features,
)

GOOD_PREV = dict(net_income=10, total_assets=200, operating_cash_flow=12, total_debt=80, current_assets=100,
                 current_liabilities=80, shares_outstanding=1000, gross_profit=40, revenue=100, ebitda=30,
                 cash_and_equivalents=10, total_equity=100)
GOOD_CUR = dict(net_income=20, total_assets=210, operating_cash_flow=30, total_debt=60, current_assets=120,
                current_liabilities=80, shares_outstanding=1000, gross_profit=60, revenue=130, ebitda=45,
                cash_and_equivalents=20, total_equity=120)


def test_piotroski_perfect_and_worst():
    assert piotroski_f_score(pd.Series(GOOD_CUR), pd.Series(GOOD_PREV)) == (9.0, 9)
    bad = dict(net_income=-5, total_assets=210, operating_cash_flow=-10, total_debt=150, current_assets=60,
               current_liabilities=100, shares_outstanding=1500, gross_profit=20, revenue=80, ebitda=1,
               cash_and_equivalents=1, total_equity=10)
    score, n = piotroski_f_score(pd.Series(bad), pd.Series(GOOD_PREV))
    assert n == 9 and score == 0


def test_piotroski_skips_unavailable_criteria():
    cur = dict(GOOD_CUR, current_assets=np.nan, gross_profit=np.nan)
    score, n = piotroski_f_score(pd.Series(cur), pd.Series(GOOD_PREV))
    assert n == 7 and score == 9.0  # scaled over evaluated criteria


def _hist():
    rows = []
    for fy, rev in [(2022, 100), (2023, 110), (2024, 121), (2025, 133.1)]:
        rows.append(dict(GOOD_PREV, company_id=1, fiscal_year=fy, revenue=rev, period_end_date=f"{fy}-03-31"))
    return pd.DataFrame(rows)


def test_history_features_cagr_net_debt_and_current_ratio():
    f = history_features(_hist()).iloc[0]
    assert f["revenue_cagr_3y"] == pytest.approx(0.10, abs=1e-6)
    assert f["net_debt_ebitda"] == pytest.approx((80 - 10) / 30)
    assert f["current_ratio"] == pytest.approx(100 / 80)


def test_history_features_debt_with_no_ebitda_is_worst_and_net_cash_is_best():
    h = _hist()
    h.loc[h.index[-1], "ebitda"] = -5
    assert history_features(h).iloc[0]["net_debt_ebitda"] >= 1e3
    h2 = _hist()
    h2.loc[h2.index[-1], ["total_debt", "cash_and_equivalents"]] = [10, 50]
    assert history_features(h2).iloc[0]["net_debt_ebitda"] < 0


def test_gap_year_prevents_piotroski_but_cagr_uses_available_span():
    h = _hist().iloc[[0, 3]]  # 2022 and 2025 only -> no consecutive prior year
    f = history_features(h).iloc[0]
    assert "piotroski_f" not in f or pd.isna(f["piotroski_f"])
    assert f["revenue_cagr_3y"] == pytest.approx((133.1 / 100) ** (1 / 3) - 1)


def test_current_valuation_uses_todays_price_and_falls_back():
    df = pd.DataFrame({"last_close": [50.0, np.nan], "shares_outstanding": [100.0, 100.0],
                       "net_income": [500.0, 500.0], "ebitda": [1000.0, 1000.0], "total_equity": [2500.0, 2500.0],
                       "total_debt": [1000.0, 1000.0], "cash_and_equivalents": [500.0, 500.0],
                       "free_cash_flow": [250.0, 250.0], "pe_ratio": [99.0, 99.0], "pb_ratio": [9.0, 9.0],
                       "ev_ebitda": [9.0, 9.0]})
    out = add_current_valuation(df)
    assert out.loc[0, "pe_ratio"] == pytest.approx(10.0)          # 5000 / 500
    assert out.loc[0, "pb_ratio"] == pytest.approx(2.0)
    assert out.loc[0, "ev_ebitda"] == pytest.approx(5.5)          # (5000 + 500) / 1000
    assert out.loc[0, "fcf_yield"] == pytest.approx(0.05)
    assert out.loc[1, "pe_ratio"] == 99.0 and np.isnan(out.loc[1, "fcf_yield"])  # no price -> stored multiple


def test_price_risk_features_momentum_skips_last_month_and_drawdown():
    n = 300
    close = np.concatenate([np.linspace(100, 200, 260), np.linspace(200, 150, 40)])
    prices = pd.DataFrame({"ticker": "A", "trade_date": pd.date_range("2025-01-01", periods=n).date,
                           "close_price": close, "sma_50": 180.0, "sma_200": 150.0, "macd": 1.0,
                           "macd_signal": 0.5, "volatility_30": 0.3})
    f = price_risk_features(prices).iloc[0]
    assert f["return_12_1"] == pytest.approx(close[-22] / close[-252] - 1)
    assert f["return_6m"] < 0 < f["return_12_1"]
    assert f["max_drawdown_1y"] == pytest.approx(150 / 200 - 1, abs=0.02)
    assert f["price_vs_sma200"] == pytest.approx(0.0)
