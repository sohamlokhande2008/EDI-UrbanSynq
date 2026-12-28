"""UrbanSynq dashboard entry point. Run with: streamlit run app/Home.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # lets the page import urbansynq and app.* from any folder
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402
from app.components.circuit_view import show_circuit  # noqa: E402
from urbansynq.benchmark import run_bdg2_benchmark  # noqa: E402

ui.setup(
    "UrbanSynq AI Energy Twin",
    "⚡",
    subtitle=(
        "State-of-the-art BDG2 Building Energy Calibration, "
        "Real-Time 3D Electrical Topology & What-If Simulator"
    ),
)

bench = run_bdg2_benchmark("ac_vs_rest")
train_agg = bench.aggregate_metrics("train")
test_agg = bench.aggregate_metrics("test")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Training Buildings", f"{int(train_agg['count'])}", "BDG2 Education")
k2.metric("Unseen Test Buildings", f"{int(test_agg['count'])}", "Edu / Office / Assembly")
k3.metric("Test CV(RMSE)", f"{test_agg['cv_rmse']:.2f}%", "ASHRAE Limit ≤ 15%")
k4.metric("Test ASHRAE 14 Pass", f"{test_agg['pass_rate']:.0f}%", f"R² = {test_agg['r2']:.3f}")

st.info(
    "**Focus Mode — Public BDG2 & Synthetic Data:** The college simulation is currently on hold. "
    "All models are trained and validated on **separate BDG2 training & unseen testing datasets**."
)

st.subheader("Live Real-Time 3D Building Topology Preview")
st.caption(
    "Watch the 3D electrical model construct itself in real time. Drag to orbit, "
    "scroll to zoom, click any block to edit loads live, or press **Replay 3D Build**."
)
show_circuit(data_loader.building_path("bdg2"))

st.subheader("Explore the Platform")
p1, p2, p3, p4 = st.columns(4)
with p1:
    st.page_link("pages/1_Baseline.py", label="Baseline & Calibration", icon="📊")
with p2:
    st.page_link("pages/2_Circuit_View.py", label="3D Circuit Studio", icon="🧊")
with p3:
    st.page_link("pages/3_What_If.py", label="What-If Simulator", icon="🔧")
with p4:
    st.page_link("pages/4_Train_Test_Benchmark.py", label="Train / Test Benchmark", icon="🧪")

st.subheader("How to read the numbers")
cols = st.columns(len(ui.LEGEND))
card_styles = {
    "measured": ("us-card-measured", "#10b981"),
    "modelled": ("us-card-modelled", "#6366f1"),
    "assumed": ("us-card-assumed", "#f59e0b"),
}
for col, (name, meaning) in zip(cols, ui.LEGEND.items(), strict=True):
    cls, accent = card_styles[name]
    col.markdown(
        f'<div class="us-card {cls}">'
        f'<span class="us-badge" style="background:{accent};color:#fff;">{name}</span>'
        f'<div style="font-size:0.94rem;">{meaning.capitalize()}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

st.subheader("Data sources")
status = pd.DataFrame(
    [
        {
            "Source": s.label,
            "Ready": "yes" if s.available else "on hold",
            "Real data": "yes" if s.is_real else "no",
            "Note": s.note,
        }
        for s in data_loader.SOURCES.values()
    ]
)
st.dataframe(status, hide_index=True, use_container_width=True)
