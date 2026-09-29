"""Guided stock finder: user-friendly criteria, presets, 'why it matched' reasons and help for empty results.

Percent inputs are in human units (ROE 15 means 15%); the snapshot stores them as fractions (0.15).
Missing values never pass an active filter, except debt filters for banks/lenders (not applicable to them).
"""
from dataclasses import dataclass, field, fields

import numpy as np
import pandas as pd

FINANCIAL = "Financial Services"
SIZES = ["Large", "Mid", "Small"]


@dataclass
class Criteria:
    sizes: list[str] = field(default_factory=list)       # subset of SIZES; empty = any
    sectors: list[str] = field(default_factory=list)
    industries: list[str] = field(default_factory=list)
    pe_min: float | None = None
    pe_max: float | None = None
    pb_max: float | None = None
    roe_min: float | None = None            # percent
    roce_min: float | None = None           # percent
    de_max: float | None = None             # times
    revenue_growth_min: float | None = None  # percent (1-year)
    net_margin_min: float | None = None     # percent
    fcf_yield_min: float | None = None      # percent
    piotroski_min: float | None = None
    score_min: float | None = None
    profitable_only: bool = False
    avoid_warnings: bool = False

    def active(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)
                if getattr(self, f.name) not in (None, [], False)}


PRESETS: dict[str, tuple[str, Criteria]] = {
    "Steady giants": ("Big, established, profitable companies with modest debt. Usually the calmer ride.",
                      Criteria(sizes=["Large"], roe_min=15, de_max=1, profitable_only=True, avoid_warnings=True)),
    "Cheap and profitable": ("Priced low relative to profits, and the profits are real and healthy.",
                             Criteria(pe_max=15, roe_min=12, profitable_only=True, avoid_warnings=True)),
    "Fast growers": ("Sales growing 15%+ a year and making money. Often priced higher and swing more.",
                     Criteria(revenue_growth_min=15, profitable_only=True)),
    "Low debt, sleep well": ("Companies that borrow little, so a bad year is less likely to hurt.",
                             Criteria(de_max=0.3, roe_min=10, profitable_only=True, avoid_warnings=True)),
    "Quality compounders": ("High returns on money invested, strong health checklist, no red flags.",
                            Criteria(roe_min=18, roce_min=18, piotroski_min=6, avoid_warnings=True)),
    "Top-rated by our score": ("Companies scoring 65+ overall versus their sector peers.",
                               Criteria(score_min=65)),
}

# (field, human label, mask function) - masks return True for rows that PASS.
def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce") if col in df else pd.Series(np.nan, index=df.index)


