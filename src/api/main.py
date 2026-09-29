"""REST API.  Run:  uvicorn src.api.main:app --reload   (docs at /docs)"""
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from config.database import ping
from src.api import queries
from src.api.schemas import FindRequest, Health, Insight, ScoreRow
from src.intelligence.compare import verdict as build_verdict
from src.intelligence.glossary import METRICS, TERMS, describe_metric
from src.intelligence.insights import get_insight
from src.intelligence.screening import PRESETS, Criteria, apply_criteria, diagnose

app = FastAPI(title="Institutional Equity AI", version="0.3.0",
              description="Pillar scores, risk flags and plain-English insights for NSE equities. Not investment advice.")


def _records(df: pd.DataFrame) -> list[dict]:
    """JSON-safe records: NaN/NaT -> None, dates -> ISO strings."""
    df = df.astype(object).where(df.notna(), None)
    return [{k: (v.isoformat() if hasattr(v, "isoformat") else (float(v) if isinstance(v, (np.floating,)) else v))
             for k, v in row.items()} for row in df.to_dict(orient="records")]


def _score_rows(df: pd.DataFrame) -> list[ScoreRow]:
    rows = []
    for r in _records(df):
        r["risk_flags"] = [f for f in (r.get("risk_flags") or "").split(";") if f]
        rows.append(ScoreRow.model_validate(r))
    return rows


def _require_company(ticker: str) -> dict:
    company = queries.get_company(ticker.upper())
    if company is None:
        raise HTTPException(status_code=404, detail=f"Unknown ticker {ticker}")
    return company


@app.get("/health", response_model=Health)
def health() -> Health:
    try:
        ok = ping()
    except Exception:
        ok = False
    return Health(status="ok" if ok else "degraded", database=ok)


@app.get("/sectors", response_model=list[str])
def sectors() -> list[str]:
    return queries.list_sectors()


@app.get("/screener", response_model=list[ScoreRow])
def screener(sector: str | None = None,
             min_overall: float | None = Query(None, ge=0, le=100),
             sort_by: Literal["overall", "profitability", "growth", "financial_health", "valuation",
                              "momentum", "ticker"] = "overall",
             descending: bool = True,
             limit: int = Query(50, ge=1, le=500)) -> list[ScoreRow]:
    return _score_rows(queries.screener(sector, min_overall, sort_by, descending, limit))


@app.get("/companies/{ticker}", response_model=ScoreRow)
def company(ticker: str) -> ScoreRow:
    _require_company(ticker)
    df = queries.screener(limit=500)
    row = df[df["ticker"] == ticker.upper()]
    if row.empty:
        raise HTTPException(status_code=404, detail=f"No scores yet for {ticker}")
    return _score_rows(row)[0]


@app.get("/companies/{ticker}/insight", response_model=Insight)
def insight(ticker: str) -> Insight:
    _require_company(ticker)
    result = get_insight(ticker.upper())
    if result is None:
        raise HTTPException(status_code=404, detail=f"No scores yet for {ticker}")
    return Insight.model_validate(result)


@app.get("/companies/{ticker}/financials")
def financials(ticker: str) -> list[dict]:
    _require_company(ticker)
    return _records(queries.financial_history(ticker.upper()))


@app.get("/companies/{ticker}/prices")
def prices(ticker: str, days: int = Query(365, ge=5, le=1825)) -> list[dict]:
    _require_company(ticker)
    return _records(queries.price_history(ticker.upper(), days))


@app.get("/companies/{ticker}/peers", response_model=list[dict])
def peers(ticker: str, limit: int = Query(10, ge=1, le=50)) -> list[dict]:
    _require_company(ticker)
    return _records(queries.peers(ticker.upper(), limit))


# ---------------------------------------------------------------- snapshot / explore / find / compare
def _snapshot_frame() -> pd.DataFrame:
    return queries.snapshot_all()


@app.get("/industries", response_model=list[str])
def industries(sector: str | None = None) -> list[str]:
    return queries.industries(sector)


@app.get("/explore")
def explore(sector: str | None = None, industry: str | None = None, sizes: list[str] = Query(default=[])) -> list[dict]:
    """All companies in a sector/industry (and optionally size buckets) with key figures."""
    df = _snapshot_frame()
    if sector:
        df = df[df["sector"] == sector]
    if industry:
        df = df[df["industry"] == industry]
    if sizes:
        df = df[df["cap_category"].isin(sizes)]
    return _records(df.sort_values("overall_score", ascending=False, na_position="last"))


@app.post("/find")
def find(request: FindRequest) -> dict:
    """Guided stock finder. Returns matches plus, when nothing matches, hints on which filter is too strict."""
    body = request.model_dump()
    limit = body.pop("limit")
    criteria = Criteria(**body)
    df = _snapshot_frame()
    matches = apply_criteria(df, criteria).sort_values("overall_score", ascending=False, na_position="last")
    return {"count": len(matches), "universe": len(df),
            "matches": _records(matches.head(limit)),
            "hints": diagnose(df, criteria) if matches.empty else []}


@app.get("/presets")
def presets() -> dict:
    return {name: {"description": desc, "criteria": crit.active()} for name, (desc, crit) in PRESETS.items()}


@app.get("/compare")
def compare(a: str, b: str) -> dict:
    df = _snapshot_frame().set_index("ticker", drop=False)
    a, b = a.upper(), b.upper()
    for t in (a, b):
        if t not in df.index:
            raise HTTPException(status_code=404, detail=f"Unknown ticker {t}")
    if a == b:
        raise HTTPException(status_code=422, detail="Pick two different companies")
    result = build_verdict(df.loc[a], df.loc[b])
    return {"a": a, "b": b, "points": result["points"], "tally": result["tally"], "table": result["table"]}


@app.get("/companies/{ticker}/snapshot")
def snapshot(ticker: str) -> dict:
    _require_company(ticker)
    df = _snapshot_frame()
    row = df[df["ticker"] == ticker.upper()]
    if row.empty:
        raise HTTPException(status_code=404, detail=f"No snapshot yet for {ticker}")
    record = _records(row)[0]
    record["metrics"] = {k: describe_metric(k, row.iloc[0].get(k), row.iloc[0]["sector"],
                                            row.iloc[0].get("sector_median_pe"))
                         for k in METRICS if k in row.columns}
    return record


@app.get("/companies/{ticker}/statements")
def statements(ticker: str) -> dict:
    _require_company(ticker)
    return {k: _records(v) for k, v in queries.statements(ticker.upper()).items()}


@app.get("/glossary")
def glossary() -> dict:
    return {"metrics": {k: {"label": m.label, "what": m.what, "tip": m.tip} for k, m in METRICS.items()},
            "terms": TERMS}
