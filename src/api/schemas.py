"""Pydantic v2 response models."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Pillars(BaseModel):
    profitability: float | None = Field(None, ge=0, le=100)
    growth: float | None = Field(None, ge=0, le=100)
    financial_health: float | None = Field(None, ge=0, le=100)
    valuation: float | None = Field(None, ge=0, le=100)
    momentum: float | None = Field(None, ge=0, le=100)


class ScoreRow(BaseModel):
    ticker: str
    company_name: str
    sector: str
    industry: str | None = None
    score_date: date | None = None
    overall_score: float | None = None
    profitability_score: float | None = None
    growth_score: float | None = None
    financial_health_score: float | None = None
    valuation_score: float | None = None
    momentum_score: float | None = None
    pillars_available: int | None = None
    piotroski_f: float | None = None
    risk_flags: list[str] = []


class Insight(BaseModel):
    ticker: str
    headline: str
    band: str
    overall: float | None
    pillars: Pillars
    strengths: list[str]
    weaknesses: list[str]
    tradeoffs: list[str]
    risks: list[str]
    notes: list[str]
    disclaimer: str = "Scores are relative to sector peers and are not investment advice."


class Health(BaseModel):
    status: str
    database: bool


class FindRequest(BaseModel):
    """Stock-finder criteria. Percent fields are plain percentages (ROE 15 = 15%)."""
    sizes: list[Literal["Large", "Mid", "Small"]] = []
    sectors: list[str] = []
    industries: list[str] = []
    pe_min: float | None = None
    pe_max: float | None = None
    pb_max: float | None = None
    roe_min: float | None = None
    roce_min: float | None = None
    de_max: float | None = None
    revenue_growth_min: float | None = None
    net_margin_min: float | None = None
    fcf_yield_min: float | None = None
    piotroski_min: float | None = Field(None, ge=0, le=9)
    score_min: float | None = Field(None, ge=0, le=100)
    profitable_only: bool = False
    avoid_warnings: bool = False
    limit: int = Field(100, ge=1, le=500)
