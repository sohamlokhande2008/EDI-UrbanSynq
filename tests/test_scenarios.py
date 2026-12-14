"""Tests for solar, scenarios, payback and sensitivity. No internet needed."""

from pathlib import Path

import pandas as pd
import pytest

from urbansynq import scenarios
from urbansynq.config_models import load_config
from urbansynq.payback import payback_years, rank_scenarios
from urbansynq.sensitivity import sensitivity_table
from urbansynq.solar import solar_hourly
from urbansynq.tariff_models import load_tariff

DATA = Path(__file__).resolve().parents[1] / "data"
BILLS = pd.read_csv(DATA / "bills.example.csv")
BUILDING = load_config(DATA / "building.example.json")
TARIFF = load_tariff(DATA / "tariff.example.yaml")
HOURS = pd.date_range("2025-01-01", periods=8760, freq="h")
ONE_KWP = pd.Series([0.3 if 8 <= t.hour < 16 else 0.0 for t in HOURS], index=HOURS)


def test_solar_hourly_with_made_up_weather():
    sun = [800.0 if 3 <= t.hour < 10 else 0.0 for t in HOURS]
    weather = pd.DataFrame(
        {"ghi": sun, "dni": sun, "dhi": [s / 8 for s in sun], "temp_air": 25.0,
         "wind_speed": 1.0},
        index=HOURS.tz_localize("UTC"),
    )
    out = solar_hourly(10, 18.52, 73.86, 18, 180, weather=weather)
    assert len(out) == 8760
    assert out.min() >= 0
    assert 0 < out.max() <= 10


def test_payback():
    assert payback_years(400_000, 80_000) == 5.0
    assert payback_years(1, 0) == float("inf")


def test_all_scenarios_run_and_rank():
    args = (BILLS, BUILDING, TARIFF)
    results = [
        scenarios.apply_existing_solar(*args, hourly=ONE_KWP * 50),
        scenarios.apply_self_consumption(*args),
        scenarios.apply_load_shift(*args, shift_kwh_per_month=500),
        scenarios.apply_solar_expansion(
            *args, extra_kwp=10, cost_per_kwp=50_000, hourly=ONE_KWP * 10
        ),
        scenarios.apply_pf_correction(*args, cost_per_kvar=1000),
        scenarios.apply_demand_reduction(*args, percent=10),
    ]
    assert all(r.label == "modelled" and r.annual_saving >= 0 for r in results)
    assert results[1].annual_saving == 0
    expected = BILLS.max_demand_kva.mean() * 0.1 * 400 * 12
    assert results[5].annual_saving == pytest.approx(expected)
    assert len(rank_scenarios(results)) == 6


def test_sensitivity_table():
    table = sensitivity_table(
        BILLS, BUILDING, TARIFF, sizes_kwp=[10, 20], cost_per_kwp=50_000,
        hourly_per_kwp=ONE_KWP,
    )
    assert len(table) == 6
    same_size = table[table.extra_kwp == 10].annual_saving.tolist()
    assert same_size == sorted(same_size)