def _filters(c: Criteria) -> list[tuple[str, str, callable]]:
    steps = []
    fin = lambda df: df["sector"].eq(FINANCIAL)
    if c.sizes:
        steps.append(("sizes", f"Company size: {', '.join(c.sizes)}", lambda df: df["cap_category"].isin(c.sizes)))
    if c.sectors:
        steps.append(("sectors", f"Sector: {', '.join(c.sectors)}", lambda df: df["sector"].isin(c.sectors)))
    if c.industries:
        steps.append(("industries", f"Industry: {', '.join(c.industries)}", lambda df: df["industry"].isin(c.industries)))
    if c.pe_min is not None:
        steps.append(("pe_min", f"P/E at least {c.pe_min:g}", lambda df: _num(df, "pe_ratio") >= c.pe_min))
    if c.pe_max is not None:
        steps.append(("pe_max", f"P/E at most {c.pe_max:g}", lambda df: _num(df, "pe_ratio") <= c.pe_max))
    if c.pb_max is not None:
        steps.append(("pb_max", f"P/B at most {c.pb_max:g}", lambda df: _num(df, "pb_ratio") <= c.pb_max))
    if c.roe_min is not None:
        steps.append(("roe_min", f"ROE at least {c.roe_min:g}%", lambda df: _num(df, "roe") * 100 >= c.roe_min))
    if c.roce_min is not None:
        steps.append(("roce_min", f"ROCE at least {c.roce_min:g}%", lambda df: _num(df, "roce") * 100 >= c.roce_min))
    if c.de_max is not None:
        steps.append(("de_max", f"Debt/equity at most {c.de_max:g} (banks exempt)",
                      lambda df: (_num(df, "debt_to_equity") <= c.de_max) | fin(df)))
    if c.revenue_growth_min is not None:
        steps.append(("revenue_growth_min", f"Sales growth at least {c.revenue_growth_min:g}%",
                      lambda df: _num(df, "revenue_growth_yoy") * 100 >= c.revenue_growth_min))
    if c.net_margin_min is not None:
        steps.append(("net_margin_min", f"Net margin at least {c.net_margin_min:g}%",
                      lambda df: _num(df, "net_margin") * 100 >= c.net_margin_min))
    if c.fcf_yield_min is not None:
        steps.append(("fcf_yield_min", f"Free cash flow yield at least {c.fcf_yield_min:g}%",
                      lambda df: _num(df, "fcf_yield") * 100 >= c.fcf_yield_min))
    if c.piotroski_min is not None:
        steps.append(("piotroski_min", f"Strength check at least {c.piotroski_min:g}/9 (banks exempt)",
                      lambda df: (_num(df, "piotroski_f") >= c.piotroski_min) | fin(df)))
    if c.score_min is not None:
        steps.append(("score_min", f"Overall score at least {c.score_min:g}",
                      lambda df: _num(df, "overall_score") >= c.score_min))
    if c.profitable_only:
        steps.append(("profitable_only", "Made a profit last year", lambda df: _num(df, "eps") > 0))
    if c.avoid_warnings:
        steps.append(("avoid_warnings", "No risk warnings", lambda df: df["risk_flags"].isna()
                      | df["risk_flags"].astype(str).str.fullmatch(r"(negative_fcf)?")))
    return steps


def apply_criteria(df: pd.DataFrame, c: Criteria) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)
    for _, _, fn in _filters(c):
        mask &= fn(df).fillna(False)
    return df[mask]


def diagnose(df: pd.DataFrame, c: Criteria) -> list[str]:
    """Human help: how many companies each filter alone would leave, most restrictive first."""
    steps = _filters(c)
    counts = sorted(((label, int(fn(df).fillna(False).sum())) for _, label, fn in steps), key=lambda x: x[1])
    return [f"'{label}' alone leaves {n} of {len(df)} companies" for label, n in counts]


def reasons(row: pd.Series, c: Criteria) -> list[str]:
    """Short 'why it matched' bullets built from the values that satisfied the active filters."""
    out = []
    g = lambda k: row.get(k)
    ok = lambda v: v is not None and not pd.isna(v)
    if c.sizes and ok(g("cap_category")):
        out.append(f"{g('cap_category')}-cap company")
    if (c.pe_min is not None or c.pe_max is not None) and ok(g("pe_ratio")):
        out.append(f"P/E {float(g('pe_ratio')):.1f}")
    if c.pb_max is not None and ok(g("pb_ratio")):
        out.append(f"P/B {float(g('pb_ratio')):.1f}")
    if c.roe_min is not None and ok(g("roe")):
        out.append(f"ROE {float(g('roe')) * 100:.0f}%")
    if c.roce_min is not None and ok(g("roce")):
        out.append(f"ROCE {float(g('roce')) * 100:.0f}%")
    if c.de_max is not None:
        out.append(f"debt/equity {float(g('debt_to_equity')):.1f}" if ok(g("debt_to_equity")) else "not debt-driven (bank/lender)")
    if c.revenue_growth_min is not None and ok(g("revenue_growth_yoy")):
        out.append(f"sales +{float(g('revenue_growth_yoy')) * 100:.0f}%")
    if c.net_margin_min is not None and ok(g("net_margin")):
        out.append(f"net margin {float(g('net_margin')) * 100:.0f}%")
    if c.fcf_yield_min is not None and ok(g("fcf_yield")):
        out.append(f"cash yield {float(g('fcf_yield')) * 100:.1f}%")
    if c.piotroski_min is not None and ok(g("piotroski_f")):
        out.append(f"strength {float(g('piotroski_f')):.0f}/9")
    if c.score_min is not None and ok(g("overall_score")):
        out.append(f"score {float(g('overall_score')):.0f}")
    return out
