"""Tests for urbansynq.layout.rollup_loads (hand-checked numbers)."""

import json
from pathlib import Path

import pytest

from urbansynq.layout import load_building, rollup_loads

EXAMPLE = Path(__file__).resolve().parent.parent / "data" / "building.example.json"


def tiny_building(tmp_path, panel_kva):
    """grid -> main panel -> one load of 10 x 1000 W, 2 h/day, 5 days/week."""
    cfg = {
        "building": {"name": "t", "location": {"lat": 18.5, "lon": 73.8}},
        "tariff_file": "t.yaml",
        "emissions_factor_kg_per_kwh": 0.82,
        "nodes": [
            {"id": "grid", "type": "utility"},
            {"id": "main", "type": "panel", "parent": "grid", "rating_kva": panel_kva},
            {"id": "l", "type": "load", "parent": "main", "load_type": "other",
             "count": 10, "rating_w": 1000, "hours_per_day": 2, "days_per_week": 5},
        ],
    }
    path = tmp_path / "t.json"
    path.write_text(json.dumps(cfg))
    return load_building(path)


def test_leaf_numbers(tmp_path):
    r = rollup_loads(tiny_building(tmp_path, 20))
    assert r["l"]["kw"] == pytest.approx(10.0)
    # 10 kW x 2 h x 5 d = 100 kWh/week; x 52/12 weeks per month
    assert r["l"]["kwh_month"] == pytest.approx(100 * 52 / 12)


def test_panel_sums_children(tmp_path):
    r = rollup_loads(tiny_building(tmp_path, 20))
    assert r["main"]["kw"] == pytest.approx(10.0)
    assert r["grid"]["kw"] == pytest.approx(10.0)


def test_loading_pct_no_diversity(tmp_path):
    r = rollup_loads(tiny_building(tmp_path, 20), diversity_factor=1, power_factor=1)
    assert r["main"]["loading_pct"] == pytest.approx(50.0)
    assert r["main"]["overloaded"] is False


def test_overloaded_panel_flagged(tmp_path):
    r = rollup_loads(tiny_building(tmp_path, 5), diversity_factor=1, power_factor=1)
    assert r["main"]["loading_pct"] == pytest.approx(200.0)
    assert r["main"]["overloaded"] is True


def test_default_factors(tmp_path):
    # 10 kW x 0.7 / 0.9 = 7.777 kVA on a 20 kVA panel
    r = rollup_loads(tiny_building(tmp_path, 20))
    assert r["main"]["loading_pct"] == pytest.approx(10 * 0.7 / 0.9 / 20 * 100)


def test_example_building_block_a():
    r = rollup_loads(load_building(EXAMPLE))
    # lights 120 x 36 W = 4.32 kW, fans 80 x 75 W = 6 kW
    assert r["blockA"]["kw"] == pytest.approx(10.32)
    assert r["solar1"]["kw"] == 0.0
    assert not any(v["overloaded"] for v in r.values())


def test_bad_factor_rejected(tmp_path):
    with pytest.raises(ValueError):
        rollup_loads(tiny_building(tmp_path, 20), diversity_factor=1.5)