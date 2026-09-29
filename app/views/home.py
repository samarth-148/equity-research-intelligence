import pandas as pd
import streamlit as st

from app import ui


def render() -> None:
    df = ui.snapshot()
    st.markdown(
        '<div class="hero-home"><h1>Find good companies without a finance degree</h1>'
        "<p>We read the financial reports of India's biggest listed companies and turn them into plain-English "
        "scorecards: is it profitable, is it growing, is it safe, is the price fair?</p></div>",
        unsafe_allow_html=True)

    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        ticker = ui.company_picker("Look up a company - type a name such as Tata, HDFC or Infosys", "home_pick", df)
    with right:
        ui.open_button("Open report", ticker, "home_open")

    ui.section("Where do you want to start?")
    cards = [("Find stocks", "Tell us what you want (size, price, safety) and we shortlist matches.", "Find stocks"),
             ("Explore industries", "Browse banks, IT, pharma, autos and see who leads each group.", "Explore industries"),
             ("Compare", "Put two companies side by side with a plain-English verdict.", "Compare"),
             ("New to investing?", "A short guide to what the numbers mean, no jargon.", "Learn")]
    for col, (title, blurb, page) in zip(st.columns(4), cards):
        with col, st.container(border=True):
            st.markdown(f"**{title}**")
            st.caption(blurb)
            st.button("Open", key=f"home_{page}", on_click=ui.go_to, args=(page,))

    ui.section("Market at a glance")
    sizes = df["cap_category"].value_counts()
    pe = df["pe_ratio"].where(df["pe_ratio"] > 0).median()
    tiles = [("Companies covered", str(len(df)), "NSE-listed"),
             ("Typical P/E", f"{pe:.1f}x", "Rs paid per Re 1 of profit"),
             ("Typical ROE", f"{df['roe'].median() * 100:.0f}%", "Profit per Rs 100 of owners' money"),
             ("Large / Mid / Small", f"{sizes.get('Large', 0)} / {sizes.get('Mid', 0)} / {sizes.get('Small', 0)}",
              "By market value")]
    for col, tile in zip(st.columns(4), tiles):
        with col:
            ui.kpi(*tile)

    ui.section("Highest-rated companies with no red flags")
    top = df[df["risk_flags"].isna() | df["risk_flags"].astype(str).eq("negative_fcf")].nlargest(10, "overall_score")
    view = pd.DataFrame({
        "Company": top["company_name"], "Sector": top["sector"], "Size": top["cap_category"],
        "Score": top["overall_score"], "P/E": top["pe_ratio"].round(1), "ROE %": (top["roe"] * 100).round(0)})
    ui.clickable_table(view, top["ticker"].tolist(), "home_top", column_config={
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
    st.caption("Scores compare a company with others in its own sector: 80 means better than about 80% of them.")
    ui.footer()
