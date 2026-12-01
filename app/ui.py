"""Small helpers shared by every dashboard page."""

from __future__ import annotations

import streamlit as st

from app import data_loader

LEGEND = {
    "measured": "taken from bills or meters",
    "modelled": "calculated by our model (a projection)",
    "assumed": "a guess or placeholder, flagged in the data",
}


def setup(title: str, icon: str = "⚡") -> None:
    """Must be the first Streamlit call on a page."""
    st.set_page_config(page_title=f"UrbanSynq: {title}", page_icon=icon, layout="wide")
    st.title(title)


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
    return key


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
