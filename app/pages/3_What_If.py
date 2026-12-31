"""What-if page: interactive savings scenarios & payback simulator."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import pvlib  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402
from urbansynq import contracts, payback, scenarios  # noqa: E402
from urbansynq.solar import solar_hourly  # noqa: E402


@st.cache_data(show_spinner=False)
def _load_weather(lat: float, lon: float) -> tuple[pd.DataFrame, bool]:
    """Fetch PVGIS TMY weather, falling back to offline clear-sky if unreachable."""
    if not (os.environ.get("CI") or os.environ.get("PYTEST_CURRENT_TEST")):
        try:
            return pvlib.iotools.get_pvgis_tmy(lat, lon, timeout=8)[0], True
        except Exception:
            pass
    times = pd.date_range("2025-01-01", "2026-01-01", freq="h", inclusive="left", tz="UTC")
    cs = pvlib.location.Location(lat, lon).get_clearsky(times)
    cs["temp_air"] = 28.0
    cs["wind_speed"] = 2.0
    return cs, False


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
    subtitle="Interactive solar, power-factor, load-shifting, and peak-demand simulator",
)
source = ui.pick_source()
ui.data_banner(source)
bid = ui.current_bdg2_building()

bills = data_loader.load_bills(source, building_id=bid)
building = data_loader.load_building_config(source, building_id=bid)
tariff = data_loader.load_tariff(source)

st.info(
    "All savings shown below are **modelled projections** (`label='modelled'`), "
    "calculated against the selected data source's bills, building config, and tariff."
)

# Interactive scenario controls
s1, s2, s3, s4 = st.columns(4)
shift_kwh = s1.slider("Load shift (kWh/mo)", 100, 3000, 500, step=100)
extra_kwp = s2.slider("Solar expansion (kWp)", 5, 100, 15, step=5)
target_pf = s3.slider("Target power factor", 0.90, 0.99, 0.98, step=0.01)
demand_pct = s4.slider("Demand reduction (%)", 5, 30, 10, step=5)

loc = building.building.location
weather, is_pvgis = _load_weather(loc.lat, loc.lon)
if not is_pvgis:
    st.caption("PVGIS TMY offline/unreachable — using clear-sky weather fallback (assumed).")

solar_cfg = building.solar
existing_hourly = (
    solar_hourly(
        solar_cfg.capacity_kwp,
        loc.lat,
        loc.lon,
        solar_cfg.tilt_deg,
        solar_cfg.azimuth_deg,
        weather=weather,
    )
    if solar_cfg is not None
    else None
)
expansion_hourly = (
    solar_hourly(
        float(extra_kwp),
        loc.lat,
        loc.lon,
        solar_cfg.tilt_deg,
        solar_cfg.azimuth_deg,
        weather=weather,
    )
    if solar_cfg is not None
    else None
)

# Run all 6 core scenarios so the comparison table is always live.
# Comparing expected and actual solar needs real generation readings.
has_generation = bills["solar_generation_kwh"].sum() > 0
results = [
    *(
        [scenarios.apply_existing_solar(bills, building, tariff, hourly=existing_hourly)]
        if has_generation
        else []
    ),
    scenarios.apply_self_consumption(bills, building, tariff),
    scenarios.apply_load_shift(bills, building, tariff, shift_kwh_per_month=float(shift_kwh)),
    scenarios.apply_solar_expansion(
        bills,
        building,
        tariff,
        extra_kwp=float(extra_kwp),
        cost_per_kwp=45000.0,
        hourly=expansion_hourly,
    ),
    scenarios.apply_pf_correction(
        bills,
        building,
        tariff,
        target_pf=target_pf,
        cost_per_kvar=1200.0,
    ),
    scenarios.apply_demand_reduction(
        bills,
        building,
        tariff,
        percent=float(demand_pct),
        cost=50000,
    ),
]

selected = st.selectbox("Inspect scenario", contracts.SCENARIO_NAMES[:-1])
st.write(DESCRIPTIONS[selected])

sel_res = next(r for r in results if r.name == selected)
pb = payback.payback_years(sel_res.cost, sel_res.annual_saving) if sel_res.cost else None

k1, k2, k3, k4 = st.columns(4)
k1.metric("Annual saving (INR/yr)", f"{sel_res.annual_saving:,.0f}")
k2.metric("CO2 avoided (kg/yr)", f"{sel_res.co2_saved_kg:,.0f}")
k3.metric("New max demand (kVA)", f"{sel_res.new_max_demand_kva:,.1f}")
k4.metric("Payback (years)", f"{pb:.1f}" if pb is not None else "N/A")

rows = []
for r in results:
    p_yrs = payback.payback_years(r.cost, r.annual_saving) if r.cost else None
    rows.append(
        {
            "Scenario": r.name,
            "Annual saving (INR)": round(r.annual_saving, 0),
            "CO2 saved (kg/yr)": round(r.co2_saved_kg, 0),
            "New max demand (kVA)": round(r.new_max_demand_kva, 1),
            "Capex (INR)": round(r.cost, 0) if r.cost is not None else None,
            "Payback (years)": round(p_yrs, 2) if p_yrs is not None else None,
            "Label": r.label,
        }
    )
df_rows = pd.DataFrame(rows)

st.subheader("Annual Savings Comparison (Modelled)")
fig = go.Figure()
fig.add_bar(
    x=df_rows["Scenario"],
    y=df_rows["Annual saving (INR)"],
    marker_color=["#06b6d4", "#10b981", "#818cf8", "#f59e0b", "#ec4899", "#38bdf8"],
)
fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="rgba(15, 23, 42, 0.92)",
    plot_bgcolor="rgba(15, 23, 42, 0.72)",
    yaxis={"title": "Annual Saving (INR)", "gridcolor": "rgba(148, 163, 184, 0.18)"},
    margin={"t": 25, "l": 20, "r": 20, "b": 20},
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("All Scenarios Table")
st.dataframe(df_rows, hide_index=True, use_container_width=True)
