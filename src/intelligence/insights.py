"""Plain-English insights from pillar scores and risk flags (rule-based, deterministic, no LLM).

`build_insight` is a pure function; `get_insight` loads the latest stored scores for a ticker.
All statements are relative to sector peers, never investment advice.
"""
import math

import pandas as pd
from sqlalchemy import text

from config.database import engine

PILLAR_LABELS = {
    "profitability": "Profitability",
    "growth": "Growth",
    "financial_health": "Financial health",
    "valuation": "Valuation (higher = cheaper)",
    "momentum": "Price momentum",
}
STRONG, WEAK = 70, 30

# (flag, sentence). Order = severity order for display.
FLAG_TEXT = {
    "negative_equity": "Liabilities exceed assets (negative shareholder equity), so return-on-equity and "
                       "price-to-book are not meaningful and the balance sheet is treated as high risk.",
    "earnings_spike": "Latest earnings more than doubled while revenue barely grew. That is either a one-off gain "
                      "or a rebound from a very weak year (common in cyclical industries such as steel or oil), and "
                      "it may not repeat. Earnings-based scores were excluded for this reason.",
    "weak_interest_cover": "Operating profit covers interest payments less than 1.5x, leaving little cushion.",
    "high_leverage": "Debt is more than 3x shareholders' equity.",
    "loss_making": "The company reported a net loss in its latest fiscal year.",
    "negative_fcf": "It spent more cash than it generated in its latest fiscal year (negative free cash flow).",
}
SEVERE_FLAGS = {"negative_equity", "earnings_spike", "weak_interest_cover"}


def score_band(score: float | None) -> str:
    if score is None or (isinstance(score, float) and math.isnan(score)):
        return "Not enough reliable data to score"
    for cutoff, label in ((70, "Strong"), (55, "Above average"), (45, "Average"), (30, "Below average")):
        if score >= cutoff:
            return label
    return "Weak"


def _val(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def _tradeoffs(s: dict) -> list[str]:
    p, g, h, v, m = (s.get(k) for k in ("profitability", "growth", "financial_health", "valuation", "momentum"))
    out = []
    if v is not None and g is not None:
        if v >= STRONG and g <= 40:
            out.append("Looks cheap versus peers, but growth is weak - it may be cheap for a reason.")
        if v <= WEAK and g >= STRONG:
            out.append("Growing fast, but the price already reflects it - you are paying a premium.")
    if p is not None and h is not None and p >= STRONG and h <= 40:
        out.append("Highly profitable, but the balance sheet or cash generation is a weak spot.")
    if h is not None and g is not None and h >= STRONG and g <= 40:
        out.append("Financially solid, but growing slower than most peers.")
    if m is not None and v is not None:
        if m >= STRONG and v <= WEAK:
            out.append("The share price has been strong and valuation is now stretched versus peers.")
        if m <= WEAK and v >= STRONG:
            out.append("Out of favour with the market despite an attractive valuation - the market may see risks.")
    return out


def build_insight(ticker: str, company_name: str, sector: str, scores: dict, flags: list[str],
                  piotroski: float | None = None) -> dict:
    """scores: keys profitability, growth, financial_health, valuation, momentum, overall (0-100 or None).
    piotroski: optional 0-9 financial-strength checklist score."""
    scores = {k: _val(v) for k, v in scores.items()}
    overall = scores.get("overall")
    band = score_band(overall)
    pillars = {k: scores.get(k) for k in PILLAR_LABELS}
    ranked = sorted(((k, v) for k, v in pillars.items() if v is not None), key=lambda kv: kv[1], reverse=True)

    strengths = [f"{PILLAR_LABELS[k]}: better than about {v:.0f}% of {sector} peers." for k, v in ranked if v >= STRONG]
    weaknesses = [f"{PILLAR_LABELS[k]}: weaker than about {100 - v:.0f}% of {sector} peers." for k, v in ranked if v <= WEAK]
    piotroski = _val(piotroski)
    if piotroski is not None and piotroski >= 7:
        strengths.append(f"Passes most of the 9 financial-strength checks (Piotroski score {piotroski:.0f}/9): "
                         "profits, cash flow, debt and efficiency are all moving the right way.")
    elif piotroski is not None and piotroski <= 3:
        weaknesses.append(f"Fails most of the 9 financial-strength checks (Piotroski score {piotroski:.0f}/9): "
                          "profits, cash flow, debt or efficiency are deteriorating.")
    missing = [PILLAR_LABELS[k] for k, v in pillars.items() if v is None]
    risks = [FLAG_TEXT[f] for f in FLAG_TEXT if f in flags]

    if overall is None:
        headline = f"{company_name} ({ticker}): not enough reliable data for an overall score."
    else:
        headline = f"{company_name} ({ticker}) scores {overall:.0f}/100 - {band.lower()} versus {sector} peers."
    severe = [f for f in flags if f in SEVERE_FLAGS]
    if severe and overall is not None and overall >= 55:
        headline += " Treat with caution: see risk warnings."

    notes = []
    if overall is not None and len(ranked) <= 3:
        notes.append(f"Low confidence: this score rests on only {len(ranked)} of 5 scoring pillars.")
    if missing:
        notes.append("Not scored (insufficient or unreliable data): " + ", ".join(missing) + ".")
    return {
        "ticker": ticker, "headline": headline, "band": band, "overall": overall, "pillars": pillars,
        "strengths": strengths, "weaknesses": weaknesses, "tradeoffs": _tradeoffs(pillars),
        "risks": risks, "notes": notes,
    }


def format_insight(insight: dict) -> str:
    lines = [insight["headline"], ""]
    for title, key in (("Strengths", "strengths"), ("Weaknesses", "weaknesses"), ("Trade-offs", "tradeoffs"),
                       ("Risk warnings", "risks"), ("Notes", "notes")):
        if insight[key]:
            lines.append(title + ":")
            lines += [f"  - {item}" for item in insight[key]]
            lines.append("")
    lines.append("Scores are relative to sector peers and are not investment advice.")
    return "\n".join(lines)


LATEST_SCORE_QUERY = text("""
    SELECT c.ticker, c.company_name, c.sector, s.profitability_score, s.growth_score, s.financial_health_score,
           s.valuation_score, s.momentum_score, s.overall_score, s.risk_flags, s.piotroski_f, s.score_date
    FROM company_scores s JOIN companies c USING (company_id)
    WHERE c.ticker = :ticker
    ORDER BY s.score_date DESC LIMIT 1;
""")


def get_insight(ticker: str) -> dict | None:
    with engine.connect() as conn:
        row = conn.execute(LATEST_SCORE_QUERY, {"ticker": ticker}).mappings().first()
    if row is None:
        return None
    scores = {"profitability": row["profitability_score"], "growth": row["growth_score"],
              "financial_health": row["financial_health_score"], "valuation": row["valuation_score"],
              "momentum": row["momentum_score"], "overall": row["overall_score"]}
    scores = {k: None if v is None else float(v) for k, v in scores.items()}
    flags = [f for f in (row["risk_flags"] or "").split(";") if f]
    piotroski = None if row["piotroski_f"] is None else float(row["piotroski_f"])
    return build_insight(row["ticker"], row["company_name"], row["sector"], scores, flags, piotroski)
