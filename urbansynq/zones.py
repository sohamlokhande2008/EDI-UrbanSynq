"""Zone (block x load type) energy estimates from the load inventory.

Nominal monthly kWh per row:

    count x rating_w x hours_per_day x days_per_week x WEEKS_PER_MONTH / 1000

Seasonal multipliers (below) shape the nominal figure across the year so that
calibration can tell AC apart from always-on loads. The multipliers are
ASSUMED typical values for a hot-climate campus; replace them with measured
shapes when real data is available.
"""
from __future__ import annotations

import pandas as pd

WEEKS_PER_MONTH = 52 / 12  # about 4.333

LOAD_TYPES = ["lighting", "fans", "ac", "computers", "lab", "other"]

# ASSUMED seasonal multipliers by calendar month (index 0 = January).
SEASONAL_FACTORS: dict[str, list[float]] = {
    "ac": [0.35, 0.50, 1.10, 1.50, 1.60, 1.20, 0.80, 0.80, 0.90, 0.90, 0.50, 0.30],
    "fans": [0.70, 0.80, 1.10, 1.30, 1.30, 1.10, 0.90, 0.90, 1.00, 1.00, 0.80, 0.70],
}
FLAT = [1.0] * 12

_REQUIRED = ["block", "load_type", "count", "rating_w", "hours_per_day", "days_per_week"]


def seasonal_factor(load_type: str, calendar_month: int) -> float:
    """Multiplier for a load type in a calendar month (1 to 12). Flat if not listed."""
    if not 1 <= calendar_month <= 12:
        raise ValueError("calendar_month must be 1..12")
    return SEASONAL_FACTORS.get(load_type, FLAT)[calendar_month - 1]


def _check_columns(inventory_df: pd.DataFrame) -> None:
    missing = [c for c in _REQUIRED if c not in inventory_df.columns]
    if missing:
        raise ValueError(f"inventory is missing columns: {missing}")


def zone_monthly_kwh(inventory_df: pd.DataFrame) -> pd.DataFrame:
    """Nominal monthly kWh per (block, load_type), before seasonal shaping.

    Returns a DataFrame with columns: block, load_type, kwh_month. Rows with the
    same block and load type are summed.
    """
    _check_columns(inventory_df)
    df = inventory_df.copy()
    df["kwh_month"] = (
        df["count"]
        * df["rating_w"]
        * df["hours_per_day"]
        * df["days_per_week"]
        * WEEKS_PER_MONTH
        / 1000.0
    )
    return (
        df.groupby(["block", "load_type"], as_index=False, sort=True)["kwh_month"].sum()
    )


def nominal_by_load_type(inventory_df: pd.DataFrame) -> pd.Series:
    """Nominal monthly kWh per load type (all blocks summed)."""
    z = zone_monthly_kwh(inventory_df)
    return z.groupby("load_type")["kwh_month"].sum()


def zone_monthly_by_month(inventory_df: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    """Seasonally shaped kWh per load type for each month label (YYYY-MM).

    Returns a DataFrame indexed by month with one column per load type.
    """
    nominal = nominal_by_load_type(inventory_df)
    out = {}
    for lt, kwh in nominal.items():
        out[lt] = [kwh * seasonal_factor(lt, int(m[5:7])) for m in months]
    return pd.DataFrame(out, index=pd.Index(months, name="month"))
