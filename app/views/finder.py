"""Guided stock finder: presets + plain-language filters."""
import pandas as pd
import streamlit as st

from app import ui
from src.intelligence.screening import PRESETS, Criteria, apply_criteria, diagnose, reasons

# key -> default. A slider left at its default means "Any" (filter inactive).
DEFAULTS = {
    "fk_sizes": [], "fk_sectors": [], "fk_industries": [], "fk_pe": (0, 100), "fk_pb": 15.0, "fk_roe": 0,
    "fk_roce": 0, "fk_de": 3.0, "fk_growth": -10, "fk_margin": 0, "fk_fcf": 0, "fk_pio": 0, "fk_score": 0,
    "fk_profit": False, "fk_warn": True,
}


def to_criteria() -> Criteria:
    s = st.session_state
    lo, hi = s["fk_pe"]
    return Criteria(
        sizes=s["fk_sizes"], sectors=s["fk_sectors"], industries=s["fk_industries"],
        pe_min=lo if lo > 0 else None, pe_max=hi if hi < 100 else None,
        pb_max=s["fk_pb"] if s["fk_pb"] < 15 else None,
        roe_min=s["fk_roe"] or None, roce_min=s["fk_roce"] or None,
        de_max=s["fk_de"] if s["fk_de"] < 3 else None,
        revenue_growth_min=s["fk_growth"] if s["fk_growth"] > -10 else None,
        net_margin_min=s["fk_margin"] or None, fcf_yield_min=s["fk_fcf"] or None,
        piotroski_min=s["fk_pio"] or None, score_min=s["fk_score"] or None,
        profitable_only=s["fk_profit"], avoid_warnings=s["fk_warn"])


def apply_preset(name: str) -> None:
    reset()
    c = PRESETS[name][1]
    s = st.session_state
    s["fk_sizes"], s["fk_profit"], s["fk_warn"] = list(c.sizes), c.profitable_only, c.avoid_warnings
    if c.pe_max is not None:
        s["fk_pe"] = (int(c.pe_min or 0), int(c.pe_max))
    # Slider value types must match their bounds (int vs float) or Streamlit raises.
    for key, val, cast in (("fk_roe", c.roe_min, int), ("fk_roce", c.roce_min, int), ("fk_de", c.de_max, float),
                           ("fk_growth", c.revenue_growth_min, int), ("fk_pio", c.piotroski_min, int),
                           ("fk_score", c.score_min, int)):
        if val is not None:
            s[key] = cast(val)
    s["fk_preset"] = name


def reset() -> None:
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state["fk_preset"] = None


