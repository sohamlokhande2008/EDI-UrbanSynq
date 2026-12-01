"""Baseline page: monthly grid import, solar generation and bills."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402

ui.setup("Baseline", "📊")
source = ui.pick_source()
ui.data_banner(source)

bills = data_loader.load_bills(source).copy()

# Contract section 6: consumption = grid import + solar generation - export
bills["consumption_kwh"] = (
    bills["kwh_import"] + bills["solar_generation_kwh"].fillna(0) - bills["kwh_export"].fillna(0)
)

total_import = bills["kwh_import"].sum()
total_solar = bills["solar_generation_kwh"].fillna(0).sum()
total_consumption = bills["consumption_kwh"].sum()
solar_share = total_solar / total_consumption * 100 if total_consumption else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Grid import (kWh)", f"{total_import:,.0f}")
c2.metric("Solar generation (kWh)", f"{total_solar:,.0f}")
c3.metric("Solar share of use", f"{solar_share:.0f}%")
c4.metric("Total bills (INR)", f"{bills['total_bill'].sum():,.0f}")

fig = go.Figure()
fig.add_bar(x=bills["month"], y=bills["kwh_import"], name="Grid import (kWh)")
fig.add_bar(x=bills["month"], y=bills["solar_generation_kwh"], name="Solar generation (kWh)")
fig.add_scatter(
    x=bills["month"],
    y=bills["total_bill"],
    name="Total bill (INR)",
    yaxis="y2",
    mode="lines+markers",
)
fig.update_layout(
    barmode="stack",
    yaxis={"title": "kWh"},
    yaxis2={"title": "INR", "overlaying": "y", "side": "right"},
    legend={"orientation": "h"},
    margin={"t": 30},
)
st.plotly_chart(fig)

st.subheader("Monthly table")
st.dataframe(bills, hide_index=True)

st.caption(
    "Placeholder baseline: raw bill values only. Zone shares and calibration against the bills "
    "will be added from the baseline script (R6) and calibrate.py (R7)."
)
