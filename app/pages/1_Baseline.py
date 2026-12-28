"""Baseline page: monthly grid import, solar generation, bills, and calibrated model."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402
from urbansynq.calibrate import calibrate  # noqa: E402

ui.setup(
    "Baseline",
    "📊",
    subtitle="Monthly grid import, rooftop solar generation, and calibrated energy model",
)
source = ui.pick_source()
ui.data_banner(source)
bid = ui.current_bdg2_building()

bills = data_loader.load_bills(source, building_id=bid).copy()
inventory = data_loader.load_inventory(source, building_id=bid).copy()
tariff = data_loader.load_tariff(source)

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

st.subheader("Calibrated Energy Model (ASHRAE Guideline 14)")
mode = st.selectbox("Calibration mode", ["ac_vs_rest", "global", "load_type"], index=0)
cal = calibrate(inventory, bills, tariff, mode=mode)

m1, m2, m3 = st.columns(3)
m1.metric("NMBE (%)", f"{cal.nmbe:+.2f}%", help="Target: within +/-5% monthly")
m2.metric("CV(RMSE) (%)", f"{cal.cv_rmse:.2f}%", help="Target: <= 15% monthly")
m3.metric("ASHRAE Monthly", "PASS" if cal.passes_ashrae_monthly else "FAIL")

cal_fig = go.Figure()
cal_fig.add_bar(
    x=cal.measured_monthly.index,
    y=cal.measured_monthly.values,
    name="Measured (kWh)",
    marker_color="#10b981",
)
cal_fig.add_scatter(
    x=cal.simulated_monthly.index,
    y=cal.simulated_monthly.values,
    name="Calibrated Model (kWh)",
    mode="lines+markers",
    line={"color": "#818cf8", "width": 3},
    marker={"size": 8},
)
cal_fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="rgba(15, 23, 42, 0.92)",
    plot_bgcolor="rgba(15, 23, 42, 0.72)",
    yaxis={"title": "kWh", "gridcolor": "rgba(148, 163, 184, 0.18)"},
    legend={"orientation": "h", "y": 1.08},
    margin={"t": 45, "l": 20, "r": 20, "b": 20},
)
st.plotly_chart(cal_fig, use_container_width=True)

st.write("Fitted scale factors:", cal.scale_factors)
if cal.notes:
    for note in cal.notes:
        st.caption(f"Note: {note}")

st.subheader("Monthly table")
st.dataframe(bills, hide_index=True, use_container_width=True)

# Feature 2: Hourly Load Heatmap & Load-Duration Curve (when hourly data exists)
hourly = data_loader.load_hourly(source, building_id=bid)
if hourly is not None and not hourly.empty:
    st.subheader("Hourly Load Diagnostics")
    hdf = hourly.copy()
    hdf["timestamp"] = pd.to_datetime(hdf["timestamp"])
    hdf["hour"] = hdf["timestamp"].dt.hour
    hdf["dow"] = hdf["timestamp"].dt.day_of_week
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    pivot = (
        hdf.groupby(["dow", "hour"])["kwh"]
        .mean()
        .unstack("hour")
        .reindex(range(7))
    )
    pivot.index = day_names

    hcol, lcol = st.columns(2)
    with hcol:
        hm = go.Figure(
            data=go.Heatmap(
                z=pivot.values,
                x=[f"{h:02d}:00" for h in pivot.columns],
                y=list(pivot.index),
                colorscale="Viridis",
                colorbar={"title": "Mean kWh"},
            )
        )
        hm.update_layout(
            title="Typical Week Load Heatmap (Day × Hour)",
            template="plotly_dark",
            paper_bgcolor="rgba(15, 23, 42, 0.92)",
            plot_bgcolor="rgba(15, 23, 42, 0.72)",
            margin={"t": 45, "l": 20, "r": 20, "b": 20},
        )
        st.plotly_chart(hm, use_container_width=True)

    with lcol:
        sorted_kw = hdf["kwh"].sort_values(ascending=False).reset_index(drop=True)
        ldc = go.Figure()
        ldc.add_scatter(
            x=sorted_kw.index,
            y=sorted_kw.values,
            mode="lines",
            fill="tozeroy",
            line={"color": "#22d3ee", "width": 2.5},
            fillcolor="rgba(34, 211, 238, 0.18)",
            name="Hourly kW",
        )
        ldc.update_layout(
            title="Load-Duration Curve (Sorted Hourly kWh)",
            template="plotly_dark",
            paper_bgcolor="rgba(15, 23, 42, 0.92)",
            plot_bgcolor="rgba(15, 23, 42, 0.72)",
            xaxis={"title": "Hours per year", "gridcolor": "rgba(148, 163, 184, 0.18)"},
            yaxis={"title": "kWh", "gridcolor": "rgba(148, 163, 184, 0.18)"},
            margin={"t": 45, "l": 20, "r": 20, "b": 20},
        )
        st.plotly_chart(ldc, use_container_width=True)
