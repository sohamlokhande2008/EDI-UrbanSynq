"""Pandera schemas for UrbanSynq input tables (bills and load inventory).

Bad data fails with a clear, row-level message. Validation is lazy, so all
problems are reported together instead of one at a time.
"""
from __future__ import annotations

import pandas as pd

try:  # newer pandera versions
    import pandera.pandas as pa
except ImportError:  # older versions
    import pandera as pa

MONTH_REGEX = r"^\d{4}-(0[1-9]|1[0-2])$"  # YYYY-MM
LOAD_TYPES = ["lighting", "fans", "ac", "computers", "lab", "other"]

_nonneg = pa.Check.ge(0)

BillsSchema = pa.DataFrameSchema(
    {
        "month": pa.Column(str, pa.Check.str_matches(MONTH_REGEX), unique=True),
        "kwh_import": pa.Column(float, _nonneg, coerce=True),
        "kwh_export": pa.Column(float, _nonneg, coerce=True, nullable=True, required=False),
        "solar_generation_kwh": pa.Column(
            float, _nonneg, coerce=True, nullable=True, required=False
        ),
        "max_demand_kva": pa.Column(float, _nonneg, coerce=True),
        "power_factor": pa.Column(float, pa.Check.in_range(0.0, 1.0), coerce=True),
        "energy_charge": pa.Column(float, _nonneg, coerce=True),
        "demand_charge": pa.Column(float, _nonneg, coerce=True),
        "fixed_charge": pa.Column(float, _nonneg, coerce=True),
        "other_charges": pa.Column(float, coerce=True, nullable=True),
        "total_bill": pa.Column(float, _nonneg, coerce=True),
        "source": pa.Column(str, pa.Check.isin(["real", "assumed"])),
    },
    strict=False,
    name="BillsSchema",
)

InventorySchema = pa.DataFrameSchema(
    {
        "block": pa.Column(str, pa.Check.str_length(min_value=1)),
        "load_type": pa.Column(str, pa.Check.isin(LOAD_TYPES)),
        "count": pa.Column(int, pa.Check.ge(0), coerce=True),
        "rating_w": pa.Column(float, pa.Check.gt(0), coerce=True),
        "hours_per_day": pa.Column(float, pa.Check.in_range(0, 24), coerce=True),
        "days_per_week": pa.Column(float, pa.Check.in_range(0, 7), coerce=True),
        "notes": pa.Column(str, nullable=True, required=False),
    },
    strict=False,
    name="InventorySchema",
)


def validate_bills(df: pd.DataFrame) -> pd.DataFrame:
    """Return the validated bills table or raise a SchemaErrors listing every problem."""
    return BillsSchema.validate(df, lazy=True)


def validate_inventory(df: pd.DataFrame) -> pd.DataFrame:
    """Return the validated inventory table or raise a SchemaErrors listing every problem."""
    return InventorySchema.validate(df, lazy=True)
