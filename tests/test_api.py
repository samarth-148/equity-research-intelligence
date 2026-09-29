"""API tests. Query functions are stubbed, so no database is needed."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api import main, queries

SCREENER = pd.DataFrame([{
    "ticker": "AAA.NS", "company_name": "AAA Ltd", "sector": "Tech", "industry": "Software",
    "score_date": pd.Timestamp("2026-09-28").date(), "overall_score": 71.5, "profitability_score": 80.0,
    "growth_score": None, "financial_health_score": 60.0, "valuation_score": 50.0, "momentum_score": 40.0,
    "pillars_available": 4, "piotroski_f": 7.0, "risk_flags": "negative_fcf;loss_making"}])


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(queries, "get_company", lambda t: {"ticker": t} if t == "AAA.NS" else None)
    monkeypatch.setattr(queries, "screener", lambda *a, **k: SCREENER)
    monkeypatch.setattr(queries, "list_sectors", lambda: ["Tech"])
    monkeypatch.setattr(queries, "peers", lambda t, n: SCREENER[["ticker", "overall_score"]])
    monkeypatch.setattr(queries, "price_history", lambda t, d: pd.DataFrame(
        {"trade_date": [pd.Timestamp("2026-09-25").date()], "close_price": [10.5]}))
    monkeypatch.setattr(main, "ping", lambda: True)
    monkeypatch.setattr(main, "get_insight", lambda t: main_insight(t))
    return TestClient(main.app)


def main_insight(ticker):
    from src.intelligence.insights import build_insight
    return build_insight(ticker, "AAA Ltd", "Tech", dict(profitability=80, growth=None, financial_health=60,
                                                          valuation=50, momentum=40, overall=71.5), ["negative_fcf"])


def test_health_and_sectors(client):
    assert client.get("/health").json() == {"status": "ok", "database": True}
    assert client.get("/sectors").json() == ["Tech"]


def test_screener_parses_flags_and_nulls(client):
    row = client.get("/screener", params={"sort_by": "growth"}).json()[0]
    assert row["risk_flags"] == ["negative_fcf", "loss_making"]
    assert row["growth_score"] is None and row["score_date"] == "2026-09-28"


def test_screener_validates_inputs(client):
    assert client.get("/screener", params={"sort_by": "; DROP TABLE companies"}).status_code == 422
    assert client.get("/screener", params={"min_overall": 150}).status_code == 422


def test_company_insight_prices_peers(client):
    assert client.get("/companies/aaa.ns").json()["ticker"] == "AAA.NS"
    ins = client.get("/companies/AAA.NS/insight").json()
    assert ins["overall"] == 71.5 and "not investment advice" in ins["disclaimer"]
    assert client.get("/companies/AAA.NS/prices", params={"days": 30}).json()[0]["close_price"] == 10.5
    assert client.get("/companies/AAA.NS/peers").status_code == 200


def test_unknown_ticker_is_404(client):
    assert client.get("/companies/ZZZ.NS/insight").status_code == 404


def test_sort_whitelist_in_queries():
    assert queries.SORT_COLUMNS.get("; DROP TABLE x") is None


# ---------------------------------------------------------------- finder / compare / explore
def _snap():
    from tests.test_finder_compare import _df
    df = _df()
    for c in ("profitability_score", "growth_score", "financial_health_score", "valuation_score", "momentum_score"):
        df[c] = [80.0, 30.0, 50.0, 60.0]
    df["market_cap"] = [1e12, 1e11, 5e11, 8e11]
    df["sector_median_pe"] = 15.0
    return df


@pytest.fixture
def snap_client(monkeypatch):
    monkeypatch.setattr(queries, "snapshot_all", _snap)
    monkeypatch.setattr(queries, "get_company", lambda t: {"ticker": t})
    return TestClient(main.app)


def test_find_returns_matches_and_hints_on_empty(snap_client):
    ok = snap_client.post("/find", json={"sizes": ["Large"], "pe_max": 15}).json()
    assert ok["count"] == 2 and ok["hints"] == []
    empty = snap_client.post("/find", json={"sizes": ["Small"], "pe_max": 5, "roe_min": 40}).json()
    assert empty["count"] == 0 and len(empty["hints"]) == 3


def test_find_rejects_bad_input(snap_client):
    assert snap_client.post("/find", json={"sizes": ["Giant"]}).status_code == 422
    assert snap_client.post("/find", json={"score_min": 500}).status_code == 422


def test_compare_endpoint(snap_client):
    r = snap_client.get("/compare", params={"a": "A", "b": "B"})
    assert r.status_code == 200 and r.json()["points"] and r.json()["table"]
    assert snap_client.get("/compare", params={"a": "A", "b": "A"}).status_code == 422
    assert snap_client.get("/compare", params={"a": "A", "b": "ZZZ"}).status_code == 404


def test_explore_presets_glossary_snapshot(snap_client):
    assert len(snap_client.get("/explore", params={"sector": "Tech"}).json()) == 2
    assert len(snap_client.get("/explore", params={"sizes": ["Large"]}).json()) == 2
    assert "Steady giants" in snap_client.get("/presets").json()
    assert "pe_ratio" in snap_client.get("/glossary").json()["metrics"]
    snap = snap_client.get("/companies/A/snapshot").json()
    assert snap["metrics"]["pe_ratio"]["rating"] == "good" and "Rs 12.0" in snap["metrics"]["pe_ratio"]["sentence"]
