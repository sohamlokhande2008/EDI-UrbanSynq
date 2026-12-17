"""layout.scale_load: scale selected loads in a copy of the building graph."""

import math
from pathlib import Path

import pytest

from urbansynq.layout import load_building, rollup_loads, scale_load

DATA = Path(__file__).resolve().parent.parent / "data"
COLLEGE = DATA / "building.example.json"
OFFICE = DATA / "building.office_example.json"


@pytest.fixture
def G():
    return load_building(COLLEGE)


def test_input_graph_is_not_changed(G):
    before = rollup_loads(G)["grid"]["kw"]
    scale_load(G, 0.5)
    assert rollup_loads(G)["grid"]["kw"] == pytest.approx(before)
    assert G.nodes["blockA_lights"]["rating_w"] == 36


def test_factor_one_changes_nothing(G):
    old, new = rollup_loads(G), rollup_loads(scale_load(G, 1.0))
    for n in old:
        assert new[n]["kw"] == pytest.approx(old[n]["kw"])
        assert new[n]["kwh_month"] == pytest.approx(old[n]["kwh_month"])


def test_scale_everything(G):
    r = rollup_loads(scale_load(G, 2.0))
    assert r["grid"]["kw"] == pytest.approx(2 * 51.86)


def test_scale_one_load_type(G):
    # lighting: 4.32 + 3.24 + 1.8 = 9.36 kW; halving removes 4.68 kW
    old, new = rollup_loads(G), rollup_loads(scale_load(G, 0.5, load_type="lighting"))
    assert new["grid"]["kw"] == pytest.approx(51.86 - 4.68)
    lighting = ["blockA_lights", "blockB_lights", "admin_lights"]
    removed = 0.5 * sum(old[i]["kwh_month"] for i in lighting)
    assert new["grid"]["kwh_month"] == pytest.approx(old["grid"]["kwh_month"] - removed)
    assert new["blockA_fans"]["kw"] == pytest.approx(old["blockA_fans"]["kw"])


def test_scale_everything_below_a_panel(G):
    # blockB: ac 18.0 kW + lights 3.24 kW = 21.24 kW; doubling adds 21.24 kW
    r = rollup_loads(scale_load(G, 2.0, node="blockB"))
    assert r["blockB"]["kw"] == pytest.approx(42.48)
    assert r["grid"]["kw"] == pytest.approx(51.86 + 21.24)
    assert r["blockA"]["kw"] == pytest.approx(10.32)  # other panels untouched


def test_scale_a_single_load_to_zero(G):
    r = rollup_loads(scale_load(G, 0.0, node="lab_equipment"))
    assert r["lab_equipment"]["kw"] == 0
    assert r["lab"]["kw"] == pytest.approx(9.0)  # computers only


def test_type_and_node_together(G):
    r = rollup_loads(scale_load(G, 0.5, load_type="lighting", node="blockA"))
    assert r["blockA_lights"]["kw"] == pytest.approx(2.16)
    assert r["blockA_fans"]["kw"] == pytest.approx(6.0)
    assert r["blockB_lights"]["kw"] == pytest.approx(3.24)  # other panel untouched


def test_only_the_rating_changes(G):
    H = scale_load(G, 0.5, load_type="lighting")
    a, b = G.nodes["blockA_lights"], H.nodes["blockA_lights"]
    assert b["rating_w"] == pytest.approx(18)
    assert (b["count"], b["hours_per_day"], b["days_per_week"]) == (
        a["count"],
        a["hours_per_day"],
        a["days_per_week"],
    )


def test_works_on_a_second_building():
    G = load_building(OFFICE)
    r = rollup_loads(scale_load(G, 0.5, load_type="lighting"))
    assert r["floor1_lights"]["kw"] == pytest.approx(1.35)  # 150 x 18 W = 2.7 kW, halved


@pytest.mark.parametrize("bad", [-1, math.nan, math.inf])
def test_bad_factor_is_rejected(G, bad):
    with pytest.raises(ValueError, match="factor"):
        scale_load(G, bad)


def test_unknown_node_is_rejected(G):
    with pytest.raises(ValueError, match="Unknown node"):
        scale_load(G, 0.5, node="ghost")


def test_nothing_to_scale_is_rejected(G):
    with pytest.raises(ValueError, match="No loads"):
        scale_load(G, 0.5, node="solar1")
    office = load_building(OFFICE)
    with pytest.raises(ValueError, match="No loads"):
        scale_load(office, 0.5, load_type="fans")
