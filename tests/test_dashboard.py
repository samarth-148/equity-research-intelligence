"""Smoke-test every dashboard page against the live DB (skipped if unavailable)."""
from pathlib import Path

import pytest

from tests.test_db_integrity import DB_UP

pytestmark = pytest.mark.skipif(not DB_UP, reason="database not reachable")

APP = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")


def _app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(APP, default_timeout=90).run()


@pytest.mark.parametrize("page", ["Home", "Find stocks", "Explore industries", "Company report",
                                  "Compare", "Learn"])
def test_every_page_renders_without_exceptions(page):
    at = _app()
    at.session_state["page"] = page
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_preset_button_applies_filters_and_lists_matches():
    at = _app()
    at.session_state["page"] = "Find stocks"
    at.run()
    next(b for b in at.button if b.label == "Use this").click().run()
    assert not at.exception
    assert at.session_state["fk_preset"] == "Steady giants"
    assert at.session_state["fk_sizes"] == ["Large"] and at.session_state["fk_roe"] == 15
    assert any("Using the **Steady giants**" in i.value for i in at.info)
    assert any("companies match" in s.value for s in at.subheader)


def test_impossible_filters_show_help_instead_of_crashing():
    at = _app()
    at.session_state["page"] = "Find stocks"
    at.run()
    at.session_state["fk_sizes"] = ["Small"]
    at.session_state["fk_pe"] = (0, 5)
    at.session_state["fk_roe"] = 40
    at.run()
    assert not at.exception
    assert any("No company matches" in w.value for w in at.warning)


def test_company_page_follows_the_selected_ticker_even_when_changed_twice():
    """Regression: the company picker used to keep its first selection after later table clicks."""
    at = _app()
    at.session_state["page"] = "Company report"
    at.session_state["company_ticker"] = "TCS.NS"
    at.run()
    assert not at.exception
    assert "Tata Consultancy" in " ".join(m.value for m in at.markdown)
    at.session_state["company_ticker"] = "INFY.NS"          # what go_to() does when another row is clicked
    at.run()
    assert not at.exception
    assert "Infosys" in " ".join(m.value for m in at.markdown)
    assert "Infosys" in at.selectbox(key="company_ticker_box").value


def test_theme_palettes_are_complete_and_dark_charts_use_light_text():
    from app import ui
    assert set(ui.PALETTES["light"]) == set(ui.PALETTES["dark"])
    assert ui.pio.templates["equity_dark"].layout.font.color != ui.pio.templates["equity_light"].layout.font.color
    assert ui.current_theme() in ("light", "dark")


def test_health_table_never_shows_green_for_numbers_the_score_ignores():
    import pandas as pd
    from app import ui
    row = pd.Series({"sector": "Communication Services", "risk_flags": "negative_equity;earnings_spike",
                     "pe_ratio": 4.2, "net_margin": 0.77, "roe": None, "debt_to_equity": None,
                     "sector_median_pe": 26.0})
    table = ui.rating_table(row, ["pe_ratio", "net_margin", "roe", "debt_to_equity"]).set_index("Measure")
    green = ui.rating_emoji("good")
    assert green not in table[""].tolist()
    assert "one-off" in table.loc["P/E ratio", "What it means"]
    assert "negative equity" in table.loc["ROE", "What it means"]
