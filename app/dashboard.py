"""Streamlit app.  Run from the project root:  streamlit run app/dashboard.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import ui  # noqa: E402
from app.views import compare, company, explore, finder, home, learn  # noqa: E402

st.set_page_config(page_title="EquityIQ", page_icon=":bar_chart:", layout="wide",
                   initial_sidebar_state="collapsed")

VIEWS = {"Home": home.render, "Find stocks": finder.render, "Explore industries": explore.render,
         "Company report": company.render, "Compare": compare.render, "Learn": learn.render}
ui.PAGES[:] = list(VIEWS)

st.session_state.setdefault("page", "Home")


def apply_deep_link() -> None:
    """Open a specific screen from the URL, e.g. ?page=Company report&ticker=TCS.NS&tab=Financials.
    Runs once per browser session so it never fights with the user's own navigation."""
    if st.session_state.get("_deep_link_done"):
        return
    st.session_state["_deep_link_done"] = True
    params = st.query_params
    if params.get("page") in VIEWS:
        st.session_state["page"] = params["page"]
    if params.get("ticker"):
        st.session_state["company_ticker"] = params["ticker"].upper()
    if params.get("a") and params.get("b"):
        st.session_state["cmp_a"], st.session_state["cmp_b"] = params["a"].upper(), params["b"].upper()
    if params.get("tab"):
        st.session_state["company_tab"] = params["tab"]
    if params.get("preset") in finder.PRESETS:
        finder.apply_preset(params["preset"])


apply_deep_link()
ui.inject_css()
snap = ui.snapshot()
ui.topbar(pd.to_datetime(ui.cached("latest_price_date")).strftime("%d %b %Y"), len(snap))
choice = st.segmented_control("Navigate", list(VIEWS), key="page", label_visibility="collapsed")
if choice is None:  # clicking the active tab deselects it; stay on the last page instead
    choice = st.session_state.get("_last_page", "Home")
st.session_state["_last_page"] = choice

VIEWS[choice]()
