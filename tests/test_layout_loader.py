"""Tests for urbansynq.layout.load_building."""

import json
from pathlib import Path

import networkx as nx
import pytest

from urbansynq.layout import load_building

EXAMPLE = Path(__file__).resolve().parent.parent / "data" / "building.example.json"


def write_config(tmp_path, nodes):
    """Write a small valid config with the given nodes and return its path."""
    cfg = {
        "building": {"name": "t", "location": {"lat": 18.5, "lon": 73.8}},
        "tariff_file": "t.yaml",
        "emissions_factor_kg_per_kwh": 0.82,
        "nodes": nodes,
    }
    path = tmp_path / "b.json"
    path.write_text(json.dumps(cfg))
    return path


GRID = {"id": "grid", "type": "utility"}


def test_example_is_a_tree():
    G = load_building(EXAMPLE)
    assert isinstance(G, nx.DiGraph)
    assert G.number_of_nodes() == 16
    assert G.number_of_edges() == 15
    assert nx.is_arborescence(G)


def test_edges_point_parent_to_child():
    G = load_building(EXAMPLE)
    assert G.has_edge("main", "blockA")
    assert not G.has_edge("blockA", "main")


def test_node_attributes_kept():
    G = load_building(EXAMPLE)
    assert G.nodes["blockA"]["rating_kva"] == 60
    assert G.nodes["blockA_lights"]["count"] == 120


def test_cycle_is_rejected(tmp_path):
    # a -> b -> a, neither connected to the grid
    nodes = [
        GRID,
        {"id": "a", "type": "panel", "parent": "b", "rating_kva": 10},
        {"id": "b", "type": "panel", "parent": "a", "rating_kva": 10},
    ]
    with pytest.raises(ValueError, match="cycle"):
        load_building(write_config(tmp_path, nodes))


def test_missing_parent_is_rejected(tmp_path):
    nodes = [GRID, {"id": "a", "type": "panel", "parent": "ghost", "rating_kva": 10}]
    with pytest.raises(ValueError, match="does not exist"):
        load_building(write_config(tmp_path, nodes))

# --- Load rollup (D4) -------------------------------------------------------

WEEKS_PER_MONTH = 52 / 12
DEFAULT_DIVERSITY = 0.7  # assumed: share of connected load running at the same time
DEFAULT_POWER_FACTOR = 0.9  # assumed: converts kW to kVA


def rollup_loads(
    G: nx.DiGraph,
    diversity_factor: float = DEFAULT_DIVERSITY,
    power_factor: float = DEFAULT_POWER_FACTOR,
) -> dict[str, dict]:
    """Add up connected load from the leaves to the root.

    Returns, for every node:
      kw          connected load below this node (kW, no diversity applied)
      kwh_month   energy used per month below this node (kWh)
      loading_pct estimated demand / rating x 100 (None if the node has no rating)
      overloaded  True if loading_pct is above 100

    Solar nodes add nothing: they generate rather than consume.
    """
    if not 0 < diversity_factor <= 1:
        raise ValueError("diversity_factor must be between 0 and 1")
    if not 0 < power_factor <= 1:
        raise ValueError("power_factor must be between 0 and 1")

    result: dict[str, dict] = {}
    # reversed topological order = children are always processed before parents
    for node in reversed(list(nx.topological_sort(G))):
        attrs = G.nodes[node]
        kind = attrs["type"]

        if kind == "load":
            kw = attrs["count"] * attrs["rating_w"] / 1000
            kwh = kw * attrs["hours_per_day"] * attrs["days_per_week"] * WEEKS_PER_MONTH
        elif kind == "solar":
            kw, kwh = 0.0, 0.0
        else:
            children = list(G.successors(node))
            kw = sum(result[c]["kw"] for c in children)
            kwh = sum(result[c]["kwh_month"] for c in children)

        rating = attrs.get("rating_kva")
        if rating:
            demand_kva = kw * diversity_factor / power_factor
            loading_pct = demand_kva / rating * 100
            overloaded = loading_pct > 100
        else:
            loading_pct, overloaded = None, False

        result[node] = {
            "kw": kw,
            "kwh_month": kwh,
            "loading_pct": loading_pct,
            "overloaded": overloaded,
        }
    return result