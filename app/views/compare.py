"""Compare two companies side by side with a plain-English verdict."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from src.intelligence.compare import GROUPS, verdict


def rebased_prices(a: str, b: str, names: dict[str, str]) -> go.Figure:
    fig = go.Figure()
    for t in (a, b):
        p = ui.cached("price_history", t, 365)
        if not p.empty:
            fig.add_scatter(x=p["trade_date"], y=p["close_price"] / p["close_price"].iloc[0] * 100, name=names[t])
    fig.update_layout(height=340, margin={"t": 10}, yaxis_title="Price, start of year = 100", legend={"orientation": "h"})
    return fig


def yearly_bars(a: str, b: str, names: dict[str, str], column: str, title: str) -> go.Figure:
    fig = go.Figure()
    for t in (a, b):
        h = ui.cached("financial_history", t).dropna(subset=[column])
        fig.add_bar(x=[f"FY{y}" for y in h["fiscal_year"]], y=h[column] / ui.CRORE, name=names[t])
    fig.update_layout(barmode="group", title=title, height=320, margin={"t": 40}, yaxis_title="Rs crore")
    return fig


def render() -> None:
    df = ui.snapshot()
    ui.page_header("Compare two companies", "Pick any two. Comparing companies from the same industry gives the fairest answer.")
    tickers = df["ticker"].tolist()
    default_a = st.session_state.get("cmp_a", tickers[0])
    default_b = st.session_state.get("cmp_b", tickers[1])
    c1, c2 = st.columns(2)
    with c1:
        a = ui.company_picker("First company", "cmp_a", df, default_a)
    with c2:
        b = ui.company_picker("Second company", "cmp_b", df, default_b)
    if a == b:
        st.warning("Please choose two different companies.")
        return

    ra, rb = df[df["ticker"] == a].iloc[0], df[df["ticker"] == b].iloc[0]
    names = {a: ra["company_name"], b: rb["company_name"]}
    result = verdict(ra, rb)

    for col, r in zip(st.columns(2), (ra, rb)):
        with col, st.container(border=True):
            st.subheader(r["company_name"])
            st.caption(f"{r['sector']} > {r['industry']} | {r['cap_category']}-cap")
            m1, m2, m3 = st.columns(3)
            change = "" if pd.isna(r["day_change_pct"]) else f"{r['day_change_pct']:+.1f}% today"
            with m1:
                ui.kpi("Price (Rs)", f"{r['last_close']:,.1f}", change)
            with m2:
                ui.kpi("Market cap", f"{ui.crore(r['market_cap'])}", "Rs crore")
            with m3:
                ui.kpi("Score", "n/a" if pd.isna(r["overall_score"]) else f"{r['overall_score']:.0f}/100", "vs sector peers")
            if not pd.isna(r["risk_flags"]):
                st.warning(ui.pretty_flags(r["risk_flags"]))
            st.button("Open full report", key=f"cmp_open_{r['ticker']}", on_click=ui.go_to, args=("Company report", r["ticker"]))

    st.subheader("Our plain-English take")
    for point in result["points"]:
        st.markdown(f"- {point}")
    t = result["tally"]
    st.caption(f"Scoreboard across {t['a'] + t['b'] + t['tie']} measures: {names[a]} better on {t['a']}, "
               f"{names[b]} better on {t['b']}, level on {t['tie']}. A higher count is not the same as a better "
               "investment: some measures matter more to you than others.")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(ui.radar({names[a]: ra, names[b]: rb}), width="stretch")
    with right:
        st.plotly_chart(rebased_prices(a, b, names), width="stretch")
        st.caption("Both prices rebased to 100 one year ago, so you can see which grew more, regardless of price level.")

    st.subheader("Measure by measure")
    st.caption("✅ marks the better value for that measure. Blank = not comparable or missing.")
    for group in GROUPS:
        rows = [r for r in result["table"] if r["group"] == group]
        table = pd.DataFrame({
            "Measure": [r["label"] for r in rows],
            names[a]: [r["a"] + (" ✅" if r["winner"] == "a" else "") for r in rows],
            names[b]: [r["b"] + (" ✅" if r["winner"] == "b" else "") for r in rows]})
        with st.expander(group, expanded=group != "Size & price"):
            st.dataframe(table, hide_index=True, width="stretch")

    x, y = st.columns(2)
    x.plotly_chart(yearly_bars(a, b, names, "revenue", "Sales (Rs crore)"), width="stretch")
    y.plotly_chart(yearly_bars(a, b, names, "net_income", "Net profit (Rs crore)"), width="stretch")
    ui.disclaimer()
