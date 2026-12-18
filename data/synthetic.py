"""Synthetic data source: fake bills and hourly load from a KNOWN model.

The truth is a set of known scale factors applied to the inventory estimate
(see zones.py). Because the truth is known, calibrate.py can be tested on
whether it recovers those factors. Everything here is ASSUMED, never real:
bills carry source="assumed" and the source object has is_real = False.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from urbansynq.zones import zone_monthly_by_month

# ASSUMED example tariff constants used only to make plausible bill columns.
ENERGY_RATE = 8.0  # rupees per kWh of grid import
DEMAND_RATE = 300.0  # rupees per kVA per month
FIXED_CHARGE = 5000.0  # rupees per month

# Known truth: what a perfect calibration should recover.
DEFAULT_TRUE_SCALES = {
    "lighting": 0.90,
    "fans": 0.90,
    "ac": 1.30,
    "computers": 0.90,
    "lab": 0.90,
    "other": 0.90,
}

# ASSUMED hourly occupancy shape (weights for hours 0..23) on working days.
_HOUR_SHAPE = np.array(
    [0.2, 0.2, 0.2, 0.2, 0.2, 0.3, 0.5, 0.9, 1.3, 1.5, 1.6, 1.6,
     1.5, 1.5, 1.6, 1.6, 1.5, 1.2, 0.8, 0.5, 0.4, 0.3, 0.2, 0.2]
)

# ASSUMED kWh generated per kWp in each calendar month (hot climate, monsoon dip).
_SOLAR_KWH_PER_KWP = [135, 140, 160, 165, 160, 115, 95, 95, 120, 135, 130, 125]


def default_inventory() -> pd.DataFrame:
    """A small two-block example inventory (all values assumed)."""
    rows = []
    for block, mult in (("Block A", 1.0), ("Block B", 0.6)):
        rows += [
            (block, "lighting", int(120 * mult), 36, 8, 6),
            (block, "fans", int(80 * mult), 75, 8, 6),
            (block, "ac", int(10 * mult), 1500, 6, 6),
            (block, "computers", int(60 * mult), 150, 7, 6),
            (block, "lab", int(5 * mult), 500, 4, 5),
            (block, "other", int(4 * mult), 200, 8, 6),
        ]
    df = pd.DataFrame(
        rows,
        columns=["block", "load_type", "count", "rating_w", "hours_per_day", "days_per_week"],
    )
    df["notes"] = "SYNTHETIC - assumed"
    return df


@dataclass
class SyntheticData:
    bills: pd.DataFrame
    inventory: pd.DataFrame
    hourly: pd.DataFrame
    true_scales: dict
    true_consumption: pd.Series  # monthly kWh actually consumed (before noise)
    notes: list = field(default_factory=list)


def _validate_bills(df: pd.DataFrame) -> pd.DataFrame:
    try:
        from urbansynq.schemas import validate_bills
    except ImportError:
        warnings.warn(
            "pandera is not installed: synthetic bills were NOT schema-validated",
            stacklevel=2,
        )
        return df
    return validate_bills(df)


def generate(
    start: str = "2025-01",
    n_months: int = 12,
    true_scales: dict | None = None,
    noise_pct: float = 0.0,
    solar_kwp: float = 30.0,
    power_factor: float = 0.95,
    seed: int = 42,
    inventory: pd.DataFrame | None = None,
) -> SyntheticData:
    """Make synthetic bills and hourly load from known scale factors.

    noise_pct is the standard deviation of multiplicative noise applied to the
    monthly consumption seen in the bills (0 gives an exact, noise-free test).
    """
    rng = np.random.default_rng(seed)
    scales = dict(DEFAULT_TRUE_SCALES if true_scales is None else true_scales)
    inv = default_inventory() if inventory is None else inventory.copy()
    months = [str(p) for p in pd.period_range(start, periods=n_months, freq="M")]

    shaped = zone_monthly_by_month(inv, months)
    for lt in shaped.columns:
        shaped[lt] = shaped[lt] * scales.get(lt, 1.0)
    true_consumption = shaped.sum(axis=1)
    true_consumption.name = "consumption_kwh"

    noise = 1 + rng.normal(0.0, noise_pct / 100.0, n_months) if noise_pct else np.ones(n_months)
    consumption_seen = true_consumption.to_numpy() * noise

    solar = np.array([solar_kwp * _SOLAR_KWH_PER_KWP[int(m[5:7]) - 1] for m in months], float)
    solar_self = np.minimum(solar, consumption_seen)  # solar used on site
    kwh_import = consumption_seen - solar_self
    kwh_export = solar - solar_self

    avg_kw = consumption_seen / (30 * 24)
    max_kva = avg_kw * 2.2 / power_factor  # ASSUMED peak-to-average ratio of 2.2
    energy = kwh_import * ENERGY_RATE
    demand = max_kva * DEMAND_RATE
    fixed = np.full(n_months, FIXED_CHARGE)

    bills = pd.DataFrame(
        {
            "month": months,
            "kwh_import": kwh_import,
            "kwh_export": kwh_export,
            "solar_generation_kwh": solar,
            "max_demand_kva": max_kva,
            "power_factor": power_factor,
            "energy_charge": energy,
            "demand_charge": demand,
            "fixed_charge": fixed,
            "other_charges": 0.0,
            "total_bill": energy + demand + fixed,
            "source": "assumed",
        }
    )
    bills = _validate_bills(bills)

    hourly = _hourly_load(months, true_consumption.to_numpy(), rng, noise_pct)
    notes = ["All values synthetic and assumed. Not real data."]
    return SyntheticData(bills, inv, hourly, scales, true_consumption, notes)


def _hourly_load(months, monthly_kwh, rng, noise_pct) -> pd.DataFrame:
    """Spread each month's kWh over its hours using an assumed working-day shape."""
    frames = []
    for m, kwh in zip(months, monthly_kwh, strict=True):
        idx = pd.date_range(f"{m}-01", periods=pd.Period(m).days_in_month * 24, freq="h")
        weight = _HOUR_SHAPE[idx.hour] * np.where(idx.dayofweek < 6, 1.0, 0.5)
        if noise_pct:
            weight = weight * (1 + rng.normal(0.0, noise_pct / 100.0, len(idx)))
        weight = np.clip(weight, 0.01, None)
        frames.append(pd.DataFrame({"timestamp": idx, "kwh": kwh * weight / weight.sum()}))
    return pd.concat(frames, ignore_index=True)


class SyntheticSource:
    """DataSource-style wrapper (see the contract in the README, section 3)."""

    name = "synthetic"
    is_real = False

    def __init__(self, **kwargs):
        self._data = generate(**kwargs)

    def get_bills(self) -> pd.DataFrame:
        return self._data.bills

    def get_inventory(self) -> pd.DataFrame:
        return self._data.inventory

    def get_hourly_load(self) -> pd.DataFrame:
        return self._data.hourly

    def get_building(self):
        raise NotImplementedError("needs BuildingConfig from config_models.py (group leader)")

    def get_tariff(self):
        raise NotImplementedError("needs Tariff from tariff_models.py (group leader)")
