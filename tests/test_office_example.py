"""D7: a second building loads and draws with no code changes."""

from pathlib import Path

import networkx as nx
import pytest

from app.components.circuit_view import build_diagram_data, render_html
from urbansynq.layout import load_building, rollup_loads

DATA = Path(__file__).resolve().parent.parent / "data"
COLLEGE = DATA / "building.example.json"
OFFICE = DATA / "building.office_example.json"


@pytest.mark.parametrize("path", [COLLEGE, OFFICE], ids=["college", "office"])
def test_both_examples_are_valid_trees(path):
    G = load_building(path)
    assert nx.is_arborescence(G)
    assert G.number_of_edges() == G.number_of_nodes() - 1


def test_office_has_no_solar():
    G = load_building(OFFICE)
    assert G.graph["solar"] is None
    assert not any(a["type"] == "solar" for _, a in G.nodes(data=True))


def test_office_tree_is_deeper_than_college():
    office = nx.dag_longest_path_length(load_building(OFFICE))
    college = nx.dag_longest_path_length(load_building(COLLEGE))
    assert office == 5  # grid > tx1 > main > floor1 > floor1_ac_board > floor1_ac
    assert college == 4
    assert office > college


def test_office_totals_match_hand_calculation():
    r = rollup_loads(load_building(OFFICE))
    assert r["floor1"]["kw"] == pytest.approx(35.1)  # 2.7 + 14.4 + 18
    assert r["floor1_ac_board"]["kw"] == pytest.approx(18.0)  # sub-panel inside a panel
    assert r["server_room"]["kw"] == pytest.approx(34.0)  # 20 + 14
    assert r["canteen"]["kw"] == pytest.approx(20.54)  # 20 + 0.54
    assert r["grid"]["kw"] == pytest.approx(139.74)  # 2 x 35.1 + 34 + 20.54 + 15 (lifts)


def test_office_loading_levels():
    r = rollup_loads(load_building(OFFICE))
    assert r["server_room"]["loading_pct"] == pytest.approx(34 * 0.7 / 0.9 / 40 * 100)
    assert 50 <= r["server_room"]["loading_pct"] < 80  # amber
    assert not any(v["overloaded"] for v in r.values())


def test_office_diagram_data():
    G = load_building(OFFICE)
    data = build_diagram_data(G, rollup_loads(G))
    assert len(data["nodes"]) == 20
    assert len(data["edges"]) == 19
    assert len({(n["x"], n["y"]) for n in data["nodes"]}) == 20  # no overlapping boxes
    assert not any(n["type"] == "solar" for n in data["nodes"])


def test_office_html_renders_with_its_own_name():
    html = render_html(load_building(OFFICE))
    assert "Example office building (assumed)" in html
    assert "__DIAGRAM_DATA__" not in html