def render() -> None:
    df = ui.snapshot()
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(k, v)
    st.session_state.setdefault("fk_preset", None)

    ui.page_header("Find stocks", "Tell us what matters to you. Leave anything you do not care about on Any - only the "
                   "filters you change are applied. Not sure? Start with a ready-made idea.")

    cols = st.columns(3)
    for i, (name, (desc, _)) in enumerate(PRESETS.items()):
        with cols[i % 3], st.container(border=True):
            st.markdown(f"**{name}**")
            st.caption(desc)
            st.button("Use this", key=f"preset_{i}", on_click=apply_preset, args=(name,))
    if st.session_state["fk_preset"]:
        st.info(f"Using the **{st.session_state['fk_preset']}** idea. Adjust anything below to fine-tune it.")

    st.subheader("1. What kind of company?")
    a, b, c = st.columns(3)
    a.multiselect("Company size", ["Large", "Mid", "Small"], key="fk_sizes", placeholder="Any size", help=ui.SIZE_HELP)
    sectors = sorted(df["sector"].dropna().unique())
    b.multiselect("Sector (broad group)", sectors, key="fk_sectors", placeholder="Any sector",
                  help="Banks, Technology, Healthcare and so on.")
    pool = df[df["sector"].isin(st.session_state["fk_sectors"])] if st.session_state["fk_sectors"] else df
    industries = sorted(x for x in pool["industry"].dropna().unique() if x != "Unknown")
    st.session_state["fk_industries"] = [i for i in st.session_state["fk_industries"] if i in industries]
    c.multiselect("Industry (specific business)", industries, key="fk_industries", placeholder="Any industry",
                  help="A narrower group inside the sector, e.g. Software inside Technology.")

    st.subheader("2. How expensive should it be?")
    a, b = st.columns(2)
    a.slider("P/E ratio range", 0, 100, key="fk_pe",
             help="P/E = rupees you pay for every Re 1 of yearly profit. Under ~15 is cheap, 15-30 fair, above 30 "
                  "pricey (varies by industry). Left at 0-100 = Any.")
    b.slider("P/B ratio - at most", 0.0, 15.0, key="fk_pb", step=0.5,
             help="Price compared with what the company owns on paper. Under 2 is modest. 15 = Any.")

    st.subheader("3. How well does it earn?")
    a, b, c = st.columns(3)
    a.slider("ROE - at least (%)", 0, 40, key="fk_roe",
             help="Yearly profit for every Rs 100 of shareholders' money. Above 15% is strong. 0 = Any.")
    b.slider("ROCE - at least (%)", 0, 40, key="fk_roce",
             help="Like ROE but counts borrowed money too. Above 15% is strong. 0 = Any.")
    c.slider("Net profit margin - at least (%)", 0, 40, key="fk_margin",
             help="Profit kept from every Rs 100 of sales. Varies a lot by industry. 0 = Any.")

    st.subheader("4. Growth and safety")
    a, b, c = st.columns(3)
    a.slider("Sales growth - at least (%)", -10, 50, key="fk_growth",
             help="How much bigger sales are than last year. -10 = Any.")
    b.slider("Debt to equity - at most", 0.0, 3.0, key="fk_de", step=0.1,
             help="Rupees borrowed per Re 1 of shareholders' money. Under 0.5 is low debt. 3.0 = Any. Banks are "
                  "exempt because lending is their business.")
    c.slider("Strength check - at least (0-9)", 0, 9, key="fk_pio",
             help="A 9-question health checklist. 7+ is strong. 0 = Any.")
    a, b = st.columns(2)
    a.slider("Cash yield - at least (%)", 0, 15, key="fk_fcf",
             help="Real cash left over each year as a % of the company's price. 0 = Any.")
    b.slider("Our overall score - at least", 0, 100, key="fk_score",
             help="Our 0-100 score versus sector peers. 0 = Any.")
    a, b = st.columns(2)
    a.checkbox("Only companies that made a profit last year", key="fk_profit")
    b.checkbox("Hide companies with red-flag warnings", key="fk_warn",
               help="Hides negative equity, one-off profit jumps, heavy debt, losses.")

    st.button("Reset all filters", on_click=reset)
    st.divider()

    criteria = to_criteria()
    matches = apply_criteria(df, criteria)
    if criteria.active():
        st.caption("Active filters: " + "; ".join(f"{k.replace('_', ' ')} = {v}" for k, v in criteria.active().items()))

    if matches.empty:
        st.warning("No company matches all of these at once. Your filters are too strict together.")
        st.markdown("**Try relaxing the strictest one first:**")
        for hint in diagnose(df, criteria)[:4]:
            st.markdown(f"- {hint}")
        return

    sort = st.selectbox("Show best first by", ["Overall score", "Cheapest (lowest P/E)", "Highest ROE",
                                               "Fastest sales growth", "Biggest company"])
    order = {"Overall score": ("overall_score", False), "Cheapest (lowest P/E)": ("pe_ratio", True),
             "Highest ROE": ("roe", False), "Fastest sales growth": ("revenue_growth_yoy", False),
             "Biggest company": ("market_cap", False)}[sort]
    matches = matches.sort_values(order[0], ascending=order[1], na_position="last")
    st.subheader(f"{len(matches)} companies match")
    view = pd.DataFrame({
        "Company": matches["company_name"], "Ticker": matches["ticker"], "Sector": matches["sector"],
        "Size": matches["cap_category"], "Price (Rs)": matches["last_close"].round(1),
        "Market cap (Rs cr)": matches["market_cap"] / ui.CRORE, "P/E": matches["pe_ratio"].round(1),
        "ROE %": (matches["roe"] * 100).round(0), "Debt/Equity": matches["debt_to_equity"].round(2),
        "Score": matches["overall_score"],
        "Why it matched": [", ".join(reasons(r, criteria)) for _, r in matches.iterrows()],
        "Watch out": matches["risk_flags"].map(ui.pretty_flags),
    })
    ui.clickable_table(view, matches["ticker"].tolist(), "finder_results", column_config={
        "Market cap (Rs cr)": st.column_config.NumberColumn(format="%,.0f"),
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
    st.download_button("Download these results (CSV)", view.to_csv(index=False), "matching_stocks.csv", "text/csv")
    ui.disclaimer()
