"""What-if page: shell for the savings scenarios.

This page deliberately shows no savings numbers yet. It lists the scenarios and the outputs
each one will return (ScenarioResult in urbansynq/contracts.py) and fills in as Mahajan's
scenarios.py and payback.py land.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import ui  # noqa: E402
from urbansynq import contracts  # noqa: E402

DESCRIPTIONS = {
    "existing_solar": "Is the existing rooftop solar performing as expected?",
    "self_consumption": "How much solar is used on site, and how much is surplus?",
    "load_shift": "Move flexible loads into the solar hours.",
    "solar_expansion": "Add solar capacity on free roof area.",
    "pf_correction": "Install capacitors to correct the power factor.",
    "demand_reduction": "Cut the maximum demand by a chosen percentage.",
    "battery": "Battery peak shaving (stretch goal, needs interval data).",
}

ui.setup(
    "What-If Scenarios",
    "🔧",
    subtitle="Explore solar, power-factor correction, load shifting, and peak-demand savings",
)
source = ui.pick_source()
ui.data_banner(source)

st.warning(
    "Scenarios are not connected yet. The table below shows the outputs each scenario will "
    "give. All savings shown here will be modelled projections, never measured results."
)

scenario = st.selectbox("Scenario", contracts.SCENARIO_NAMES)
st.write(DESCRIPTIONS[scenario])
left, right = st.columns(2)
left.slider("Size or change (placeholder)", 0, 100, 0, disabled=True)
right.number_input("Installation cost, INR (placeholder)", 0, disabled=True)

st.subheader("Outputs every scenario will return")
table = pd.DataFrame(
    [
        {
            "Scenario": name,
            "Annual saving (INR)": "-",
            "CO2 saved (kg per year)": "-",
            "Payback (years)": "-",
            "Status": "waiting for scenarios.py",
        }
        for name in contracts.SCENARIO_NAMES
    ]
)
st.dataframe(table, hide_index=True)
st.caption("Owner: Mahajan (M4, M5, M6). Dashboard wiring: group leader (L7).")
