import numpy as np
import pandas as pd

from src.common import clean_val, df_to_records
from src.ingestion.companies import parse_company_data
from src.ingestion.fundamentals import (
    parse_balance_sheet, parse_cash_flow, parse_income_statement, parse_shares,
)
from src.ingestion.prices import parse_download
from src.ingestion.tickers import get_tickers

D = pd.Timestamp("2025-03-31")


def frame(rows: dict) -> pd.DataFrame:
    return pd.DataFrame({D: rows})


def test_tickers_unique_and_suffixed():
    tickers = get_tickers()
    assert len(tickers) == len(set(tickers))
    assert all(t.endswith(".NS") for t in tickers)


def test_clean_val_removes_nan_inf_and_numpy_types():
    assert clean_val(np.nan) is None
    assert clean_val(np.inf) is None
    assert clean_val(pd.NaT) is None
    assert type(clean_val(np.float64(1.5))) is float
    assert type(clean_val(np.int64(3))) is int
    assert df_to_records(pd.DataFrame({"a": [1.0, np.nan]})) == [{"a": 1.0}, {"a": None}]


def test_company_defaults_when_info_missing():
    rec = parse_company_data("XYZ.NS", {})
    assert rec == {"ticker": "XYZ.NS", "company_name": "XYZ.NS", "sector": "Unknown", "industry": "Unknown",
                   "financial_currency": None}


def test_income_gross_profit_derived_from_revenue_and_cogs():
    df = frame({"Total Revenue": 100.0, "Cost Of Revenue": 60.0})
    assert parse_income_statement(df, D)["gross_profit"] == 40.0


def test_balance_sheet_does_not_mislabel_debt_as_liabilities():
    df = frame({"Total Debt": 50.0, "Total Assets": 200.0})
    parsed = parse_balance_sheet(df, D)
    assert parsed["total_liabilities"] is None
    assert parsed["total_debt"] == 50.0


def test_cash_flow_reads_singular_capex_label_and_derives_fcf():
    df = frame({"Operating Cash Flow": 100.0, "Capital Expenditure": -30.0})
    parsed = parse_cash_flow(df, D)
    assert parsed["capital_expenditures"] == -30.0
    assert parsed["free_cash_flow"] == 70.0


def test_cash_flow_missing_values_stay_null_not_zero():
    parsed = parse_cash_flow(frame({"Something Else": 1.0}), D)
    assert all(v is None for v in parsed.values())


def test_parse_shares():
    assert parse_shares(frame({"Ordinary Shares Number": 1_000_000.0}), D) == 1_000_000
    assert parse_shares(frame({"Total Assets": 1.0}), D) is None


def _price_frame(tickers, closes):
    idx = pd.to_datetime(["2026-01-01", "2026-01-02"])
    cols = pd.MultiIndex.from_product([tickers, ["Open", "High", "Low", "Close", "Volume"]])
    data = {}
    for t in tickers:
        c = closes[t]
        data[(t, "Open")] = c
        data[(t, "High")] = c
        data[(t, "Low")] = c
        data[(t, "Close")] = c
        data[(t, "Volume")] = [100, 200]
    return pd.DataFrame(data, index=idx, columns=cols)


def test_parse_download_drops_missing_close_and_keeps_tickers_separate():
    data = _price_frame(["A.NS", "B.NS"], {"A.NS": [10.0, np.nan], "B.NS": [20.0, 21.0]})
    out = parse_download(data, ["A.NS", "B.NS"])
    assert len(out[out.ticker == "A.NS"]) == 1  # NaN-close (in-progress session) row dropped
    assert len(out[out.ticker == "B.NS"]) == 2
    assert out["close_price"].notna().all()


def test_parse_download_empty():
    assert parse_download(pd.DataFrame(), ["A.NS"]).empty


def test_statement_currency_is_verified_not_trusted():
    from src.ingestion.fundamentals import resolve_statement_currency as resolve, to_inr
    eps, shares, fx = 64.0, 2.7e9, 85.0            # expected net income ~ Rs 1.7e11
    assert resolve("INR", None, None, None, None) == "INR"
    assert resolve("USD", 1.66e11, eps, shares, fx) == "INR"          # labelled USD, actually INR (HCLTech case)
    assert resolve("USD", 3.3e9, 77.0, 4.05e9, fx) == "USD"           # really USD (Infosys case)
    import pytest
    with pytest.raises(ValueError):
        resolve("USD", 5e15, eps, shares, fx)                          # reconciles with neither
    with pytest.raises(ValueError):
        resolve("USD", 1e9, None, shares, fx)                          # cannot verify -> refuse
    assert to_inr({"a": 2.0, "b": None}, 10) == {"a": 20.0, "b": None}
