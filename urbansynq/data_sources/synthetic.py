"""Synthetic data-source adapter with known ground-truth scale factors."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from urbansynq.contracts import LOAD_TYPES
from urbansynq.zones import zone_monthly_by_month

if TYPE_CHECKING:
    from urbansynq.config_models import BuildingConfig
    from urbansynq.tariff_models import Tariff

DEFAULT_TRUE_SCALES: dict[str, float] = {
    "ac": 1.30,
    "lighting": 0.90,
    "fans": 0.90,
    "computers": 0.90,
    "lab": 0.90,
    "other": 0.90,
}

_ROOT = Path(__file__).resolve().parents[2]
_DATA_DIR = _ROOT / "data"


@dataclass(frozen=True)
class SyntheticDataset:
    """Bundle of synthetic bills, inventory, hourly load, and ground truth."""

    bills: pd.DataFrame
    inventory: pd.DataFrame
    hourly: pd.DataFrame
    true_consumption: pd.Series
    true_scales: dict[str, float]


def _default_inventory() -> pd.DataFrame:
    """Return a representative campus inventory covering all standard load types."""
    rows = [
        ("blockA", "lighting", 120, 36.0, 8.0, 6.0, "synthetic assumed"),
        ("blockA", "fans", 80, 75.0, 8.0, 6.0, "synthetic assumed"),
        ("blockB", "ac", 14, 1800.0, 6.0, 6.0, "synthetic assumed"),
        ("blockB", "lighting", 90, 36.0, 8.0, 6.0, "synthetic assumed"),
        ("lab", "computers", 60, 150.0, 7.0, 6.0, "synthetic assumed"),
        ("lab", "lab", 15, 500.0, 4.0, 5.0, "synthetic assumed"),
        ("admin", "other", 20, 100.0, 8.0, 6.0, "synthetic assumed"),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "block",
            "load_type",
            "count",
            "rating_w",
            "hours_per_day",
            "days_per_week",
            "notes",
        ],
    )


def _hourly_from_monthly(true_consumption: pd.Series, months: list[str]) -> pd.DataFrame:
    """Disaggregate monthly consumption into hourly kWh that sums back exactly."""
    start = pd.Timestamp(f"{months[0]}-01")
    end = start + pd.DateOffset(months=len(months))
    timestamps = pd.date_range(start, end, freq="h", inclusive="left")

    hour = timestamps.hour.to_numpy()
    # Simple daytime campus profile: higher load during 08:00-18:00.
    weights = np.where((hour >= 8) & (hour < 18), 2.2, 0.6)
    month_labels = timestamps.strftime("%Y-%m")

    df = pd.DataFrame({"timestamp": timestamps, "month": month_labels, "weight": weights})
    month_weight_sum = df.groupby("month")["weight"].transform("sum")
    monthly_target = df["month"].map(true_consumption)
    df["kwh"] = monthly_target * df["weight"] / month_weight_sum
    return df[["timestamp", "kwh"]]


def generate(
    seed: int = 0,
    noise_pct: float = 0.0,
    true_scales: dict[str, float] | None = None,
    n_months: int = 12,
) -> SyntheticDataset:
    """Generate synthetic monthly bills, inventory, and hourly loads with known truth."""
    if n_months < 1:
        raise ValueError("n_months must be at least 1")
    if noise_pct < 0:
        raise ValueError("noise_pct must be non-negative")

    scales = dict(DEFAULT_TRUE_SCALES if true_scales is None else true_scales)
    for lt in LOAD_TYPES:
        scales.setdefault(lt, 1.0)

    rng = np.random.default_rng(seed)
    inventory = _default_inventory()

    months = pd.date_range("2025-01-01", periods=n_months, freq="MS").strftime("%Y-%m").tolist()
    shaped = zone_monthly_by_month(inventory, months)
    clean_consumption = sum(shaped[col] * scales[col] for col in shaped.columns)

    if noise_pct > 0:
        noise = rng.normal(loc=1.0, scale=noise_pct / 100.0, size=n_months)
        noise = np.clip(noise, 0.2, None)
        true_consumption = pd.Series(
            clean_consumption.to_numpy() * noise,
            index=clean_consumption.index,
            name="true_consumption",
        )
    else:
        true_consumption = clean_consumption.rename("true_consumption")

    month_nums = np.array([int(m[5:7]) for m in months])
    solar_gen = np.round(4500.0 + 1500.0 * np.sin((month_nums - 1) * np.pi / 6.0), 2)
    net_grid = true_consumption.to_numpy() - solar_gen
    kwh_import = np.maximum(net_grid, 0.0)
    kwh_export = np.maximum(-net_grid, 0.0)

    max_demand_kva = np.round(true_consumption.to_numpy() / 220.0, 2)
    power_factor = np.full(n_months, 0.92)
    energy_charge = np.round(kwh_import * 8.0, 2)
    demand_charge = np.round(max_demand_kva * 400.0, 2)
    fixed_charge = np.full(n_months, 5000.0)
    other_charges = np.zeros(n_months)
    total_bill = np.round(energy_charge + demand_charge + fixed_charge + other_charges, 2)

    bills = pd.DataFrame(
        {
            "month": months,
            "kwh_import": kwh_import,
            "kwh_export": kwh_export,
            "solar_generation_kwh": solar_gen,
            "max_demand_kva": max_demand_kva,
            "power_factor": power_factor,
            "energy_charge": energy_charge,
            "demand_charge": demand_charge,
            "fixed_charge": fixed_charge,
            "other_charges": other_charges,
            "total_bill": total_bill,
            "source": "assumed",
        }
    )

    hourly = _hourly_from_monthly(true_consumption, months)
    return SyntheticDataset(
        bills=bills,
        inventory=inventory,
        hourly=hourly,
        true_consumption=true_consumption,
        true_scales=scales,
    )


class SyntheticSource:
    """DataSource adapter backed by the synthetic generator."""

    name: str = "synthetic"
    is_real: bool = False

    def __init__(
        self,
        seed: int = 0,
        noise_pct: float = 0.0,
        true_scales: dict[str, float] | None = None,
        n_months: int = 12,
    ) -> None:
        self._dataset = generate(
            seed=seed,
            noise_pct=noise_pct,
            true_scales=true_scales,
            n_months=n_months,
        )

    def get_bills(self) -> pd.DataFrame:
        return self._dataset.bills.copy()

    def get_inventory(self) -> pd.DataFrame:
        return self._dataset.inventory.copy()

    def get_hourly_load(self) -> pd.DataFrame:
        return self._dataset.hourly.copy()

    def get_building(self) -> "BuildingConfig":
        from urbansynq.config_models import load_config

        return load_config(_DATA_DIR / "building.example.json")

    def get_tariff(self) -> "Tariff":
        from urbansynq.tariff_models import load_tariff

        return load_tariff(_DATA_DIR / "tariff.example.yaml")
