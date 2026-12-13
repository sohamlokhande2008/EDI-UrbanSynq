"""Circuit view page: the building's wiring, drawn from the building config."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app import data_loader, ui  # noqa: E402
from app.components.circuit_view import show_circuit  # noqa: E402

ui.setup("Circuit view", "🔌")
source = ui.pick_source()
ui.data_banner(source)

st.caption(
    "The diagram is drawn from the building config. Click a load to change it and the totals "
    "above it update. The electricity rate is a placeholder until bill.py is ready, and the "
    "diversity factor (0.7) and power factor (0.9) behind the loading numbers are assumed."
)
show_circuit(data_loader.building_path(source))
