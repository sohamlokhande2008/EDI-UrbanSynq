"""BDG2 Train / Test Benchmark: separate training and unseen testing evaluation."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from app import ui  # noqa: E402
from urbansynq.benchmark import run_bdg2_benchmark  # noqa: E402
from urbansynq.data_sources.bdg2 import load_metadata  # noqa: E402

ui.setup(
    "Train / Test Benchmark",
    "🧪",
    subtitle="Separate BDG2 training (5 buildings) vs. unseen testing (3 buildings) evaluation",
)

mode = st.sidebar.selectbox(
    "Calibration mode",
    ["ac_vs_rest", "global", "load_type"],
    index=0,
    help="Scale factors are fit ONLY on the training split, then tested out-of-sample.",
)

bench = run_bdg2_benchmark(mode=mode)
train_agg = bench.aggregate_metrics("train")
test_agg = bench.aggregate_metrics("test")

st.info(
    "No data leakage: calibration scale factors are learned strictly from the **5 BDG2 Training "
    "buildings**, then frozen and evaluated on the **3 unseen Testing buildings** "
    "(Education, Office, Assembly)."
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Train Mean CV(RMSE)", f"{train_agg['cv_rmse']:.2f}%", f"R² = {train_agg['r2']:.3f}")
c2.metric("Test Mean CV(RMSE)", f"{test_agg['cv_rmse']:.2f}%", f"R² = {test_agg['r2']:.3f}")
c3.metric("Test Mean |NMBE|", f"{test_agg['nmbe']:.2f}%", "Target ≤ 5%")
c4.metric("Unseen Pass Rate", f"{test_agg['pass_rate']:.0f}%", "ASHRAE Guideline 14")

st.write("**Learned training scale factors:**", bench.learned_scales)

summary_df = bench.summary_table()

col_l, col_r = st.columns(2)
with col_l:
    st.subheader("Train vs. Test CV(RMSE) (%)")
    colors = ["#06b6d4" if s == "TRAIN" else "#ec4899" for s in summary_df["Split"]]
    bar = go.Figure()
    bar.add_bar(
        x=summary_df["Building"],
        y=summary_df["CV(RMSE) (%)"],
        marker_color=colors,
        text=summary_df["Split"],
        textposition="outside",
    )
    bar.add_hline(
        y=15.0,
        line_dash="dash",
        line_color="#f59e0b",
        annotation_text="ASHRAE 14 Limit (15%)",
    )
    bar.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0.92)",
        plot_bgcolor="rgba(15, 23, 42, 0.72)",
        yaxis={"title": "CV(RMSE) (%)", "gridcolor": "rgba(148, 163, 184, 0.18)"},
        xaxis={"tickangle": -25},
        margin={"t": 30, "l": 20, "r": 20, "b": 60},
    )
    st.plotly_chart(bar, use_container_width=True)

with col_r:
    st.subheader("Unseen Test Building Forecast")
    test_names = [r.building_id for r in bench.test_results]
    pick = st.selectbox("Select unseen test building", test_names)
    rec = next(r for r in bench.test_results if r.building_id == pick)
    fc = go.Figure()
    fc.add_bar(
        x=rec.measured.index,
        y=rec.measured.values,
        name="Measured (kWh)",
        marker_color="#10b981",
    )
    fc.add_scatter(
        x=rec.predicted.index,
        y=rec.predicted.values,
        name="Model Prediction (kWh)",
        mode="lines+markers",
        line={"color": "#ec4899", "width": 3},
        marker={"size": 8},
    )
    fc.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0.92)",
        plot_bgcolor="rgba(15, 23, 42, 0.72)",
        yaxis={"title": "kWh", "gridcolor": "rgba(148, 163, 184, 0.18)"},
        legend={"orientation": "h", "y": 1.1},
        margin={"t": 40, "l": 20, "r": 20, "b": 20},
    )
    st.plotly_chart(fc, use_container_width=True)

st.subheader("Per-Building Benchmark Results")
st.dataframe(summary_df, hide_index=True, use_container_width=True)

# Feature 1: Energy Use Intensity (EUI, kWh/m2/yr) Benchmarking
st.subheader("Energy Use Intensity (EUI) Benchmarking")
eui_rows = []
for rec in (*bench.train_results, *bench.test_results):
    annual_kwh = float(rec.measured.sum()) * (12.0 / max(1, rec.n_months))
    eui = annual_kwh / rec.sqm if rec.sqm > 0 else 0.0
    eui_rows.append(
        {
            "Building": rec.building_id,
            "Type": rec.usage,
            "Split": rec.split.upper(),
            "EUI (kWh/m²/yr)": round(eui, 1),
        }
    )
eui_df = pd.DataFrame(eui_rows).sort_values("EUI (kWh/m²/yr)", ascending=False)
eui_fig = go.Figure()
eui_fig.add_bar(
    x=eui_df["Building"],
    y=eui_df["EUI (kWh/m²/yr)"],
    marker_color=["#06b6d4" if s == "TRAIN" else "#ec4899" for s in eui_df["Split"]],
    text=eui_df["EUI (kWh/m²/yr)"].map(lambda v: f"{v:.1f}"),
    textposition="outside",
)
eui_fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="rgba(15, 23, 42, 0.92)",
    plot_bgcolor="rgba(15, 23, 42, 0.72)",
    yaxis={"title": "kWh / m² / year", "gridcolor": "rgba(148, 163, 184, 0.18)"},
    xaxis={"tickangle": -25},
    margin={"t": 30, "l": 20, "r": 20, "b": 60},
)
st.plotly_chart(eui_fig, use_container_width=True)

st.subheader("Separate Training & Testing Datasets")
t_col, v_col = st.columns(2)
train_meta = load_metadata(split="train")
test_meta = load_metadata(split="test")

with t_col:
    st.markdown("**Training Dataset (`split = train`)**")
    st.dataframe(pd.DataFrame(train_meta), hide_index=True, use_container_width=True)
    st.download_button(
        "Download Train Metadata CSV",
        data=train_meta.to_csv(index=False).encode("utf-8"),
        file_name="bdg2_train_metadata.csv",
        mime="text/csv",
    )

with v_col:
    st.markdown("**Testing Dataset (`split = test`)**")
    st.dataframe(pd.DataFrame(test_meta), hide_index=True, use_container_width=True)
    st.download_button(
        "Download Test Metadata CSV",
        data=test_meta.to_csv(index=False).encode("utf-8"),
        file_name="bdg2_test_metadata.csv",
        mime="text/csv",
    )
