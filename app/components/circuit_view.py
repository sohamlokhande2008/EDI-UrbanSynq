"""Circuit view (D5 to D7): draws the building wiring as an interactive SVG diagram.

The diagram is generated from the config, nothing is hard-coded.
  compute_positions   where each node goes (by tree depth)
  build_diagram_data  nodes, wires, editable load values and tariff numbers for the browser
  render_html         fills the HTML template with that data
  show_circuit        embeds the result in a Streamlit page

The browser repeats the rollup and bill arithmetic so a changed load updates every
total above it instantly. Python's own numbers (py_kw, py_kwh, py_total) are included
so the page can warn if the two ever disagree.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import networkx as nx

from urbansynq.config_models import load_config
from urbansynq.layout import (
    DEFAULT_DIVERSITY,
    DEFAULT_POWER_FACTOR,
    WEEKS_PER_MONTH,
    load_building,
    rollup_loads,
)

TEMPLATE_PATH = Path(__file__).with_name("circuit_view.html")
THREE_PATH = Path(__file__).with_name("vendor") / "three.min.js"
PLACEHOLDER = "__DIAGRAM_DATA__"
THREE_PLACEHOLDER = "__THREE_JS__"
_THREE_JS_CACHE: str | None = None


def _load_three_js() -> str:
    global _THREE_JS_CACHE
    if _THREE_JS_CACHE is None:
        _THREE_JS_CACHE = THREE_PATH.read_text(encoding="utf-8")
    return _THREE_JS_CACHE
REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_RATE_PER_KWH = 8.0  # assumed flat rate, used only when no tariff can be loaded

COL_W = 240  # horizontal distance between tree levels (px)
ROW_H = 68  # vertical distance between leaf rows (px)
BOX_W = 200
BOX_H = 54
MARGIN = 20


def compute_positions(G: nx.DiGraph) -> dict[str, tuple[int, float]]:
    """Return {node: (depth, row)}.

    Depth is the distance from the root (it becomes the x position).
    Leaves get their own row; every parent is centred on its children.
    """
    root = next(n for n in G if G.in_degree(n) == 0)
    positions: dict[str, tuple[int, float]] = {}
    next_row = [0]

    def place(node: str, depth: int) -> float:
        children = list(G.successors(node))
        if not children:
            row = float(next_row[0])
            next_row[0] += 1
        else:
            rows = [place(child, depth + 1) for child in children]
            row = (rows[0] + rows[-1]) / 2
        positions[node] = (depth, row)
        return row

    place(root, 0)
    return positions


def find_compute_bill():
    """Return Mahajan's compute_bill, or None if bill.py cannot be imported.

    bill.py is meant to live in urbansynq/. Until it is moved there it sits at the
    repo root, so we fall back to that. Delete the fallback once the move is done.
    """
    try:
        from urbansynq.bill import compute_bill
    except ImportError:
        try:
            from bill import compute_bill
        except ImportError:
            return None
    return compute_bill


def _read_tariff(config_path, tariff_path=None):
    """Load the tariff named in the building config. Returns (tariff, error_text)."""
    try:
        from urbansynq.tariff_models import load_tariff

        if tariff_path is None:
            tariff_path = REPO_ROOT / load_config(config_path).tariff_file
        return load_tariff(tariff_path), None
    except Exception as exc:  # a missing or invalid tariff must not break the diagram
        return None, f"tariff not loaded: {exc}"


def _bill_data(tariff, root_result, diversity_factor, power_factor):
    """Return (bill_dict, error_text). bill_dict holds the tariff numbers the browser needs."""
    compute_bill = find_compute_bill()
    if compute_bill is None:
        return None, "bill.py could not be imported"
    try:
        # One kWh at power factor 1 and no demand gives the effective energy rate per unit.
        unit_rate = compute_bill(1.0, 0.0, 1.0, tariff).energy_charge
        demand_kva = root_result["kw"] * diversity_factor / power_factor
        result = compute_bill(root_result["kwh_month"], demand_kva, power_factor, tariff)
    except ValueError as exc:
        return None, f"tariff could not be applied: {exc}"
    return {
        "category": str(getattr(tariff, "category", "")),
        "assumed": bool(getattr(tariff, "assumed", True)),
        "unit_rate": float(unit_rate),
        "billing_unit": str(tariff.billing_unit),
        "demand_rate": float(tariff.demand_charge_per_kva_month),
        "fixed": float(tariff.fixed_charge_per_month),
        "pf_threshold": float(tariff.pf_threshold),
        "pf_penalty_rate": float(tariff.pf_penalty_rate),
        "pf_incentive_rate": float(tariff.pf_incentive_rate),
        "py_total": float(result.total),
    }, None


def build_diagram_data(
    G: nx.DiGraph,
    rollup: dict[str, dict],
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
    diversity_factor: float = DEFAULT_DIVERSITY,
    power_factor: float = DEFAULT_POWER_FACTOR,
    bill: dict | None = None,
    bill_error: str | None = None,
) -> dict:
    """Everything the browser needs to draw and recalculate the diagram."""
    positions = compute_positions(G)
    root = next(n for n in G if G.in_degree(n) == 0)
    nodes = []
    for node_id, (depth, row) in positions.items():
        attrs = G.nodes[node_id]
        r = rollup[node_id]
        load = None
        if attrs["type"] == "load":
            load = {
                "load_type": attrs["load_type"],
                "count": attrs["count"],
                "rating_w": attrs["rating_w"],
                "hours_per_day": attrs["hours_per_day"],
                "days_per_week": attrs["days_per_week"],
            }
        nodes.append(
            {
                "id": node_id,
                "type": attrs["type"],
                "parent": next(iter(G.predecessors(node_id)), None),
                "x": MARGIN + depth * COL_W,
                "y": round(MARGIN + row * ROW_H, 1),
                "rating_kva": attrs.get("rating_kva"),
                "capacity_kwp": attrs.get("capacity_kwp"),
                "load": load,
                "py_kw": r["kw"],
                "py_kwh": r["kwh_month"],
                "assumed": bool(attrs.get("assumed", True)),
            }
        )
    return {
        "title": G.graph.get("name", "Building"),
        "root": root,
        "box_w": BOX_W,
        "box_h": BOX_H,
        "width": max(n["x"] for n in nodes) + BOX_W + MARGIN,
        "height": max(n["y"] for n in nodes) + BOX_H + MARGIN,
        "settings": {
            "diversity": diversity_factor,
            "power_factor": power_factor,
            "weeks_per_month": WEEKS_PER_MONTH,
            "rate_per_kwh": rate_per_kwh,
            "rate_assumed": True,
        },
        "bill": bill,
        "bill_error": bill_error,
        "nodes": nodes,
        "edges": [[parent, child] for parent, child in G.edges],
    }


def _data_for(G, rollup, rate_per_kwh, diversity_factor, power_factor, tariff, tariff_error):
    bill, bill_error = None, tariff_error
    if tariff is not None:
        root = next(n for n in G if G.in_degree(n) == 0)
        bill, bill_error = _bill_data(tariff, rollup[root], diversity_factor, power_factor)
    return build_diagram_data(
        G, rollup, rate_per_kwh, diversity_factor, power_factor, bill, bill_error
    )


def _html_from_data(data: dict) -> str:
    # "</" is escaped so a node id can never close the <script> tag early
    payload = json.dumps(data).replace("</", "<\\/")
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    html = template.replace(PLACEHOLDER, payload)
    if THREE_PLACEHOLDER in html:
        html = html.replace(THREE_PLACEHOLDER, _load_three_js())
    return html


def render_html(
    G: nx.DiGraph,
    rollup: dict[str, dict] | None = None,
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
    diversity_factor: float = DEFAULT_DIVERSITY,
    power_factor: float = DEFAULT_POWER_FACTOR,
    tariff=None,
    tariff_error: str | None = None,
) -> str:
    """Return a complete, self-contained HTML page for this building."""
    if rollup is None:
        rollup = rollup_loads(G, diversity_factor, power_factor)
    data = _data_for(G, rollup, rate_per_kwh, diversity_factor, power_factor, tariff, tariff_error)
    return _html_from_data(data)


def show_circuit(
    config_path: str | Path,
    rollup: dict[str, dict] | None = None,
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
    tariff_path: str | Path | None = None,
) -> None:
    """Embed the diagram in a Streamlit page.

    The tariff is taken from the building config (tariff_file) unless tariff_path is given.
    """
    import streamlit.components.v1 as components

    G = load_building(config_path)
    if rollup is None:
        rollup = rollup_loads(G)
    tariff, tariff_error = _read_tariff(config_path, tariff_path)
    data = _data_for(
        G, rollup, rate_per_kwh, DEFAULT_DIVERSITY, DEFAULT_POWER_FACTOR, tariff, tariff_error
    )
    components.html(
        _html_from_data(data), height=max(820, int(data["height"]) + 360), scrolling=True
    )


def main(argv: list[str]) -> int:
    """Write a standalone preview: python -m app.components.circuit_view in.json out.html"""
    if len(argv) != 3:
        print("usage: python -m app.components.circuit_view <config.json> <out.html>")
        return 1
    G = load_building(argv[1])
    tariff, tariff_error = _read_tariff(argv[1])
    Path(argv[2]).write_text(
        render_html(G, tariff=tariff, tariff_error=tariff_error), encoding="utf-8"
    )
    print(f"Wrote {argv[2]}")
    if tariff_error:
        print(f"Note: {tariff_error} (using the flat placeholder rate)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
