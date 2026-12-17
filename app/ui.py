"""Small helpers shared by every dashboard page."""

from __future__ import annotations

import streamlit as st

from app import data_loader

LEGEND = {
    "measured": "taken from bills or meters",
    "modelled": "calculated by our model (a projection)",
    "assumed": "a guess or placeholder, flagged in the data",
}

_CUSTOM_CSS = """
<style>
/* Vibrant hero header */
.us-hero {
    background: linear-gradient(135deg, #0f172a 0%, #312e81 48%, #0d9488 100%);
    padding: 1.35rem 1.75rem;
    border-radius: 14px;
    color: #f8fafc;
    margin-bottom: 1.2rem;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.22);
    border: 1px solid rgba(255, 255, 255, 0.14);
}
.us-hero h1 {
    margin: 0;
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    background: linear-gradient(90deg, #ffffff 0%, #5eead4 55%, #a5b4fc 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.us-hero p {
    margin: 0.35rem 0 0 0;
    color: #cbd5e1;
    font-size: 0.96rem;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: linear-gradient(160deg, rgba(30, 41, 59, 0.06), rgba(99, 102, 241, 0.08));
    border: 1px solid rgba(99, 102, 241, 0.25);
    border-left: 4px solid #06b6d4;
    padding: 0.85rem 1rem;
    border-radius: 12px;
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
}
[data-testid="stMetricValue"] {
    font-weight: 700;
}

/* Legend & feature cards */
.us-card {
    border-radius: 12px;
    padding: 1rem 1.15rem;
    border: 1px solid rgba(148, 163, 184, 0.25);
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
    height: 100%;
}
.us-card-measured {
    background: linear-gradient(145deg, rgba(16, 185, 129, 0.12), rgba(6, 182, 212, 0.06));
    border-left: 4px solid #10b981;
}
.us-card-modelled {
    background: linear-gradient(145deg, rgba(99, 102, 241, 0.14), rgba(168, 85, 247, 0.07));
    border-left: 4px solid #6366f1;
}
.us-card-assumed {
    background: linear-gradient(145deg, rgba(245, 158, 11, 0.14), rgba(249, 115, 22, 0.07));
    border-left: 4px solid #f59e0b;
}
.us-badge {
    display: inline-block;
    padding: 0.15rem 0.55rem;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 0.35rem;
}
</style>
"""


def setup(title: str, icon: str = "⚡", subtitle: str | None = None) -> None:
    """Must be the first Streamlit call on a page."""
    st.set_page_config(page_title=f"UrbanSynq: {title}", page_icon=icon, layout="wide")
    st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)
    sub_html = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(
        f'<div class="us-hero"><h1>{icon} {title}</h1>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def pick_source() -> str:
    """Sidebar data-source picker. Stops the page if the source is not ready yet."""
    keys = list(data_loader.SOURCES)
    key = st.sidebar.selectbox(
        "Data source",
        keys,
        index=0,
        format_func=lambda k: data_loader.SOURCES[k].label,
    )
    info = data_loader.SOURCES[key]
    if not info.available:
        st.sidebar.warning(info.note)
        st.warning(f"{info.label} is not available yet. {info.note}.")
        st.stop()
    if key == "bdg2":
        buildings = data_loader.list_bdg2_buildings()
        selected = st.sidebar.selectbox("BDG2 building", buildings, index=0)
        st.session_state["bdg2_building_id"] = selected
    return key


def current_bdg2_building() -> str | None:
    """Return the currently selected BDG2 building ID from session state."""
    return st.session_state.get("bdg2_building_id")


def data_banner(source: str) -> None:
    """Always tell the viewer what kind of data they are looking at."""
    info = data_loader.SOURCES[source]
    if info.is_real:
        st.success(f"Showing: {info.label}.")
    else:
        st.info(
            f"Showing: {info.label}. These numbers are assumed placeholders for building "
            "the dashboard. They are not results for the college."
        )
