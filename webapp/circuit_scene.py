"""Embed the repository's Three.js circuit twin in the web workspace."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.components.circuit_view import (
    TEMPLATE_PATH,
    _load_three_js,
    build_diagram_data,
)
from urbansynq.bill import compute_bill
from urbansynq.layout import DEFAULT_DIVERSITY, DEFAULT_POWER_FACTOR, load_building, rollup_loads
from urbansynq.tariff_models import load_tariff

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def circuit_scene_html() -> str:
    """Return the original interactive Three.js scene with current model data."""
    graph = load_building(ROOT / "data" / "building.representative_layout.json")
    loads = rollup_loads(graph)
    root = next(n for n in graph if graph.in_degree(n) == 0)
    tariff = load_tariff(ROOT / "data" / "tariff.example.yaml")
    power_factor = DEFAULT_POWER_FACTOR
    demand = loads[root]["kw"] * DEFAULT_DIVERSITY / power_factor
    unit = compute_bill(1, 0, 1, tariff).energy_charge
    total = compute_bill(loads[root]["kwh_month"], demand, power_factor, tariff).total
    bill = {
        "category": tariff.category,
        "assumed": tariff.assumed,
        "energy_rate": unit,
        "billing_unit": tariff.billing_unit,
        "demand_rate": tariff.demand_charge_per_kva_month,
        "fixed_charge": tariff.fixed_charge_per_month,
        "pf_threshold": tariff.pf_threshold,
        "pf_penalty_rate": tariff.pf_penalty_rate,
        "pf_incentive_rate": tariff.pf_incentive_rate,
        "py_total": total,
    }
    data = build_diagram_data(graph, loads, bill=bill)
    data["title"] = "Representative electrical network"
    payload = json.dumps(data).replace("</", "<\\/")
    html = TEMPLATE_PATH.read_text(encoding="utf-8")
    html = html.replace("__DIAGRAM_DATA__", payload).replace("__THREE_JS__", _load_three_js())
    # The original scene's bill calculation uses the same tariff units as Python.
    html = html.replace(
        "energy = kwh * BILL.energy_rate;",
        'energy = kwh * BILL.energy_rate / (BILL.billing_unit === "kVAh" ? S.power_factor : 1);',
    )
    overrides = """
<style>
  body { padding: 12px; background: #0b1524; }
  h1 { font-size: 17px; }
  .stage-wrap { height: 480px; flex: 1 1 420px; }
  .panel { flex: 0 0 240px; }
  @media (max-width: 730px) {
    .stage-wrap { height: 420px; flex-basis: 100%; }
    .panel { flex: 1 1 100%; }
    .engine-hud { display: none; }
  }
</style>
"""
    sizing = """
<script>
  window.addEventListener("error", function (event) {
    if (/webgl|three is not defined/i.test(event.message || "")) {
      parent.postMessage({type: "urbansynq-twin-unavailable"}, "*");
    }
  });
</script>
"""
    resize = """
<script>
  function reportSize() {
    parent.postMessage({
      type: "urbansynq-twin-size",
      height: Math.ceil(document.body.getBoundingClientRect().height)
    }, "*");
  }
  if (window.ResizeObserver) new ResizeObserver(reportSize).observe(document.body);
  window.addEventListener("load", reportSize);
  window.addEventListener("resize", reportSize);
</script>
"""
    html = html.replace("</head>", overrides + sizing + "</head>")
    return html.replace("</body>", resize + "</body>")
