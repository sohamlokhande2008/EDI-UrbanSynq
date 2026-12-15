"""Circuit view (D5 and D6): draws the building wiring as an interactive SVG diagram.

The diagram is generated from the config, nothing is hard-coded.
  compute_positions   where each node goes (by tree depth)
  build_diagram_data  nodes, wires and editable load values for the browser
  render_html         fills the HTML template with that data
  show_circuit        embeds the result in a Streamlit page

The browser repeats the rollup arithmetic so a changed load updates every
total above it instantly. Python's own numbers (py_kw, py_kwh) are included
so the page can warn if the two ever disagree.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import networkx as nx

from urbansynq.layout import (
    DEFAULT_DIVERSITY,
    DEFAULT_POWER_FACTOR,
    WEEKS_PER_MONTH,
    load_building,
    rollup_loads,
)

TEMPLATE_PATH = Path(__file__).with_name("circuit_view.html")
PLACEHOLDER = "__DIAGRAM_DATA__"

DEFAULT_RATE_PER_KWH = 8.0  # assumed placeholder (Rs per kWh) until bill.py is ready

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


def build_diagram_data(
    G: nx.DiGraph,
    rollup: dict[str, dict],
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
    diversity_factor: float = DEFAULT_DIVERSITY,
    power_factor: float = DEFAULT_POWER_FACTOR,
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
        "nodes": nodes,
        "edges": [[parent, child] for parent, child in G.edges],
    }


def _html_from_data(data: dict) -> str:
    # "</" is escaped so a node id can never close the <script> tag early
    payload = json.dumps(data).replace("</", "<\\/")
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return template.replace(PLACEHOLDER, payload)


def render_html(
    G: nx.DiGraph,
    rollup: dict[str, dict] | None = None,
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
    diversity_factor: float = DEFAULT_DIVERSITY,
    power_factor: float = DEFAULT_POWER_FACTOR,
) -> str:
    """Return a complete, self-contained HTML page for this building."""
    if rollup is None:
        rollup = rollup_loads(G, diversity_factor, power_factor)
    data = build_diagram_data(G, rollup, rate_per_kwh, diversity_factor, power_factor)
    return _html_from_data(data)


def show_circuit(
    config_path: str | Path,
    rollup: dict[str, dict] | None = None,
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
) -> None:
    """Embed the diagram in a Streamlit page."""
    import streamlit.components.v1 as components

    G = load_building(config_path)
    if rollup is None:
        rollup = rollup_loads(G)
    data = build_diagram_data(G, rollup, rate_per_kwh)
    components.html(_html_from_data(data), height=max(820, int(data["height"]) + 360), scrolling=True)


def main(argv: list[str]) -> int:
    """Write a standalone preview file: python -m app.components.circuit_view in.json out.html"""
    if len(argv) != 3:
        print("usage: python -m app.components.circuit_view <config.json> <out.html>")
        return 1
    G = load_building(argv[1])
    Path(argv[2]).write_text(render_html(G), encoding="utf-8")
    print(f"Wrote {argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))