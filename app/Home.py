"""UrbanSynq dashboard entry point. Run with: streamlit run app/Home.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # lets the page import urbansynq and app.* from any folder
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402

ui.setup("UrbanSynq")
st.write(
    "A configurable platform that turns a building's electricity bills and electrical "
    "layout into a calibrated, interactive model. It shows where energy and money go and "
    "tests savings options such as the existing rooftop solar, power-factor correction "
    "and load shifting."
)
st.caption("Group 4, CS-J, EDI Project 1. Dashboard skeleton: pages use placeholder data for now.")

st.subheader("How to read the numbers")
cols = st.columns(len(ui.LEGEND))
for col, (name, meaning) in zip(cols, ui.LEGEND.items(), strict=True):
    col.markdown(f"**{name.capitalize()}**  \n{meaning}")

st.subheader("Pages")
st.page_link("pages/1_Baseline.py", label="Baseline: monthly bills and solar", icon="📊")
st.page_link("pages/2_Circuit_View.py", label="Circuit view: the building's wiring", icon="🔌")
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
st.dataframe(status, hide_index=True)
