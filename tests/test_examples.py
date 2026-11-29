"""Checks that the example files follow the contract (docs/contracts_v1.md, sections 2, 3 and 7)."""
import csv
import json
from pathlib import Path

import yaml

from urbansynq.config_models import load_config
from urbansynq.layout import load_building

DATA = Path(__file__).resolve().parents[1] / "data"
BUILDING = DATA / "building.example.json"


def _rows(name):
    with (DATA / name).open(newline="") as f:
        return list(csv.DictReader(f))


def test_building_example_loads():
    load_config(BUILDING)
    load_building(BUILDING)


def test_tariff_file_referenced_by_building_exists():
    cfg = json.loads(BUILDING.read_text())
    assert (DATA.parent / cfg["tariff_file"]).is_file()


def test_bills_totals_add_up():
    rows = _rows("bills.example.csv")
    assert len(rows) == 12
    assert len({r["month"] for r in rows}) == 12
    for r in rows:
        parts = ("energy_charge", "demand_charge", "fixed_charge", "other_charges")
        total = sum(float(r[k]) for k in parts)
        assert abs(total - float(r["total_bill"])) < 0.01
        assert r["source"] == "assumed"


def test_inventory_matches_example_building():
    cfg = load_config(BUILDING)
    loads = {
        (n.parent, n.load_type, n.count, n.rating_w, n.hours_per_day, n.days_per_week)
        for n in cfg.nodes
        if n.type == "load"
    }
    inventory = {
        (
            r["block"],
            r["load_type"],
            int(r["count"]),
            float(r["rating_w"]),
            float(r["hours_per_day"]),
            float(r["days_per_week"]),
        )
        for r in _rows("inventory.example.csv")
    }
    assert inventory == loads


def test_golden_bill():
    """10,000 kWh, 120 kVA, pf 0.92 on the example tariff gives 132,200 (contract section 7)."""
    t = yaml.safe_load((DATA / "tariff.example.yaml").read_text())
    assert t["assumed"] is True
    energy = 10000 * t["energy_charge_per_kwh"]
    demand = 120 * t["demand_charge_per_kva_month"]
    step = (0.92 - t["pf_threshold"]) / 0.01
    adjustment = -t["pf_incentive_rate"] * energy * step
    total = energy + demand + t["fixed_charge_per_month"] + adjustment
    assert round(total, 2) == 132200.0
