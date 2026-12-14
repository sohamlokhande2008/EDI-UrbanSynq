"""The circuit view shows the real bill from compute_bill (bill.py by Mahajan)."""

import json
import re
from pathlib import Path

import pytest

from app.components import circuit_view
from urbansynq.layout import DEFAULT_DIVERSITY, DEFAULT_POWER_FACTOR, load_building, rollup_loads

EXAMPLE = Path(__file__).resolve().parent.parent / "data" / "building.example.json"

compute_bill = circuit_view.find_compute_bill()
pytestmark = pytest.mark.skipif(compute_bill is None, reason="bill.py cannot be imported yet")


def page_data(html):
    match = re.search(r"const DATA = (.*);\n", html)
    assert match is not None
    return json.loads(match.group(1))


def test_tariff_loads_from_the_building_config():
    tariff, error = circuit_view._read_tariff(EXAMPLE)
    assert error is None
    assert tariff is not None


def test_python_total_matches_compute_bill():
    tariff, _ = circuit_view._read_tariff(EXAMPLE)
    G = load_building(EXAMPLE)
    rollup = rollup_loads(G)
    data = page_data(circuit_view.render_html(G, tariff=tariff))
    root = rollup["grid"]
    demand = root["kw"] * DEFAULT_DIVERSITY / DEFAULT_POWER_FACTOR
    expected = compute_bill(root["kwh_month"], demand, DEFAULT_POWER_FACTOR, tariff).total
    assert data["bill"]["py_total"] == pytest.approx(expected)
    assert data["bill_error"] is None


def test_unit_rate_is_the_cost_of_one_kwh():
    tariff, _ = circuit_view._read_tariff(EXAMPLE)
    data = page_data(circuit_view.render_html(load_building(EXAMPLE), tariff=tariff))
    assert data["bill"]["unit_rate"] == pytest.approx(compute_bill(1, 0, 1, tariff).energy_charge)


def test_without_a_tariff_the_flat_rate_is_used():
    data = page_data(circuit_view.render_html(load_building(EXAMPLE)))
    assert data["bill"] is None


def test_missing_tariff_file_gives_a_readable_error():
    tariff, error = circuit_view._read_tariff(EXAMPLE, Path("does_not_exist.yaml"))
    assert tariff is None
    assert "tariff not loaded" in error
