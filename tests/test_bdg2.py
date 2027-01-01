"""Tests for BDG2 data-source adapter, train/test benchmark, and College adapter."""

import pandas as pd
import pytest

from urbansynq.benchmark import run_bdg2_benchmark
from urbansynq.data_sources.bdg2 import BDG2Source, get_source, list_buildings
from urbansynq.data_sources.college import CollegeDataMissing, CollegeSource


def test_bdg2_lists_processed_buildings_and_splits():
    all_ids = list_buildings()
    train_ids = list_buildings(split="train")
    test_ids = list_buildings(split="test")
    assert len(all_ids) >= 8
    assert len(train_ids) == 5
    assert len(test_ids) == 3
    assert set(train_ids).isdisjoint(set(test_ids))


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


def test_bdg2_train_test_benchmark_passes_out_of_sample():
    bench = run_bdg2_benchmark(mode="ac_vs_rest")
    assert len(bench.train_results) == 5
    assert len(bench.test_results) == 3
    test_agg = bench.aggregate_metrics("test")
    assert test_agg["pass_rate"] == 100 * sum(r.passes_ashrae for r in bench.test_results) / 3
    assert test_agg["cv_rmse"] <= 15.0
    assert test_agg["r2"] >= 0.90
    summary = bench.summary_table()
    assert len(summary) == 8


def test_college_source_raises_when_private_data_missing(tmp_path):
    src = CollegeSource(data_dir=tmp_path)
    with pytest.raises(CollegeDataMissing):
        src.get_bills()


def test_benchmark_does_not_use_test_mean_load(monkeypatch):
    baseline = run_bdg2_benchmark()
    original_init = BDG2Source.__init__

    def change_test_mean(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        if kwargs.get("split") == "test":
            self._meta["mean_kwh"] *= 2

    monkeypatch.setattr(BDG2Source, "__init__", change_test_mean)
    changed = run_bdg2_benchmark()
    for before, after in zip(baseline.test_results, changed.test_results, strict=True):
        pd.testing.assert_series_equal(before.predicted, after.predicted)

