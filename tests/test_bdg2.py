"""Tests for BDG2 data-source adapter, calibration model, and College adapter."""

import pytest

from urbansynq.data_sources.college import CollegeDataMissing, CollegeSource

from urbansynq.data_sources.bdg2 import BDG2Source, get_source, list_buildings


def test_bdg2_lists_processed_buildings():
    buildings = list_buildings()
    assert len(buildings) >= 4


def test_bdg2_source_returns_valid_tables_and_hourly():
    src = get_source()
    assert src.is_real is True

    bills = src.get_bills()
    assert len(bills) == 12
    assert (bills["source"] == "real").all()

    inv = src.get_inventory()
    assert len(inv) > 0

    hourly = src.get_hourly_load()
    assert len(hourly) == 365 * 24
    assert {"timestamp", "kwh"} <= set(hourly.columns)

    cfg = src.get_building()
    assert cfg.building.name.startswith("BDG2:")

    tariff = src.get_tariff()
    assert tariff.category


def test_bdg2_calibration_model_passes_ashrae_monthly():
    for bid in list_buildings():
        src = BDG2Source(building_id=bid)
        cal = src.calibrate_model(mode="ac_vs_rest")
        assert cal.n_months == 12
        assert abs(cal.nmbe) <= 5.0
        assert cal.cv_rmse <= 15.0
        assert cal.passes_ashrae_monthly


def test_college_source_raises_when_private_data_missing(tmp_path):
    src = CollegeSource(data_dir=tmp_path)
    with pytest.raises(CollegeDataMissing):
        src.get_bills()
