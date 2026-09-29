"""Plain-English metric explanations and traffic-light ratings for non-finance users.

`describe_metric` turns a raw number into (rating, one-sentence meaning). Thresholds are broad rules of thumb,
not laws: they differ by industry, so callers should show them next to sector medians when available.
"""
import math
from dataclasses import dataclass

GOOD, OK, POOR, NEUTRAL, NA = "good", "ok", "poor", "neutral", "na"
FINANCIAL = "Financial Services"


@dataclass(frozen=True)
class Metric:
    label: str
    unit: str            # 'pct' (stored as fraction), 'pct_points' (already a %), 'x', 'rs', 'score', 'cr'
    what: str            # what it is, in one plain sentence
    direction: str       # 'higher' better, 'lower' better, 'none'
    good: float | None = None
    poor: float | None = None
    fin_good: float | None = None   # override thresholds for banks/insurers/lenders
    fin_poor: float | None = None
    tip: str = ""


METRICS: dict[str, Metric] = {
    "market_cap": Metric("Market cap", "cr", "What the whole company costs on the stock market (share price x number of shares).", "none",
                         tip="Bigger companies are usually steadier; smaller ones can grow faster but swing more."),
    "pe_ratio": Metric("P/E ratio", "x", "How many rupees you pay for every Rs 1 of the company's yearly profit.", "lower", 15, 30,
                       tip="Lower means cheaper, but a low P/E can also mean the market expects trouble. Compare with the sector average."),
    "pb_ratio": Metric("P/B ratio", "x", "Price compared with the company's net worth on paper (its assets minus what it owes).", "lower", 2, 6,
                       fin_good=1.5, fin_poor=3.5, tip="Most useful for banks and lenders, whose value is mostly on the balance sheet."),
    "ev_ebitda": Metric("EV/EBITDA", "x", "Like P/E, but it also counts the company's debt, so companies with different debt levels can be compared.", "lower", 8, 16,
                        tip="Not meaningful for banks."),
    "fcf_yield": Metric("Free cash flow yield", "pct", "Real cash left over each year (after running the business) as a % of the company's price.", "higher", 0.05, 0.02,
                        tip="Like the interest rate the business pays you in cash. Compare it with a bank deposit rate."),
    "eps": Metric("EPS (earnings per share)", "rs", "Yearly profit divided by the number of shares: the profit 'belonging' to one share.", "none"),
    "book_value_ps": Metric("Book value per share", "rs", "What one share would get if the company sold everything and paid all its debts (on paper).", "none"),
    "roe": Metric("ROE", "pct", "Yearly profit per Rs 100 of shareholders' money invested in the business.", "higher", 0.15, 0.10,
                  fin_good=0.13, fin_poor=0.09, tip="Beating a fixed deposit (about 7%) is the minimum; 15%+ is strong."),
    "roce": Metric("ROCE", "pct", "Yearly operating profit per Rs 100 of ALL money (owners' + borrowed) used in the business.", "higher", 0.15, 0.10,
                   tip="Shows how well the business uses everything it has, including loans."),
    "roa": Metric("ROA", "pct", "Yearly profit per Rs 100 of everything the company owns.", "higher", 0.08, 0.03,
                  fin_good=0.012, fin_poor=0.006),
    "debt_to_equity": Metric("Debt to equity", "x", "Rupees borrowed for every Rs 1 of shareholders' money.", "lower", 0.5, 1.5,
                             tip="Above 1.5 means the company relies heavily on lenders. Not applicable to banks."),
    "net_debt_ebitda": Metric("Net debt / EBITDA", "x", "About how many years of core earnings it would take to repay all debt (after using its cash).", "lower", 1, 3,
                              tip="Below 0 means it has more cash than debt."),
    "interest_coverage": Metric("Interest coverage", "x", "How many times yearly operating profit can pay the yearly interest bill.", "higher", 5, 2,
                                tip="Below 2 leaves little room for a bad year."),
    "current_ratio": Metric("Current ratio", "x", "Money coming in soon versus bills due soon. Above 1 means it can pay near-term bills.", "higher", 1.5, 1.0),
    "gross_margin": Metric("Gross margin", "pct", "Out of every Rs 100 of sales, what is left after the direct cost of making the product.", "higher", 0.40, 0.20),
    "operating_margin": Metric("Operating margin", "pct", "Out of every Rs 100 of sales, what is left after all running costs (before interest and tax).", "higher", 0.20, 0.08),
    "net_margin": Metric("Net profit margin", "pct", "Out of every Rs 100 of sales, the profit that finally remains.", "higher", 0.15, 0.05,
                         fin_good=0.20, fin_poor=0.10, tip="Varies a lot by industry: supermarkets earn thin margins, software firms fat ones."),
    "revenue_growth_yoy": Metric("Sales growth (1 year)", "pct", "How much bigger sales are than a year ago.", "higher", 0.15, 0.05),
    "revenue_cagr_3y": Metric("Sales growth (3-year avg)", "pct", "Average yearly growth in sales over up to three years - steadier than one year.", "higher", 0.12, 0.05),
    "net_income_growth_yoy": Metric("Profit growth (1 year)", "pct", "How much bigger profit is than a year ago.", "higher", 0.15, 0.0),
    "piotroski_f": Metric("Strength check (0-9)", "score", "A 9-question health checklist (profit, cash, debt, efficiency trends). More 'yes' answers is better.", "higher", 7, 3,
                          tip="7-9 strong, 4-6 average, 0-3 weak."),
    "rsi_14": Metric("RSI (14-day)", "score", "A 0-100 gauge of how fast the price has moved recently. Above 70 = risen very fast, below 30 = fallen very fast.", "none"),
    "volatility_30": Metric("Volatility", "pct", "How wildly the price swings (yearly equivalent of the last 30 days).", "lower", 0.25, 0.40,
                            tip="Under 25% is calm; over 40% can be a rollercoaster."),
    "pct_from_high_52w": Metric("Distance from 52-week high", "pct_points", "How far today's price is below the highest price of the last year.", "none"),
    "overall_score": Metric("Overall score", "score", "Our 0-100 summary of how the company compares with same-sector peers.", "higher", 65, 35),
}

