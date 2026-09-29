"""Streamlit app.  Run from the project root:  streamlit run app/dashboard.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import ui  # noqa: E402
from app.views import compare, company, explore, finder, home, learn  # noqa: E402

st.set_page_config(page_title="Equity Scorecard", page_icon=":bar_chart:", layout="wide",
                   initial_sidebar_state="collapsed")

VIEWS = {"Home": home.render, "Find stocks": finder.render, "Explore industries": explore.render,
         "Company report": company.render, "Compare": compare.render, "Learn": learn.render}
ui.PAGES[:] = list(VIEWS)

st.session_state.setdefault("page", "Home")
ui.inject_css()
snap = ui.snapshot()
ui.topbar(pd.to_datetime(ui.cached("latest_price_date")).strftime("%d %b %Y"), len(snap))
choice = st.segmented_control("Navigate", list(VIEWS), key="page", label_visibility="collapsed")
if choice is None:  # clicking the active tab deselects it; stay on the last page instead
    choice = st.session_state.get("_last_page", "Home")
st.session_state["_last_page"] = choice

VIEWS[choice]()
