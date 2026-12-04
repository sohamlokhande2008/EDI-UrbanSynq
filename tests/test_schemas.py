import pandas as pd
import pandera
import pytest

from urbansynq.schemas import validate_bills, validate_inventory


def _bills():
    return pd.DataFrame(
        {
            "month": ["2025-01", "2025-02"],
            "kwh_import": [9000, 8500],
            "max_demand_kva": [120, 118],
            "power_factor": [0.95, 0.96],
            "energy_charge": [70000, 66000],
            "demand_charge": [30000, 29500],
            "fixed_charge": [5000, 5000],
            "other_charges": [None, None],
            "total_bill": [105000, 100500],
            "source": ["assumed", "assumed"],
        }
    )


def test_valid_bills_pass():
    assert len(validate_bills(_bills())) == 2


def test_bad_month_and_pf_fail():
    df = _bills()
    df.loc[0, "month"] = "Jan-2025"
    df.loc[1, "power_factor"] = 1.4
    with pytest.raises(pandera.errors.SchemaErrors):
        validate_bills(df)


def test_template_inventory_passes():
    df = pd.read_csv("data/templates/inventory_template.csv")
    assert len(validate_inventory(df)) == 6


def test_bad_load_type_fails():
    df = pd.read_csv("data/templates/inventory_template.csv")
    df.loc[0, "load_type"] = "heater"
    with pytest.raises(pandera.errors.SchemaErrors):
        validate_inventory(df)
