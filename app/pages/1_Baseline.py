"""Baseline page: monthly grid import, solar generation and bills."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402

try:  # zones.py is written by Risbud (R6); the page works without it
    from urbansynq import zones  # noqa: E402
except ImportError:
    zones = None

ui.setup(
    "Baseline",
    "📊",
    subtitle="Monthly grid import, rooftop solar generation, and utility billing breakdown",
)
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
fig.add_bar(
    x=bills["month"],
    y=bills["kwh_import"],
    name="Grid import (kWh)",
    marker_color="#06b6d4",
)
fig.add_bar(
    x=bills["month"],
    y=bills["solar_generation_kwh"],
    name="Solar generation (kWh)",
    marker_color="#f59e0b",
)
fig.add_scatter(
    x=bills["month"],
    y=bills["total_bill"],
    name="Total bill (INR)",
    yaxis="y2",
    mode="lines+markers",
    line={"color": "#ec4899", "width": 3},
    marker={"size": 8, "color": "#f43f5e", "line": {"width": 1.5, "color": "#ffffff"}},
)
fig.update_layout(
    barmode="stack",
    template="plotly_dark",
    paper_bgcolor="rgba(15, 23, 42, 0.92)",
    plot_bgcolor="rgba(15, 23, 42, 0.72)",
    yaxis={"title": "kWh", "gridcolor": "rgba(148, 163, 184, 0.18)"},
    yaxis2={"title": "INR", "overlaying": "y", "side": "right", "showgrid": False},
    legend={"orientation": "h", "y": 1.08},
    margin={"t": 45, "l": 20, "r": 20, "b": 20},
    hovermode="x unified",
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Monthly table")
st.dataframe(bills, hide_index=True)

st.subheader("Zone estimate from the load inventory")
if zones is None:
    st.info("Zone estimates appear here once urbansynq/zones.py (task R6) is in the repo.")
else:
    inventory = data_loader.load_inventory(source)
    zone_kwh = zones.zone_monthly_kwh(inventory)
    if not {"block", "load_type", "kwh_month"} <= set(zone_kwh.columns):
        st.error(
            "zones.py output does not match the contract: "
            "expected columns block, load_type, kwh_month."
        )
    else:
        model_total = zone_kwh["kwh_month"].sum()
        billed_mean = bills["consumption_kwh"].mean()
        m1, m2, m3 = st.columns(3)
        m1.metric("Inventory estimate (kWh per month)", f"{model_total:,.0f}")
        m2.metric("Billed average (kWh per month)", f"{billed_mean:,.0f}")
        m3.metric("Billed / estimate", f"{billed_mean / model_total:.2f}" if model_total else "n/a")
        zone_fig = go.Figure()
        for load_type, part in zone_kwh.groupby("load_type"):
            zone_fig.add_bar(x=part["block"], y=part["kwh_month"], name=load_type)
        zone_fig.update_layout(barmode="stack", yaxis={"title": "kWh per month"}, margin={"t": 30})
        st.plotly_chart(zone_fig)
        st.caption(
            "Modelled from the inventory, before calibration. The ratio above is a first hint "
            "of the calibration factor; calibrate.py (R7) will fit it properly."
        )

st.caption(
    "Bills table and chart show measured (or, for example data, assumed) values. "
    "Calibration against the bills comes from calibrate.py (R7)."
)
