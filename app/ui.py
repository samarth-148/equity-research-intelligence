"""Shared Streamlit helpers: theming, cached data access, formatting, navigation and reusable widgets."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import plotly.io as pio  # noqa: E402
import streamlit as st  # noqa: E402

from src.api import queries  # noqa: E402
from src.features.scoring import EARNINGS_DERIVED  # noqa: E402
from src.intelligence.glossary import (  # noqa: E402
    METRICS, NA, NEUTRAL, POOR, describe_metric, format_value, is_missing, rating_emoji,
)

PAGES: list[str] = []  # filled by dashboard.py
PILLAR_LABELS = {"profitability_score": "Profitability", "growth_score": "Growth",
                 "financial_health_score": "Financial health", "valuation_score": "Value (cheapness)",
                 "momentum_score": "Price momentum"}
FLAG_LABELS = {"negative_equity": "Owes more than it owns", "earnings_spike": "Possible one-off profit jump",
               "loss_making": "Lost money last year", "negative_fcf": "Burned cash last year",
               "high_leverage": "Heavy debt", "weak_interest_cover": "Struggles to cover interest"}
SIZE_HELP = ("Large = about Rs 90,000 crore and above (biggest, usually steadiest). Mid = Rs 30,000-90,000 crore. "
             "Small = below Rs 30,000 crore (can grow faster, swings more).")
CRORE = 1e7


# ------------------------------------------------------------------ theming (light / dark)
def _chart_template(text: str, grid: str) -> go.layout.Template:
    return go.layout.Template(layout={
        "colorway": ["#3B82F6", "#14B8A6", "#F59E0B", "#EF4444", "#A78BFA", "#94A3B8"],
        "font": {"family": "Inter, Segoe UI, sans-serif", "color": text},
        "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
        "xaxis": {"gridcolor": grid, "zerolinecolor": grid},
        "yaxis": {"gridcolor": grid, "zerolinecolor": grid},
        "polar": {"bgcolor": "rgba(0,0,0,0)", "radialaxis": {"gridcolor": grid}, "angularaxis": {"gridcolor": grid}},
    })


pio.templates["equity_light"] = _chart_template("#0F172A", "#E2E8F0")
pio.templates["equity_dark"] = _chart_template("#E6EDF7", "#2A3752")

PALETTES = {
    "light": {"bg": "#F4F7FB", "card": "#FFFFFF", "border": "#E3E8EF", "text": "#0F172A", "muted": "#64748B",
              "tag_bg": "#E8EEFF", "tag_fg": "#1E3A8A", "warn_bg": "#FEF3C7", "warn_fg": "#92400E",
              "hero_a": "#EEF4FF", "hero_b": "#E0F2FE", "hero_border": "#D6E4FF", "hero_title": "#0B1F3A",
              "hero_text": "#334155", "shadow": "rgba(15,23,42,.05)"},
    "dark": {"bg": "#0B1220", "card": "#111A2E", "border": "#26344F", "text": "#E6EDF7", "muted": "#94A3B8",
             "tag_bg": "#1E2B4A", "tag_fg": "#BFD3FF", "warn_bg": "#3B2A0B", "warn_fg": "#FCD34D",
             "hero_a": "#10213F", "hero_b": "#0E2F4F", "hero_border": "#1F3A66", "hero_title": "#F1F5FF",
             "hero_text": "#B6C4DA", "shadow": "rgba(0,0,0,.35)"},
}


def current_theme() -> str:
    """'light' or 'dark': the theme the viewer has active (follows their OS unless they pick one in the menu)."""
    try:
        theme = st.context.theme.type
    except Exception:
        theme = None
    return theme if theme in PALETTES else "light"


CSS = """
<style>
header[data-testid="stHeader"] {background: transparent;}
[data-testid="stSidebar"], [data-testid="collapsedControl"] {display:none;}
.block-container {padding-top: 3rem; max-width: 1240px;}
.topbar {background: linear-gradient(120deg,#0B1F3A 0%,#123A6B 55%,#1D5FA8 100%); border-radius: 18px;
  padding: 20px 26px; color: #fff; display:flex; justify-content:space-between; align-items:center;
  flex-wrap:wrap; gap:14px; box-shadow: 0 6px 20px rgba(11,31,58,.25); margin-bottom:16px;}
.brand {display:flex; gap:14px; align-items:center;}
.logo {width:46px; height:46px; border-radius:13px; background:rgba(103,232,249,.14); border:1px solid #67E8F9;
  display:flex; align-items:center; justify-content:center; font-weight:800; color:#67E8F9; letter-spacing:.5px;}
.brand-name {font-size:1.45rem; font-weight:800; line-height:1.1; color:#fff;}
.brand-tag {font-size:.86rem; opacity:.82; margin-top:2px; color:#fff;}
.chips {display:flex; gap:8px; flex-wrap:wrap;}
.chip {background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.22); padding:5px 13px;
  border-radius:999px; font-size:.78rem; white-space:nowrap; color:#fff;}
.page-h {margin:22px 0 2px; font-size:1.9rem; font-weight:800; color:var(--text); letter-spacing:-.3px;}
.page-sub {color:var(--muted); margin-bottom:16px; font-size:1.02rem;}
.kpi {background:var(--card); border:1px solid var(--border); border-radius:14px; padding:14px 16px;
  box-shadow: 0 1px 2px var(--shadow); height:100%;}
.kpi .l {font-size:.72rem; color:var(--muted); text-transform:uppercase; letter-spacing:.07em; font-weight:600;}
.kpi .v {font-size:1.55rem; font-weight:750; color:var(--text); line-height:1.25;}
.kpi .s {font-size:.8rem; color:var(--muted);}
.tag {display:inline-block; background:var(--tag_bg); color:var(--tag_fg); padding:3px 11px; border-radius:999px;
  font-size:.78rem; margin:0 6px 6px 0; font-weight:600;}
.tag.warn {background:var(--warn_bg); color:var(--warn_fg);}
.up {color:#16A34A; font-weight:700;} .down {color:#EF4444; font-weight:700;}
.hero-home {background: linear-gradient(135deg,var(--hero_a) 0%,var(--hero_b) 100%); border:1px solid var(--hero_border);
  border-radius:18px; padding:30px 32px; margin:18px 0 8px;}
.hero-home h1 {font-size:2.2rem; margin:0 0 8px; color:var(--hero_title); letter-spacing:-.6px;}
.hero-home p {font-size:1.08rem; color:var(--hero_text); margin:0; max-width:760px;}
.section-h {font-size:1.15rem; font-weight:750; color:var(--text); margin:22px 0 8px;}
[data-testid="stVerticalBlockBorderWrapper"] {background:var(--card); border-radius:14px; border-color:var(--border);}
.footer {color:var(--muted); font-size:.8rem; text-align:center; margin:34px 0 10px; padding-top:14px; border-top:1px solid var(--border);}
</style>
"""


def inject_css() -> None:
    theme = current_theme()
    pio.templates.default = f"plotly_{'dark' if theme == 'dark' else 'white'}+equity_{theme}"
    variables = ":root{" + ";".join(f"--{k}:{v}" for k, v in PALETTES[theme].items()) + "}"
    st.markdown(f"<style>{variables}</style>" + CSS, unsafe_allow_html=True)


def topbar(as_of: str, n_companies: int) -> None:
    st.markdown(
        f"""<div class="topbar"><div class="brand"><div class="logo">IQ</div><div>
        <div class="brand-name">EquityIQ</div>
        <div class="brand-tag">Understand any Indian stock in plain English</div></div></div>
        <div class="chips"><span class="chip">{n_companies} companies</span>
        <span class="chip">Data as of {as_of}</span><span class="chip">Scores vs sector peers</span>
        <span class="chip" title="Open the menu at the top right, then Settings, to switch light or dark">
        Light / dark: menu &#8599; Settings</span></div></div>""",
        unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="page-h">{title}</div><div class="page-sub">{subtitle}</div>', unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="section-h">{title}</div>', unsafe_allow_html=True)


def kpi(label: str, value: str, sub: str = "", help_text: str = "") -> None:
    tip = f' title="{help_text}"' if help_text else ""
    st.markdown(f'<div class="kpi"{tip}><div class="l">{label}</div><div class="v">{value}</div>'
                f'<div class="s">{sub or "&nbsp;"}</div></div>', unsafe_allow_html=True)


def tags(items: list[str], warn: bool = False) -> None:
    cls = "tag warn" if warn else "tag"
    st.markdown("".join(f'<span class="{cls}">{i}</span>' for i in items if i), unsafe_allow_html=True)


def footer() -> None:
    st.markdown('<div class="footer">Research aid built from public data (Yahoo Finance) with known gaps. '
                'Scores are relative to sector peers. <b>Not investment advice.</b></div>', unsafe_allow_html=True)


def disclaimer() -> None:
    footer()


# ------------------------------------------------------------------ data
@st.cache_data(ttl=300, show_spinner="Loading market data...")
def snapshot() -> pd.DataFrame:
    return queries.snapshot_all()


@st.cache_data(ttl=300)
def cached(name: str, *args):
    """Cached call into queries.<name>(*args)."""
    return getattr(queries, name)(*args)


def fmt(key: str, value) -> str:
    return format_value(key, value)


def crore(value) -> str:
    return "n/a" if is_missing(value) or pd.isna(value) else f"{float(value) / CRORE:,.0f}"


def pretty_flags(value) -> str:
    if is_missing(value) or pd.isna(value):
        return ""
    return ", ".join(FLAG_LABELS.get(f, f) for f in str(value).split(";") if f)


def company_label(row) -> str:
    return f"{row['company_name']} ({row['ticker']})"


# ------------------------------------------------------------------ navigation
def go_to(page: str, ticker: str | None = None, **state) -> None:
    """Callback: switch page (and optionally preselect a company)."""
    st.session_state["page"] = page
    if ticker:
        st.session_state["company_ticker"] = ticker
    for k, v in state.items():
        st.session_state[k] = v


def company_picker(label: str, key: str, df: pd.DataFrame, default: str | None = None) -> str:
    """Searchable company selectbox (type part of a name or ticker). Returns the ticker.

    `key` holds the chosen ticker and may be set from anywhere (e.g. go_to when a table row is clicked). The selectbox
    mirrors it, and a user's own change is written back through on_change, so neither side overwrites the other."""
    labels = {company_label(r): r["ticker"] for _, r in df.iterrows()}
    names = sorted(labels)
    inverse = {v: k for k, v in labels.items()}
    box = f"{key}_box"
    if st.session_state.get(key) not in inverse:
        st.session_state[key] = default if default in inverse else labels[names[0]]
    if labels.get(st.session_state.get(box)) != st.session_state[key]:
        st.session_state[box] = inverse[st.session_state[key]]   # external change

    def _on_change() -> None:
        st.session_state[key] = labels[st.session_state[box]]

    st.selectbox(label, names, key=box, on_change=_on_change)
    return st.session_state[key]


def open_button(label: str, ticker: str, key: str) -> None:
    st.button(label, key=key, on_click=go_to, args=("Company report", ticker))


def clickable_table(df: pd.DataFrame, tickers: list[str], key: str, column_config: dict | None = None) -> None:
    """A table where clicking a row opens that company's report. `tickers` must align with df rows."""
    n = st.session_state.get(f"{key}_n", 0)
    widget_key = f"{key}_{n}"
    st.session_state[f"{key}_tickers"] = list(tickers)

    def _open() -> None:
        rows = st.session_state[widget_key]["selection"]["rows"]
        picked = st.session_state.get(f"{key}_tickers", [])
        if rows and rows[0] < len(picked):
            st.session_state[f"{key}_n"] = n + 1   # fresh widget next time, so the same row can be clicked again
            go_to("Company report", picked[rows[0]])

    st.dataframe(df, hide_index=True, width="stretch", column_config=column_config or {}, key=widget_key,
                 on_select=_open, selection_mode="single-row")
    st.caption("Tick the box at the start of any row to open that company's full report.")


# ------------------------------------------------------------------ reusable widgets
def rating_table(row: pd.Series, keys: list[str]) -> pd.DataFrame:
    """Traffic-light table: green/yellow/red + value + one-sentence plain-English meaning.

    Ratings follow the risk flags, so the table never shows a green light for a number the score itself ignores."""
    raw_flags = row.get("risk_flags")
    flags = set() if raw_flags is None or pd.isna(raw_flags) else set(str(raw_flags).split(";"))
    rows = []
    for k in keys:
        d = describe_metric(k, row.get(k), row.get("sector"), row.get("sector_median_pe"))
        if "negative_equity" in flags and k in ("roe", "pb_ratio", "debt_to_equity", "book_value_ps"):
            d["rating"] = POOR if k == "debt_to_equity" else NA
            d["value_text"] = "n/a"
            d["sentence"] = "Not meaningful: the company owes more than it owns (negative equity)."
        elif "earnings_spike" in flags and k in EARNINGS_DERIVED and not is_missing(row.get(k)):
            d["rating"] = NEUTRAL
            d["sentence"] += " Treat with care: profit jumped far more than sales, so this may be a one-off and is left out of the score."
        rows.append({"": rating_emoji(d["rating"]), "Measure": d["label"], "Value": d["value_text"],
                     "What it means": d["sentence"]})
    return pd.DataFrame(rows)


def radar(series: dict[str, pd.Series]) -> go.Figure:
    """Overlayed radar of the five pillar scores. Missing pillars are drawn at the centre and labelled n/a."""
    fig = go.Figure()
    cols = list(PILLAR_LABELS)
    for name, row in series.items():
        vals = [0 if pd.isna(row.get(c)) else float(row[c]) for c in cols]
        labels = [PILLAR_LABELS[c] + (" (n/a)" if pd.isna(row.get(c)) else "") for c in cols]
        fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=labels + labels[:1], fill="toself", name=name,
                                      opacity=0.6))
    fig.update_layout(polar={"radialaxis": {"range": [0, 100]}}, height=380, margin={"t": 30, "b": 30},
                      legend={"orientation": "h", "y": -0.1})
    return fig


def statement_table(df: pd.DataFrame, labels: dict[str, str]) -> pd.DataFrame:
    """Statements laid out like an annual report: line items down, fiscal years across, in Rs crore."""
    df = df.dropna(how="all", subset=[c for c in df.columns if c != "fiscal_year"])
    if df.empty:
        return pd.DataFrame()
    out = df.set_index("fiscal_year")[list(labels)].T
    out.index = [labels[i] for i in out.index]
    out.columns = [f"FY{int(c)}" for c in out.columns]
    return (out / CRORE).round(0).map(lambda v: "-" if pd.isna(v) else f"{v:,.0f}")
