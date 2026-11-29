"""Tests for the circuit view (positions, data and HTML)."""

import json
import re
from pathlib import Path

import networkx as nx
import pytest

from app.components.circuit_view import (
    PLACEHOLDER,
    build_diagram_data,
    compute_positions,
    render_html,
)
from urbansynq.layout import (
    DEFAULT_DIVERSITY,
    DEFAULT_POWER_FACTOR,
    load_building,
    rollup_loads,
)

EXAMPLE = Path(__file__).resolve().parent.parent / "data" / "building.example.json"


def example_data():
    G = load_building(EXAMPLE)
    return build_diagram_data(G, rollup_loads(G))


def small_tree():
    G = nx.DiGraph()
    G.add_edges_from([("grid", "a"), ("grid", "b"), ("a", "c"), ("a", "d")])
    return G


def test_leaves_get_separate_rows():
    pos = compute_positions(small_tree())
    assert len({pos[n][1] for n in ("c", "d", "b")}) == 3


def test_parent_is_centred_over_children():
    pos = compute_positions(small_tree())
    assert pos["a"][1] == pytest.approx((pos["c"][1] + pos["d"][1]) / 2)
    assert pos["grid"][1] == pytest.approx((pos["a"][1] + pos["b"][1]) / 2)


def test_depth_increases_down_the_tree():
    pos = compute_positions(small_tree())
    assert pos["grid"][0] == 0
    assert pos["a"][0] == 1
    assert pos["c"][0] == 2


def test_example_data_matches_config():
    data = example_data()
    assert len(data["nodes"]) == 16
    assert len(data["edges"]) == 15
    ids = {n["id"] for n in data["nodes"]}
    assert all(p in ids and c in ids for p, c in data["edges"])
    assert len({(n["x"], n["y"]) for n in data["nodes"]}) == 16  # no overlapping boxes


def test_load_nodes_carry_editable_values():
    data = example_data()
    loads = [n for n in data["nodes"] if n["type"] == "load"]
    assert len(loads) == 8
    lights = next(n for n in loads if n["id"] == "blockA_lights")
    assert lights["load"]["count"] == 120
    assert lights["load"]["rating_w"] == 36
    assert all(n["load"] is None for n in data["nodes"] if n["type"] != "load")


def test_parent_field_matches_edges():
    data = example_data()
    for n in data["nodes"]:
        if n["parent"] is not None:
            assert [n["parent"], n["id"]] in data["edges"]
    root = next(n for n in data["nodes"] if n["id"] == data["root"])
    assert root["parent"] is None


def test_python_totals_are_included_for_the_browser_self_check():
    data = example_data()
    root = next(n for n in data["nodes"] if n["id"] == data["root"])
    assert root["py_kw"] == pytest.approx(51.86)


def test_settings_match_rollup_defaults():
    s = example_data()["settings"]
    assert s["diversity"] == DEFAULT_DIVERSITY
    assert s["power_factor"] == DEFAULT_POWER_FACTOR
    assert s["rate_assumed"] is True


def test_html_is_filled_and_data_is_valid_json():
    html = render_html(load_building(EXAMPLE))
    assert PLACEHOLDER not in html
    match = re.search(r"const DATA = (.*);\n", html)
    assert match is not None
    assert len(json.loads(match.group(1))["nodes"]) == 16


def test_script_end_tag_in_an_id_cannot_break_the_page():
    G = nx.DiGraph()
    G.add_node("</script>", type="utility")
    html = render_html(G)
    assert html.count("</script>") == 1  # only the template's own closing tag