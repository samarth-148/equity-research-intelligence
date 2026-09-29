"""Browse companies by sector and industry."""
import pandas as pd
import plotly.express as px
import streamlit as st

from app import ui

SECTOR_BLURBS = {
    "Financial Services": "Banks, lenders and insurers. Judged on returns and price-to-book rather than debt, because lending is their business.",
    "Technology": "Software and IT services. Usually low debt and high returns; often sells to overseas clients.",
    "Energy": "Oil, gas and refining. Profits swing with global commodity prices.",
    "Utilities": "Power generation and distribution. Steady demand but heavy borrowing to build plants.",
    "Basic Materials": "Metals, mining, cement and chemicals. Cyclical: profits rise and fall with the economy.",
    "Consumer Cyclical": "Autos, retail and travel: things people buy more of when times are good.",
    "Consumer Defensive": "Food, household goods and tobacco: things people buy in good times and bad.",
    "Industrials": "Engineering, defence, ports and logistics. Often lumpy, project-based revenue.",
    "Healthcare": "Pharma and hospitals. Defensive demand; rules and drug approvals matter.",
    "Communication Services": "Telecom and media. Big investment needs, often high debt.",
    "Real Estate": "Property developers. Sensitive to interest rates and housing demand.",
}


def render() -> None:
    df = ui.snapshot()
    ui.page_header("Explore industries", "Companies in the same industry can be compared fairly with each other. "
                   "Pick a group to see who leads it, then click through for details.")

    sector_stats = df.groupby("sector").agg(
        Companies=("ticker", "count"), TypicalPE=("pe_ratio", lambda s: s.where(s > 0).median()),
        TypicalROE=("roe", "median"), AvgScore=("overall_score", "mean")).reset_index()
    st.subheader("Sectors at a glance")
    fig = px.bar(sector_stats.sort_values("AvgScore"), x="AvgScore", y="sector", orientation="h",
                 hover_data={"Companies": True, "TypicalPE": ":.1f", "TypicalROE": ":.0%"},
                 labels={"AvgScore": "Average score (0-100)", "sector": ""})
    fig.update_layout(height=340, margin={"t": 10})
    st.plotly_chart(fig, width="stretch")

    a, b, c = st.columns(3)
    sector = a.selectbox("Sector (broad group)", ["All sectors"] + sorted(df["sector"].dropna().unique()))
    pool = df if sector == "All sectors" else df[df["sector"] == sector]
    industry = b.selectbox("Industry (specific business)",
                           ["All industries"] + sorted(x for x in pool["industry"].dropna().unique() if x != "Unknown"))
    sizes = c.multiselect("Company size", ["Large", "Mid", "Small"], placeholder="Any size", help=ui.SIZE_HELP)
    if industry != "All industries":
        pool = pool[pool["industry"] == industry]
    if sizes:
        pool = pool[pool["cap_category"].isin(sizes)]

    if sector != "All sectors" and sector in SECTOR_BLURBS:
        st.info(SECTOR_BLURBS[sector])
    if pool.empty:
        st.warning("No companies in this selection. Try a different size or industry.")
        return

    typical_pe = pool["pe_ratio"].where(pool["pe_ratio"] > 0).median()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Companies", len(pool))
    m2.metric("Typical P/E", "n/a" if pd.isna(typical_pe) else f"{typical_pe:.1f}x",
              help="Rupees paid per Re 1 of yearly profit (median of this group).")
    m3.metric("Typical ROE", f"{pool['roe'].median() * 100:.0f}%", help="Yearly profit per Rs 100 of shareholders' money.")
    m4.metric("Best-scoring", pool.loc[pool["overall_score"].idxmax(), "company_name"] if pool["overall_score"].notna().any() else "n/a")

    pool = pool.sort_values("overall_score", ascending=False, na_position="last")
    view = pd.DataFrame({
        "Company": pool["company_name"], "Ticker": pool["ticker"], "Industry": pool["industry"],
        "Size": pool["cap_category"], "Price (Rs)": pool["last_close"].round(1),
        "Market cap (Rs cr)": pool["market_cap"] / ui.CRORE, "P/E": pool["pe_ratio"].round(1),
        "P/B": pool["pb_ratio"].round(1), "ROE %": (pool["roe"] * 100).round(0),
        "Sales growth %": (pool["revenue_growth_yoy"] * 100).round(0), "Score": pool["overall_score"],
        "Watch out": pool["risk_flags"].map(ui.pretty_flags)})
    ui.clickable_table(view, pool["ticker"].tolist(), "explore_results", column_config={
        "Market cap (Rs cr)": st.column_config.NumberColumn(format="%,.0f"),
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})

    plot = pool.dropna(subset=["pe_ratio", "roe", "market_cap"])
    plot = plot[(plot["pe_ratio"] > 0) & (plot["pe_ratio"] < 100)]
    if len(plot) >= 3:
        st.subheader("Who is good AND reasonably priced?")
        fig = px.scatter(plot, x="pe_ratio", y=plot["roe"] * 100, size="market_cap", color="sector" if sector == "All sectors" else None,
                         hover_name="company_name", labels={"pe_ratio": "P/E (lower = cheaper)", "y": "ROE % (higher = earns more)"})
        fig.update_layout(height=420, margin={"t": 10})
        st.plotly_chart(fig, width="stretch")
        st.caption("Top-left is the sweet spot: high returns for a low price. Bubble size = company size. "
                   "Very expensive (P/E 100+) or loss-making companies are left out of this chart.")

    ui.disclaimer()
