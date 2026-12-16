"""Representative college layout: loads, is a tree, and is clearly labelled assumed."""

from pathlib import Path

import networkx as nx
import pytest

from app.components.circuit_view import render_html
from urbansynq.config_models import load_config
from urbansynq.layout import load_building, rollup_loads

PATH = Path(__file__).resolve().parent.parent / "data" / "building.representative_layout.json"


def test_loads_and_is_a_tree():
    G = load_building(PATH)
    assert G.number_of_nodes() == 22
    assert nx.is_arborescence(G)


def test_is_labelled_representative_and_assumed():
    cfg = load_config(PATH)
    assert "representative" in cfg.building.name.lower()
    assert all(n.assumed for n in cfg.nodes)
    assert cfg.solar is not None and cfg.solar.assumed


def test_solar_node_matches_solar_block():
    cfg = load_config(PATH)
    node_kwp = sum(n.capacity_kwp for n in cfg.nodes if n.type == "solar")
    assert node_kwp == cfg.solar.capacity_kwp


def test_totals_match_hand_calculation():
    r = rollup_loads(load_building(PATH))
    assert r["block_a"]["kw"] == pytest.approx(15.48)  # 6.48 lights + 9 fans
    assert r["labs"]["kw"] == pytest.approx(37.5)  # 22.5 computers + 15 equipment
    assert r["grid"]["kw"] == pytest.approx(124.48)
    assert not any(v["overloaded"] for v in r.values())


def test_page_renders():
    assert "representative" in render_html(load_building(PATH)).lower()
