"""Tests for urbansynq.layout: load_building() and rollup_loads().

The test building is a tiny tree with totals you can add up in your head:

    grid
    └── tx1 (transformer, 100 kVA)
        └── main (panel, 50 kVA)
            ├── blockA (panel, 20 kVA)
            │   ├── A_lights  10 x 100 W = 1 kW   (10 h/day, 6 days/week)
            │   └── A_fans     5 x 400 W = 2 kW   (10 h/day, 6 days/week)
            └── blockB (panel, 20 kVA)
                └── B_ac       4 x 1500 W = 6 kW  ( 5 h/day, 6 days/week)

Expected connected kW:  blockA = 3, blockB = 6, main = 9, tx1 = 9, grid = 9
Expected loading %:     blockA = 3/20 = 15, blockB = 6/20 = 30,
                        main = 9/50 = 18, tx1 = 9/100 = 9

Layout of this file
  A. load_building: graph structure
  B. rollup_loads: totals (the core P5 check)
  C. Edge cases and assumptions (agree these with the owner of layout.py)
"""

import json

import networkx as nx
import pytest

from urbansynq.layout import (
    DEFAULT_DIVERSITY,
    DEFAULT_POWER_FACTOR,
    load_building,
    rollup_loads,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load(node_id, parent, load_type, count, rating_w, hours, days):
    return {
        "id": node_id,
        "type": "load",
        "parent": parent,
        "load_type": load_type,
        "count": count,
        "rating_w": rating_w,
        "hours_per_day": hours,
        "days_per_week": days,
    }


def _config(nodes: list) -> dict:
    """Building config in the shared contract format (all values example/assumed)."""
    return {
        "building": {
            "name": "Test building",
            "floor_area_m2": None,
            "location": {"lat": 18.52, "lon": 73.86},
        },
        "tariff_file": "data/tariff.example.yaml",
        "emissions_factor_kg_per_kwh": 0.82,
        "emissions_factor_assumed": True,
        "solar": {
            "capacity_kwp": 1.0,
            "tilt_deg": 18.0,
            "azimuth_deg": 180.0,
            "install_year": 2026,
            "assumed": True,
        },
        "nodes": nodes,
    }


def _write(tmp_path, nodes: list):
    path = tmp_path / "building.json"
    path.write_text(json.dumps(_config(nodes)), encoding="utf-8")
    return path


TINY_TREE_NODES = [
    {"id": "grid", "type": "utility"},
    {"id": "tx1", "type": "transformer", "parent": "grid", "rating_kva": 100},
    {"id": "main", "type": "panel", "parent": "tx1", "rating_kva": 50},
    {"id": "blockA", "type": "panel", "parent": "main", "rating_kva": 20},
    {"id": "blockB", "type": "panel", "parent": "main", "rating_kva": 20},
    _load("A_lights", "blockA", "lighting", 10, 100, 10, 6),
    _load("A_fans", "blockA", "fans", 5, 400, 10, 6),
    _load("B_ac", "blockB", "ac", 4, 1500, 5, 6),
]


@pytest.fixture
def tiny_graph(tmp_path):
    return load_building(_write(tmp_path, TINY_TREE_NODES))


@pytest.fixture
def rollup(tiny_graph):
    return rollup_loads(tiny_graph)


# ---------------------------------------------------------------------------
# A. load_building: graph structure
# ---------------------------------------------------------------------------

def test_load_building_returns_a_directed_tree(tiny_graph):
    assert isinstance(tiny_graph, nx.DiGraph)
    assert nx.is_arborescence(tiny_graph)  # one root, no loops, every node reachable


def test_all_nodes_are_present(tiny_graph):
    expected = {"grid", "tx1", "main", "blockA", "blockB", "A_lights", "A_fans", "B_ac"}
    assert set(tiny_graph.nodes) == expected


def test_edges_point_from_parent_to_child(tiny_graph):
    assert set(tiny_graph.successors("grid")) == {"tx1"}
    assert set(tiny_graph.successors("main")) == {"blockA", "blockB"}
    assert set(tiny_graph.successors("blockA")) == {"A_lights", "A_fans"}
    assert set(tiny_graph.successors("blockB")) == {"B_ac"}


def test_root_is_the_grid(tiny_graph):
    roots = [n for n in tiny_graph.nodes if tiny_graph.in_degree(n) == 0]
    assert roots == ["grid"]


# ---------------------------------------------------------------------------
# B. rollup_loads: totals
# ---------------------------------------------------------------------------

def test_every_node_has_a_rollup_entry(tiny_graph, rollup):
    assert set(rollup) == set(tiny_graph.nodes)
    for entry in rollup.values():
        assert {"kw", "kwh_month", "loading_pct"} <= set(entry)


def test_load_kw_is_count_times_rating(rollup):
    assert rollup["A_lights"]["kw"] == pytest.approx(1.0)  # 10 x 100 W
    assert rollup["A_fans"]["kw"] == pytest.approx(2.0)    # 5 x 400 W
    assert rollup["B_ac"]["kw"] == pytest.approx(6.0)      # 4 x 1500 W


def test_panel_kw_is_sum_of_children(rollup):
    assert rollup["blockA"]["kw"] == pytest.approx(3.0)  # 1 + 2
    assert rollup["blockB"]["kw"] == pytest.approx(6.0)


def test_upstream_kw_totals(rollup):
    assert rollup["main"]["kw"] == pytest.approx(9.0)  # 3 + 6
    assert rollup["tx1"]["kw"] == pytest.approx(9.0)
    assert rollup["grid"]["kw"] == pytest.approx(9.0)


def test_kwh_month_adds_up_the_tree(rollup):
    a = rollup["A_lights"]["kwh_month"] + rollup["A_fans"]["kwh_month"]
    assert rollup["blockA"]["kwh_month"] == pytest.approx(a)
    assert rollup["blockB"]["kwh_month"] == pytest.approx(rollup["B_ac"]["kwh_month"])
    assert rollup["main"]["kwh_month"] == pytest.approx(
        rollup["blockA"]["kwh_month"] + rollup["blockB"]["kwh_month"]
    )
    assert rollup["grid"]["kwh_month"] == pytest.approx(rollup["main"]["kwh_month"])


def test_kwh_month_is_proportional_to_kw_hours_and_days(rollup):
    # Same hours and days: fans (2 kW) use twice the energy of lights (1 kW).
    lights = rollup["A_lights"]["kwh_month"]
    assert lights > 0
    assert rollup["A_fans"]["kwh_month"] == pytest.approx(2 * lights)
    # AC: 6 kW for 5 h/day = 30 kWh/day-units vs lights 1 kW for 10 h = 10, so 3x.
    assert rollup["B_ac"]["kwh_month"] == pytest.approx(3 * lights)


# ---------------------------------------------------------------------------
# C. Edge cases and assumptions (agree these with the layout.py owner)
# ---------------------------------------------------------------------------
# ASSUMPTION: loading_pct = connected kW / rating_kva x 100 (power factor 1).
# If the owner uses a different power factor, update the expected numbers.

def test_loading_pct_for_panels_and_transformer(rollup):
    def loading_pct(kw, rating_kva):
        return kw * DEFAULT_DIVERSITY / DEFAULT_POWER_FACTOR / rating_kva * 100

    assert rollup["blockA"]["loading_pct"] == pytest.approx(loading_pct(3.0, 20.0))
    assert rollup["blockB"]["loading_pct"] == pytest.approx(loading_pct(6.0, 20.0))
    assert rollup["main"]["loading_pct"] == pytest.approx(loading_pct(9.0, 50.0))
    assert rollup["tx1"]["loading_pct"] == pytest.approx(loading_pct(9.0, 100.0))


def test_zero_count_load_adds_nothing(tmp_path):
    nodes = [
        {"id": "grid", "type": "utility"},
        {"id": "main", "type": "panel", "parent": "grid", "rating_kva": 10},
        _load("L1", "main", "lighting", 0, 100, 8, 6),
        _load("L2", "main", "fans", 3, 100, 8, 6),
    ]
    result = rollup_loads(load_building(_write(tmp_path, nodes)))
    assert result["L1"]["kw"] == pytest.approx(0.0)
    assert result["L1"]["kwh_month"] == pytest.approx(0.0)
    assert result["main"]["kw"] == pytest.approx(0.3)  # only L2: 3 x 100 W


def test_zero_hours_means_zero_energy_but_still_connected_kw(tmp_path):
    nodes = [
        {"id": "grid", "type": "utility"},
        {"id": "main", "type": "panel", "parent": "grid", "rating_kva": 10},
        _load("L1", "main", "lighting", 10, 100, 0, 6),
    ]
    result = rollup_loads(load_building(_write(tmp_path, nodes)))
    assert result["L1"]["kw"] == pytest.approx(1.0)
    assert result["L1"]["kwh_month"] == pytest.approx(0.0)
    assert result["main"]["kwh_month"] == pytest.approx(0.0)


def test_building_with_no_loads_rolls_up_to_zero(tmp_path):
    nodes = [
        {"id": "grid", "type": "utility"},
        {"id": "main", "type": "panel", "parent": "grid", "rating_kva": 10},
    ]
    result = rollup_loads(load_building(_write(tmp_path, nodes)))
    assert result["main"]["kw"] == pytest.approx(0.0)
    assert result["grid"]["kwh_month"] == pytest.approx(0.0)


def test_unknown_parent_raises(tmp_path):
    # ASSUMPTION: a node whose parent does not exist raises ValueError.
    nodes = [
        {"id": "grid", "type": "utility"},
        {"id": "main", "type": "panel", "parent": "ghost", "rating_kva": 10},
    ]
    with pytest.raises(ValueError):
        load_building(_write(tmp_path, nodes))


def test_negative_load_values_raise(tmp_path):
    # ASSUMPTION: negative count or rating is rejected (ValueError, which includes
    # Pydantic's ValidationError). Change this if the owner decides differently.
    nodes = [
        {"id": "grid", "type": "utility"},
        {"id": "main", "type": "panel", "parent": "grid", "rating_kva": 10},
        _load("L1", "main", "lighting", -5, 100, 8, 6),
    ]
    with pytest.raises(ValueError):
        load_building(_write(tmp_path, nodes))
