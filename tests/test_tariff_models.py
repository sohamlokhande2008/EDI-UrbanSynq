"""Tests for urbansynq/tariff_models.py against the contract (section 3.2)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from urbansynq.tariff_models import Tariff, load_tariff

DATA = Path(__file__).resolve().parents[1] / "data"

BASE = {
    "category": "TEST",
    "energy_charge_per_kwh": 8.0,
    "demand_charge_per_kva_month": 400.0,
    "fixed_charge_per_month": 5000.0,
    "pf_threshold": 0.9,
    "pf_penalty_rate": 0.01,
    "pf_incentive_rate": 0.005,
}


def test_example_tariff_loads():
    t = load_tariff(DATA / "tariff.example.yaml")
    assert t.assumed is True
    assert t.source_url is None
    assert t.energy_charge_per_kwh == 8.0


def test_time_of_day_slabs_are_accepted():
    slabs = [
        {"start_hour": 0, "end_hour": 6, "rate": 6.0},
        {"start_hour": 6, "end_hour": 24, "rate": 8.0},
    ]
    tariff = Tariff(**BASE | {"energy_charge_per_kwh": slabs})
    assert tariff.energy_charge_per_kwh[1].rate == 8.0


def test_misspelt_field_is_rejected():
    with pytest.raises(ValidationError):
        Tariff(**BASE | {"fixd_charge_per_month": 1.0})


@pytest.mark.parametrize(
    "bad",
    [
        {"metering": "maybe"},
        {"pf_threshold": 1.5},
        {"energy_charge_per_kwh": -1.0},
        {"demand_charge_per_kva_month": -5.0},
    ],
)
def test_out_of_range_values_are_rejected(bad):
    with pytest.raises(ValidationError):
        Tariff(**BASE | bad)


def test_real_tariff_needs_a_source_url():
    with pytest.raises(ValidationError):
        Tariff(**BASE | {"assumed": False})
    ok = Tariff(**BASE | {"assumed": False, "source_url": "https://example.org/order.pdf"})
    assert ok.assumed is False


def test_bad_slab_is_rejected():
    with pytest.raises(ValidationError):
        bad_slab = [{"start_hour": 6, "end_hour": 6, "rate": 1.0}]
        Tariff(**BASE | {"energy_charge_per_kwh": bad_slab})
