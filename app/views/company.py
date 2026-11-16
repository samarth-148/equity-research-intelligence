"""Detailed company report: header stats, plain-English health check, price chart, statements, ratios, peers."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app import ui
from src.intelligence.glossary import is_missing
from src.intelligence.insights import get_insight
from src.ml import anomaly

RANGES = {"1 month": 31, "3 months": 92, "6 months": 183, "1 year": 365, "5 years": 1825}

INCOME = {"revenue": "Sales (revenue)", "cost_of_good_sold": "Cost of goods sold", "gross_profit": "Gross profit",
          "operating_expenses": "Operating expenses", "ebitda": "EBITDA (core profit)",
          "ebit": "EBIT (operating profit)", "interest_expense": "Interest paid", "tax_expense": "Tax",
          "net_income": "Net profit"}
BALANCE = {"total_assets": "Total assets (everything it owns)", "current_assets": "Current assets (cash, stock, dues)",
           "cash_and_equivalents": "Cash", "total_liabilities": "Total liabilities (everything it owes)",
           "current_liabilities": "Current liabilities (bills due soon)", "total_debt": "Borrowings (debt)",
           "total_equity": "Shareholders' equity (what is left for owners)"}
CASHFLOW = {"operating_cash_flow": "Cash from running the business", "capital_expenditures": "Spent on machinery/buildings (capex)",
            "free_cash_flow": "Free cash flow (cash left over)", "investing_cash_flow": "Cash from investing",
            "financing_cash_flow": "Cash from lenders/owners (financing)"}
GROUPS = {
    "Is it cheap? (valuation)": ["pe_ratio", "pb_ratio", "ev_ebitda", "fcf_yield"],
    "Does it earn well? (profitability)": ["roe", "roce", "net_margin", "operating_margin"],
    "Is it growing?": ["revenue_growth_yoy", "revenue_cagr_3y", "net_income_growth_yoy"],
    "Is it safe? (debt and strength)": ["debt_to_equity", "net_debt_ebitda", "interest_coverage", "current_ratio",
                                        "piotroski_f"],
    "How is the share price behaving?": ["rsi_14", "volatility_30", "pct_from_high_52w"],
}


@st.cache_data(ttl=300)
def insight_for(ticker: str):
    return get_insight(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def flagged_anomalies() -> pd.DataFrame:
    return anomaly.flagged(anomaly.detect(anomaly.load_raw()))


def unusual_patterns(ticker: str) -> None:
    """Machine-learning check: company-years that at least 2 of 3 detectors find unusual versus sector peers."""
    with st.expander("Unusual patterns (machine-learning check)"):
        flags = flagged_anomalies()
        mine = flags[flags["ticker"] == ticker].sort_values("fiscal_year", ascending=False)
        if mine.empty:
            st.write("Nothing stands out: this company's ratios look normal compared with its sector peers "
                     "in every year we have.")
        for r in mine.itertuples():
            st.markdown(f"**FY{r.fiscal_year}** (flagged by {r.votes} of 3 methods): {r.reason or 'unusual mix of ratios'}.")
        st.caption("Three statistical methods compare each year's ratios with sector peers. A flag means "
                   "'worth a look', not 'something is wrong': acquisitions and one-off gains also look unusual.")


def header(row: pd.Series) -> None:
    change = row["day_change_pct"]
    arrow = "" if pd.isna(change) else ("&#9650;" if change >= 0 else "&#9660;")
    cls = "up" if not pd.isna(change) and change >= 0 else "down"
    change_html = "" if pd.isna(change) else f'<span class="{cls}">{arrow} {change:+.2f}% today</span>'
    with st.container(border=True):
        left, right = st.columns([3, 2], vertical_alignment="center")
        with left:
            st.markdown(f'<div class="page-h" style="margin-top:0">{row["company_name"]}</div>', unsafe_allow_html=True)
            ui.tags([row["ticker"], str(row["sector"]), str(row["industry"]),
                     f"{row['cap_category']}-cap" if row["cap_category"] else ""])
        with right:
            st.markdown(f'<div style="text-align:right"><div style="font-size:2.1rem;font-weight:800;line-height:1.1">'
                        f'Rs {row["last_close"]:,.2f}</div>{change_html}</div>', unsafe_allow_html=True)
        if not any(pd.isna(row[c]) for c in ("low_52w", "high_52w")) and row["high_52w"] > row["low_52w"]:
            pos = (row["last_close"] - row["low_52w"]) / (row["high_52w"] - row["low_52w"])
            st.progress(min(max(pos, 0.0), 1.0),
                        text=f"52-week range: Rs {row['low_52w']:,.0f}  to  Rs {row['high_52w']:,.0f}")

    pe_sub = "" if pd.isna(row["sector_median_pe"]) else f"sector typical {row['sector_median_pe']:.1f}"
    tiles = [("Market cap", f"Rs {ui.crore(row['market_cap'])} cr", "whole company's price"),
             ("P/E", ui.fmt("pe_ratio", row["pe_ratio"]), pe_sub or "Rs paid per Re 1 profit"),
             ("P/B", ui.fmt("pb_ratio", row["pb_ratio"]), "price vs net worth"),
             ("EPS", ui.fmt("eps", row["eps"]), "profit per share"),
             ("Book value / share", ui.fmt("book_value_ps", row["book_value_ps"]), "net worth per share"),
             ("ROE", ui.fmt("roe", row["roe"]), "profit per Rs 100 of owners' money"),
             ("ROCE", ui.fmt("roce", row["roce"]), "profit per Rs 100 of all money"),
             ("Debt / equity", ui.fmt("debt_to_equity", row["debt_to_equity"]), "borrowed per Re 1 owned"),
             ("Overall score", "n/a" if pd.isna(row["overall_score"]) else f"{row['overall_score']:.0f} / 100",
              "vs sector peers")]
    for chunk in (tiles[:5], tiles[5:]):
        for col, tile in zip(st.columns(5), chunk):
            with col:
                ui.kpi(*tile)
        st.write("")


def summary_tab(row: pd.Series, insight: dict | None, prices: pd.DataFrame) -> None:
    if insight:
        st.subheader(insight["headline"])
    left, right = st.columns(2)
    with left:
        if insight:
            for title, key, icon in (("Strengths", "strengths", ":green[+]"), ("Weaknesses", "weaknesses", ":red[-]"),
                                     ("Trade-offs to think about", "tradeoffs", ":orange[~]")):
                if insight[key]:
                    st.markdown(f"**{title}**")
                    for item in insight[key]:
                        st.markdown(f"{icon} {item}")
            if insight["risks"]:
                st.error("**Risk warnings**\n\n" + "\n\n".join(f"- {r}" for r in insight["risks"]))
            for note in insight["notes"]:
                st.info(note)
    with right:
        st.plotly_chart(ui.radar({row["company_name"]: row}), width="stretch")
        st.caption("Five scores from 0 (worst) to 100 (best) versus companies in the same sector.")

    st.subheader("Health check in plain English")
    st.caption("\U0001F7E2 good   \U0001F7E1 average   \U0001F534 weak   ⚪ information only. "
               "Rules of thumb - they differ by industry.")
    for title, keys in GROUPS.items():
        with st.expander(title, expanded=title.startswith(("Is it cheap", "Does it earn"))):
            st.dataframe(ui.rating_table(row, keys), hide_index=True, width="stretch")

    unusual_patterns(row["ticker"])

    if not prices.empty:
        last = prices.iloc[-1]
        bits = []
        if not pd.isna(last["sma_200"]):
            bits.append("The share price is **above** its 200-day average (a long-term uptrend)."
                        if last["close_price"] > last["sma_200"] else
                        "The share price is **below** its 200-day average (a long-term downtrend).")
        if not pd.isna(last["sma_50"]) and not pd.isna(last["sma_200"]):
            bits.append("The 50-day average is above the 200-day average (recent strength)."
                        if last["sma_50"] > last["sma_200"] else
                        "The 50-day average is below the 200-day average (recent weakness).")
        st.subheader("Price trend in plain words")
        st.write(" ".join(bits) or "Not enough history yet.")


def price_tab(ticker: str) -> None:
    prices = ui.cached("price_history", ticker, 1825)
    choice = st.radio("Time range", list(RANGES), index=3, horizontal=True)
    cutoff = pd.Timestamp.today() - pd.Timedelta(days=RANGES[choice])
    p = prices[pd.to_datetime(prices["trade_date"]) >= cutoff]
    if p.empty:
        st.info("No price history for this range.")
        return
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.6, 0.2, 0.2], vertical_spacing=0.03)
    fig.add_scatter(x=p["trade_date"], y=p["close_price"], name="Price", row=1, col=1)
    if RANGES[choice] >= 183:
        fig.add_scatter(x=p["trade_date"], y=p["sma_50"], name="50-day avg", line={"dash": "dot"}, row=1, col=1)
        fig.add_scatter(x=p["trade_date"], y=p["sma_200"], name="200-day avg", line={"dash": "dot"}, row=1, col=1)
    fig.add_bar(x=p["trade_date"], y=p["volume"], name="Shares traded", row=2, col=1)
    fig.add_scatter(x=p["trade_date"], y=p["rsi_14"], name="RSI", row=3, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)
    fig.update_layout(height=620, margin={"t": 10}, legend={"orientation": "h"})
    st.plotly_chart(fig, width="stretch")
    st.caption("Top: price and its 50/200-day averages. Middle: how many shares changed hands (busy days = strong "
               "interest). Bottom: RSI - above 70 (red line) the price has risen very fast, below 30 (green) it has "
               "fallen very fast.")
    hi, lo = p["close_price"].max(), p["close_price"].min()
    change = p["close_price"].iloc[-1] / p["close_price"].iloc[0] - 1
    st.write(f"Over this period the price moved **{change:+.1%}**, between a low of Rs {lo:,.0f} and a high of Rs {hi:,.0f}.")


def financials_tab(ticker: str) -> None:
    st.caption("Yearly figures for years ending March unless stated. 1 crore = 10 million rupees.")
    stm = ui.cached("statements", ticker)
    names = ["Profit & loss statement", "Balance sheet", "Cash flow statement"]
    tabs = st.tabs([f"{n} (Rs crore)" for n in names])
    blurbs = ["Did the company earn more than it spent? Read from top (sales) to bottom (final profit).",
              "A snapshot on the last day of each year: what it owns versus what it owes.",
              "Real cash in and out - harder to fake than profit."]
    for tab, name, key, labels, blurb in zip(tabs, names, ("income", "balance", "cashflow"),
                                             (INCOME, BALANCE, CASHFLOW), blurbs):
        with tab:
            st.markdown(f"#### {name} (Rs crore)")
            st.caption("All amounts are in Rs crore (1 crore = 10 million rupees).")
            st.write(blurb)
            table = ui.statement_table(stm[key], labels)
            if table.empty:
                st.info("Not available for this company.")
            else:
                st.dataframe(table, width="stretch")
    inc = stm["income"].dropna(subset=["revenue"])
    cf = stm["cashflow"].set_index("fiscal_year")["free_cash_flow"]
    if not inc.empty:
        st.markdown("#### Sales, net profit and free cash flow (Rs crore per year)")
        fig = go.Figure()
        fig.add_bar(x=[f"FY{y}" for y in inc["fiscal_year"]], y=inc["revenue"] / ui.CRORE, name="Sales")
        fig.add_bar(x=[f"FY{y}" for y in inc["fiscal_year"]], y=inc["net_income"] / ui.CRORE, name="Net profit")
        fig.add_bar(x=[f"FY{y}" for y in inc["fiscal_year"]], y=[cf.get(y) / ui.CRORE if pd.notna(cf.get(y)) else None
                                                                   for y in inc["fiscal_year"]], name="Free cash flow")
        fig.update_layout(barmode="group", height=340, margin={"t": 10}, yaxis_title="Rs crore")
        st.plotly_chart(fig, width="stretch")


def ratios_tab(ticker: str) -> None:
    h = ui.cached("financial_history", ticker).dropna(subset=["revenue"])
    if h.empty:
        st.info("No yearly ratios available.")
        return
    years = [f"FY{y}" for y in h["fiscal_year"]]
    charts = [("Profit margins (% of sales)", [("gross_margin", "Gross"), ("operating_margin", "Operating"), ("net_margin", "Net")], 100),
              ("Returns on money invested (%)", [("roe", "ROE"), ("roa", "ROA")], 100),
              ("Debt to equity (x)", [("debt_to_equity", "Debt/Equity")], 1),
              ("Price multiples at year end (x)", [("pe_ratio", "P/E"), ("pb_ratio", "P/B")], 1)]
    for col_pair in (charts[:2], charts[2:]):
        for col, (title, series, mult) in zip(st.columns(2), col_pair):
            fig = go.Figure()
            for key, name in series:
                fig.add_scatter(x=years, y=h[key] * mult, name=name, mode="lines+markers")
            fig.update_layout(title=title, height=300, margin={"t": 40, "b": 10}, legend={"orientation": "h"})
            col.plotly_chart(fig, width="stretch")
    st.caption("Look for direction: rising margins and returns with falling debt is a healthy pattern.")


def peers_tab(row: pd.Series, df: pd.DataFrame) -> None:
    peers = df[(df["sector"] == row["sector"])].sort_values("overall_score", ascending=False)
    st.write(f"Companies in **{row['sector']}** ranked by our score. "
             + ("" if pd.isna(row["sector_median_pe"]) else f"Typical P/E in this sector: **{row['sector_median_pe']:.1f}**."))
    view = pd.DataFrame({"Company": peers["company_name"], "Ticker": peers["ticker"], "Industry": peers["industry"],
                         "Size": peers["cap_category"], "Market cap (Rs cr)": peers["market_cap"] / ui.CRORE,
                         "P/E": peers["pe_ratio"].round(1), "ROE %": (peers["roe"] * 100).round(0),
                         "Score": peers["overall_score"],
                         "This company": ["<<" if t == row["ticker"] else "" for t in peers["ticker"]]})
    ui.clickable_table(view, peers["ticker"].tolist(), "peers_table", column_config={
        "Market cap (Rs cr)": st.column_config.NumberColumn(format="%,.0f"),
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
    others = [t for t in peers["ticker"] if t != row["ticker"]]
    if others:
        c1, c2 = st.columns([3, 1])
        target = c1.selectbox("Compare with a peer", others)
        c2.write("")
        c2.write("")
        c2.button("Compare", key="peer_compare", on_click=ui.go_to, args=("Compare",),
                  kwargs={"cmp_a": row["ticker"], "cmp_b": target})


def render() -> None:
    df = ui.snapshot()
    ticker = ui.company_picker("Search for a company (type part of its name)", "company_ticker", df)
    row = df[df["ticker"] == ticker].iloc[0]
    header(row)
    if not is_missing(row["risk_flags"]) and not pd.isna(row["risk_flags"]):
        st.warning("**Watch out:** " + ui.pretty_flags(row["risk_flags"]) + ". See the Summary tab for details.")

    prices = ui.cached("price_history", ticker, 400)
    tab_names = ["Summary", "Price chart", "Financials", "Ratios over time", "Peers"]
    wanted = st.session_state.pop("company_tab", None)   # only set by a deep link such as ?tab=Financials
    tabs = st.tabs(tab_names, default=wanted if wanted in tab_names else None)
    with tabs[0]:
        summary_tab(row, insight_for(ticker), prices)
    with tabs[1]:
        price_tab(ticker)
    with tabs[2]:
        financials_tab(ticker)
    with tabs[3]:
        ratios_tab(ticker)
    with tabs[4]:
        peers_tab(row, df)
    ui.disclaimer()
