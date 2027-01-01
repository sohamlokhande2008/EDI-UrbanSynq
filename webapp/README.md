# UrbanSynq web workspace

The browser workspace uses the existing BDG2 calibration, benchmark, scenario and
reporting modules. The Circuit view opens the repository's original Three.js
digital twin by default. Its 2D view remains available when WebGL is unavailable.

## Run locally

From the repository root, install the existing requirements and start the workspace.

```bash
python -m pip install -r requirements.txt
python -m uvicorn web.server:app --host 127.0.0.1 --port 8502
```

Open http://127.0.0.1:8502 in a browser. Use `--port` to choose another port.
The redesigned workspace opens at the root URL. The earlier dashboard remains
available at `/legacy`, and its original API routes remain available.
The standalone standard-library server can also be started with
`python -m webapp.server`. The existing Streamlit app remains available.

## Build a portable site

```bash
python -m webapp.build_static --out site --single-file UrbanSynq-preview.html
```

Open the single HTML file directly, or serve the files in `site` using a static
web host. The build snapshots the model outputs and bundles the Three.js scene
locally. No CDN is needed. Rebuild after changing the model or data.

The static version includes the overview, hourly diagnostics, calibration, benchmark, 3D circuit,
2D circuit and demand, power-factor and solar expansion previews. Load shifting,
existing-solar checks and self-consumption inputs require the Python workspace.
The static report uses the browser print dialog to save a PDF. The Python
workspace generates a PDF with the existing report module.

## Interpretation

The circuit represents the assumed layout in `data/building.representative_layout.json`.
It is independent of the selected BDG2 meter. Edits in the 3D scene update the
displayed load rollup and example bill for that session. They do not change
the repository's configuration or measured BDG2 data.

BDG2 readings are measured electricity data. Inventory, seasonal shapes,
power factor, tariff and circuit ratings are illustrative assumptions.
Calibration fits use the months shown. The benchmark separately evaluates
shared factors on the repository's held-out building split.

Hourly diagnostics use the available meter readings. The heatmap averages
readings by weekday and hour. The duration curve ranks one-hour average loads
and samples up to 121 points across the recorded hours.
