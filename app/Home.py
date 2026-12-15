"""UrbanSynq dashboard entry point. Run with: streamlit run app/Home.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # lets the page import urbansynq and app.* from any folder
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402

ui.setup(
    "UrbanSynq",
    subtitle="Interactive Building Energy Modelling, 3D Electrical Topology & Savings Simulator",
)
st.write(
    "A configurable platform that turns a building's electricity bills and electrical "
    "layout into a calibrated, interactive model. It shows where energy and money go and "
    "tests savings options such as the existing rooftop solar, power-factor correction "
    "and load shifting."
)
st.caption("Group 4, CS-J, EDI Project 1.")

st.subheader("How to read the numbers")
cols = st.columns(len(ui.LEGEND))
card_styles = {
    "measured": ("us-card-measured", "#10b981", "#ecfdf5"),
    "modelled": ("us-card-modelled", "#6366f1", "#eef2ff"),
    "assumed": ("us-card-assumed", "#f59e0b", "#fffbeb"),
}
for col, (name, meaning) in zip(cols, ui.LEGEND.items(), strict=True):
    cls, accent, bg = card_styles[name]
    col.markdown(
        f'<div class="us-card {cls}">'
        f'<span class="us-badge" style="background:{accent};color:#fff;">{name}</span>'
        f'<div style="font-size:0.94rem;">{meaning.capitalize()}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

st.subheader("Explore the Platform")
p1, p2, p3 = st.columns(3)
with p1:
    st.page_link("pages/1_Baseline.py", label="Baseline: monthly bills and solar", icon="📊")
with p2:
    st.page_link(
        "pages/2_Circuit_View.py",
        label="3D Circuit View: interactive wiring",
        icon="🧊",
    )
with p3:
    st.page_link("pages/3_What_If.py", label="What-if: savings scenarios", icon="🔧")

st.subheader("Data sources")
status = pd.DataFrame(
    [
        {
            "Source": s.label,
            "Ready": "yes" if s.available else "not yet",
            "Real data": "yes" if s.is_real else "no",
            "Note": s.note,
        }
        for s in data_loader.SOURCES.values()
    ]
)
st.dataframe(status, hide_index=True, use_container_width=True)