TERMS: dict[str, str] = {
    "Sector / industry": "A sector is a broad group (e.g. Technology); an industry is a narrower group inside it (e.g. Software).",
    "Large / mid / small cap": "Company size by market cap. Large caps (about Rs 90,000 crore and above) are the biggest and usually steadiest; "
                               "mid caps (Rs 30,000-90,000 crore) can grow faster with more risk; small caps are the smallest and swing the most.",
    "Crore": "An Indian unit: 1 crore = 10 million. Rs 1,000 crore = Rs 10 billion.",
    "52-week high / low": "The highest and lowest prices of the last year.",
    "Moving average (50/200-day)": "The average price over the last 50 or 200 trading days. A price above its 200-day average is called an uptrend.",
    "Percentile score": "Our scores rank a company against same-sector peers: 80 means better than about 80% of them.",
    "Risk warning": "A red flag such as negative shareholder equity, a one-off profit jump, or heavy debt. Check these before trusting any score.",
}


def is_missing(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def format_value(key: str, value) -> str:
    """Human-readable value: percentages as %, market cap in Rs crore, ratios as 'x'."""
    m = METRICS.get(key)
    if m is None or is_missing(value):
        return "n/a"
    v = float(value)
    if m.unit == "pct":
        return f"{v * 100:.1f}%"
    if m.unit == "pct_points":
        return f"{v:.1f}%"
    if m.unit == "x":
        return f"{v:.1f}x"
    if m.unit == "rs":
        return f"Rs {v:,.1f}"
    if m.unit == "cr":
        cr = v / 1e7
        return f"Rs {cr / 100000:.2f} lakh crore" if cr >= 100000 else f"Rs {cr:,.0f} crore"
    return f"{v:.0f}" if key in ("piotroski_f", "overall_score") else f"{v:.1f}"


def rate(key: str, value, sector: str | None = None) -> str:
    m = METRICS.get(key)
    if m is None or is_missing(value) or m.direction == "none":
        return NA if m is None or is_missing(value) else NEUTRAL
    good, poor = m.good, m.poor
    if sector == FINANCIAL and m.fin_good is not None:
        good, poor = m.fin_good, m.fin_poor
    v = float(value)
    if m.direction == "higher":
        return GOOD if v >= good else (POOR if v < poor else OK)
    return GOOD if v <= good else (POOR if v > poor else OK)


def describe_metric(key: str, value, sector: str | None = None, sector_median_pe: float | None = None) -> dict:
    """{label, value_text, rating, sentence, what, tip} for display next to a number."""
    m = METRICS[key]
    rating = rate(key, value, sector)
    text = format_value(key, value)
    sentence = m.what

    if is_missing(value):
        sentence = "Not available - " + ("this measure does not apply to banks and lenders." if sector == FINANCIAL
                                          and key in ("debt_to_equity", "net_debt_ebitda", "interest_coverage",
                                                      "current_ratio", "ev_ebitda", "gross_margin", "roce")
                                          else "usually because the company has losses or the data is missing.")
    elif key == "pe_ratio":
        sentence = f"You pay Rs {float(value):.1f} for every Rs 1 of yearly profit."
        if sector_median_pe and not is_missing(sector_median_pe):
            rel = float(value) / float(sector_median_pe)
            comparison = ("cheaper than" if rel < 0.9 else "pricier than" if rel > 1.1 else "in line with")
            sentence += f" That is {comparison} the typical P/E of {float(sector_median_pe):.1f} in its sector."
    elif key == "roe":
        sentence = f"Earns Rs {float(value) * 100:.0f} a year for every Rs 100 of shareholders' money."
    elif key == "debt_to_equity":
        sentence = f"Borrowed Rs {float(value):.1f} for every Rs 1 of shareholders' money."
    elif key == "net_debt_ebitda":
        v = float(value)
        sentence = ("It holds more cash than debt." if v < 0 else
                    f"About {v:.1f} years of core earnings would repay its debt.")
    elif key == "interest_coverage":
        sentence = f"Operating profit covers the interest bill {float(value):.1f} times."
    elif key == "rsi_14":
        v = float(value)
        sentence = ("The price has risen very fast lately and may pause." if v > 70 else
                    "The price has fallen very fast lately: could be a bargain or a warning sign." if v < 30 else
                    "The price is moving at a normal pace.")
        rating = POOR if v > 70 else (OK if v < 30 else NEUTRAL)
    elif key == "pct_from_high_52w":
        sentence = f"Trading {abs(float(value)):.0f}% below its 52-week high." if float(value) < -0.5 else "At or near its 52-week high."
    return {"label": m.label, "value_text": text, "rating": rating, "sentence": sentence, "what": m.what, "tip": m.tip}


def rating_emoji(rating: str) -> str:
    return {GOOD: "\U0001F7E2", OK: "\U0001F7E1", POOR: "\U0001F534", NEUTRAL: "⚪", NA: "➖"}.get(rating, "")
