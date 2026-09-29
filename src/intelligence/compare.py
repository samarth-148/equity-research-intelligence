"""Side-by-side comparison of two companies with a plain-English verdict."""
import pandas as pd

from src.intelligence.glossary import METRICS, format_value, is_missing

FINANCIAL = "Financial Services"

# group -> [(metric key, direction)]. direction: 'higher' / 'lower' better, 'none' = informational only.
GROUPS: dict[str, list[tuple[str, str]]] = {
    "Size & price": [("market_cap", "none"), ("pct_from_high_52w", "none"), ("rsi_14", "none")],
    "Valuation (is it cheap?)": [("pe_ratio", "lower"), ("pb_ratio", "lower"), ("ev_ebitda", "lower"),
                                 ("fcf_yield", "higher")],
    "Profitability": [("roe", "higher"), ("roce", "higher"), ("net_margin", "higher"), ("operating_margin", "higher")],
    "Growth": [("revenue_growth_yoy", "higher"), ("revenue_cagr_3y", "higher"), ("net_income_growth_yoy", "higher")],
    "Safety": [("debt_to_equity", "lower"), ("net_debt_ebitda", "lower"), ("interest_coverage", "higher"),
               ("current_ratio", "higher"), ("piotroski_f", "higher"), ("volatility_30", "lower")],
}
PILLARS = [("profitability_score", "profitability"), ("growth_score", "growth"),
           ("financial_health_score", "financial health"), ("valuation_score", "valuation (cheapness)"),
           ("momentum_score", "price momentum")]
CLOSE = 0.02  # relative difference below which two values are called level


def _winner(a, b, direction: str) -> str | None:
    if direction == "none" or is_missing(a) or is_missing(b) or pd.isna(a) or pd.isna(b):
        return None
    a, b = float(a), float(b)
    if abs(a - b) <= CLOSE * max(abs(a), abs(b), 1e-9):
        return "tie"
    better_a = a > b if direction == "higher" else a < b
    return "a" if better_a else "b"


def compare_table(a: pd.Series, b: pd.Series) -> list[dict]:
    rows = []
    for group, items in GROUPS.items():
        for key, direction in items:
            va, vb = a.get(key), b.get(key)
            rows.append({"group": group, "key": key, "label": METRICS[key].label,
                         "a": format_value(key, va), "b": format_value(key, vb),
                         "winner": _winner(va, vb, direction)})
    return rows


def _name(row: pd.Series) -> str:
    return str(row.get("company_name") or row.get("ticker"))


def verdict(a: pd.Series, b: pd.Series) -> dict:
    """{'points': [...sentences], 'tally': {'a': n, 'b': n, 'tie': n}, 'a_name', 'b_name'}"""
    na, nb = _name(a), _name(b)
    table = compare_table(a, b)
    tally = {"a": 0, "b": 0, "tie": 0}
    for r in table:
        if r["winner"]:
            tally[r["winner"]] += 1
    pts = []

    if a.get("sector") != b.get("sector"):
        pts.append(f"Heads-up: {na} is in {a.get('sector')} and {nb} is in {b.get('sector')}. Margins, debt and "
                   "P/E are normal at different levels in different industries, so treat this as a rough comparison.")
    elif FINANCIAL in (a.get("sector"), b.get("sector")):
        pts.append("Both are banks/lenders/insurers, so debt, EBITDA and cash-flow measures are not meaningful; "
                   "focus on ROE, P/B, growth and net margin.")

    ma, mb = a.get("market_cap"), b.get("market_cap")
    if not is_missing(ma) and not is_missing(mb) and pd.notna(ma) and pd.notna(mb):
        big, small = (na, nb) if float(ma) >= float(mb) else (nb, na)
        ratio = max(float(ma), float(mb)) / max(min(float(ma), float(mb)), 1)
        pts.append(f"{big} is the larger company ({ratio:.1f}x the market value of {small}); larger firms tend to "
                   "be steadier, smaller ones can move faster.")

    for col, label in PILLARS:
        sa, sb = a.get(col), b.get(col)
        if pd.isna(sa) or pd.isna(sb):
            continue
        sa, sb = float(sa), float(sb)
        if abs(sa - sb) < 10:
            continue
        lead, lag = (na, nb) if sa > sb else (nb, na)
        pts.append(f"{lead} is stronger on {label} ({max(sa, sb):.0f} vs {min(sa, sb):.0f} out of 100).")

    pe_a, pe_b = a.get("pe_ratio"), b.get("pe_ratio")
    if pd.notna(pe_a) and pd.notna(pe_b):
        cheap, dear = (na, nb) if float(pe_a) < float(pe_b) else (nb, na)
        pts.append(f"{cheap} is cheaper on P/E ({min(float(pe_a), float(pe_b)):.1f} vs {max(float(pe_a), float(pe_b)):.1f}). "
                   "Cheaper is not automatically better: check whether the higher-priced one grows or earns more.")

    for row, n in ((a, na), (b, nb)):
        raw = row.get("risk_flags")
        flags = [] if is_missing(raw) or pd.isna(raw) else [f for f in str(raw).split(";") if f and f != "negative_fcf"]
        if flags:
            pts.append(f"Caution on {n}: " + ", ".join(f.replace("_", " ") for f in flags) + ".")

    oa, ob = a.get("overall_score"), b.get("overall_score")
    if pd.notna(oa) and pd.notna(ob):
        if abs(float(oa) - float(ob)) < 5:
            pts.append(f"On our overall score they are about level ({float(oa):.0f} vs {float(ob):.0f}).")
        else:
            lead = na if float(oa) > float(ob) else nb
            pts.append(f"On our overall score {lead} is ahead ({max(float(oa), float(ob)):.0f} vs "
                       f"{min(float(oa), float(ob)):.0f}), but the best pick depends on what you want: safety, "
                       "growth or a low price.")
    return {"points": pts, "tally": tally, "a_name": na, "b_name": nb, "table": table}
