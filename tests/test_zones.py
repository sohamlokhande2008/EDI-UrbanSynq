import pandas as pd
import pytest

from urbansynq.zones import (
    WEEKS_PER_MONTH,
    nominal_by_load_type,
    seasonal_factor,
    zone_monthly_by_month,
    zone_monthly_kwh,
)


def _inv():
    return pd.DataFrame(
        {
            "block": ["A", "A", "B"],
            "load_type": ["lighting", "ac", "lighting"],
            "count": [120, 10, 50],
            "rating_w": [36, 1500, 36],
            "hours_per_day": [8, 6, 8],
            "days_per_week": [6, 6, 6],
        }
    )


def test_hand_calculation_lighting_block_a():
    # 120 x 36 W x 8 h x 6 d = 207.36 kWh/week x 52/12 weeks = 898.56 kWh/month
    z = zone_monthly_kwh(_inv())
    row = z[(z.block == "A") & (z.load_type == "lighting")].iloc[0]
    assert row.kwh_month == pytest.approx(207.36 * WEEKS_PER_MONTH)
    assert row.kwh_month == pytest.approx(898.56, abs=1e-6)


def test_same_zone_rows_are_summed():
    df = pd.concat([_inv(), _inv().iloc[[0]]], ignore_index=True)
    z = zone_monthly_kwh(df)
    row = z[(z.block == "A") & (z.load_type == "lighting")].iloc[0]
    assert row.kwh_month == pytest.approx(2 * 898.56, abs=1e-6)


def test_nominal_by_load_type_sums_blocks():
    n = nominal_by_load_type(_inv())
    assert n["lighting"] == pytest.approx(898.56 + 50 * 36 * 48 * WEEKS_PER_MONTH / 1000)


def test_missing_column_raises():
    with pytest.raises(ValueError):
        zone_monthly_kwh(_inv().drop(columns=["rating_w"]))


def test_seasonal_factor_and_shape():
    assert seasonal_factor("lighting", 5) == 1.0
    assert seasonal_factor("ac", 5) > seasonal_factor("ac", 1)
    with pytest.raises(ValueError):
        seasonal_factor("ac", 13)


def test_monthly_by_month_columns_and_values():
    months = ["2025-01", "2025-05"]
    t = zone_monthly_by_month(_inv(), months)
    assert list(t.index) == months
    assert t.loc["2025-05", "ac"] > t.loc["2025-01", "ac"]
    assert t.loc["2025-01", "lighting"] == t.loc["2025-05", "lighting"]
