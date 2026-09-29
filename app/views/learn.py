from pathlib import Path

import streamlit as st

from app import ui
from src.intelligence.glossary import METRICS, TERMS

GUIDE = Path(__file__).resolve().parents[2] / "docs" / "plain_english_guide.md"


def render() -> None:
    ui.page_header("Learn the basics", "No finance knowledge needed. Start with the quick reads, then open the full guide.")
    tab_terms, tab_measures, tab_guide = st.tabs(["Key ideas", "What each number means", "Full guide"])

    with tab_terms:
        for term, text in TERMS.items():
            st.markdown(f"**{term}** - {text}")
        st.info("The golden rule: **compare companies with others in the same industry.** A number that is normal for "
                "a bank (lots of debt) would be alarming for a software company.")

    with tab_measures:
        query = st.text_input("Search (e.g. profit, debt, cheap)")
        for key, m in METRICS.items():
            hay = f"{m.label} {m.what} {m.tip}".lower()
            if query and query.lower() not in hay:
                continue
            with st.expander(m.label):
                st.write(m.what)
                if m.direction != "none":
                    st.write(f"Better when it is **{m.direction}**.")
                if m.tip:
                    st.caption(m.tip)

    with tab_guide:
        st.markdown(GUIDE.read_text(encoding="utf-8") if GUIDE.exists() else "Guide file not found.")
    ui.disclaimer()
