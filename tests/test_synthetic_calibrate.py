import warnings

import pandas as pd
import pytest

from urbansynq.calibrate import calibrate, measured_consumption, residual_pattern
from urbansynq.data_sources.synthetic import SyntheticSource, generate

warnings.filterwarnings("ignore", message="pandera is not installed")

ALL_SAME = {k: 1.2 for k in ["lighting", "fans", "ac", "computers", "lab", "other"]}


# ---------- synthetic generator ----------
def test_generate_is_reproducible_and_labelled_assumed():
    a, b = generate(seed=1, noise_pct=2), generate(seed=1, noise_pct=2)
    pd.testing.assert_frame_equal(a.bills, b.bills)
    assert (a.bills["source"] == "assumed").all()
    assert SyntheticSource.is_real is False


def test_consumption_balance_in_bills():
    d = generate()
    b = d.bills
    consumption = b.kwh_import + b.solar_generation_kwh - b.kwh_export
    assert consumption.to_numpy() == pytest.approx(d.true_consumption.to_numpy())


def test_hourly_sums_to_monthly():
    d = generate(noise_pct=3)
    h = d.hourly.copy()
    h["month"] = h.timestamp.dt.strftime("%Y-%m")
    monthly = h.groupby("month")["kwh"].sum()
    assert monthly.to_numpy() == pytest.approx(d.true_consumption.to_numpy())
    assert len(h) == 365 * 24


# ---------- calibration recovers the known truth ----------
def test_global_recovers_single_factor_exactly():
    d = generate(true_scales=ALL_SAME)
    r = calibrate(d.inventory, d.bills, mode="global")
    assert r.scale_factors["all"] == pytest.approx(1.2, abs=1e-6)
    assert abs(r.nmbe) < 1e-6 and r.cv_rmse < 1e-6


def test_ac_vs_rest_recovers_default_truth_exactly():
    d = generate()  # ac 1.30, everything else 0.90
    r = calibrate(d.inventory, d.bills, mode="ac_vs_rest")
    assert r.scale_factors["ac"] == pytest.approx(1.30, abs=1e-5)
    assert r.scale_factors["rest"] == pytest.approx(0.90, abs=1e-5)


def test_recovery_with_noise_within_tolerance():
    d = generate(noise_pct=2.0, seed=7)
    r = calibrate(d.inventory, d.bills, mode="ac_vs_rest")
    assert r.scale_factors["ac"] == pytest.approx(1.30, rel=0.10)
    assert r.scale_factors["rest"] == pytest.approx(0.90, rel=0.05)
    assert r.passes_ashrae_monthly


def test_global_on_mixed_truth_leaves_seasonal_error():
    """One global factor cannot fit a building whose AC is mis-estimated."""
    d = generate()
    r = calibrate(d.inventory, d.bills, mode="global")
    assert r.cv_rmse > 1.0  # visible misfit
    pat = residual_pattern(r)
    assert abs(pat["seasonal_corr"]) > 0.3  # the leftover is seasonal, not a constant bias


def test_load_type_mode_runs_and_warns():
    d = generate()
    r = calibrate(d.inventory, d.bills, mode="load_type")
    assert r.scale_factors["ac"] > r.scale_factors["lighting"]
    assert any("indicative" in n for n in r.notes)


def test_short_history_is_flagged():
    d = generate(n_months=6)
    r = calibrate(d.inventory, d.bills)
    assert any("12" in n for n in r.notes)


# ---------- honesty rules ----------
def test_missing_solar_columns_are_noted_not_filled():
    d = generate()
    bills = d.bills.drop(columns=["solar_generation_kwh", "kwh_export"])
    r = calibrate(d.inventory, bills)
    assert sum("not provided" in n for n in r.notes) == 2


def test_partly_missing_solar_raises():
    d = generate()
    bills = d.bills.copy()
    bills.loc[3, "solar_generation_kwh"] = float("nan")
    with pytest.raises(ValueError):
        measured_consumption(bills)


def test_bad_mode_raises():
    d = generate()
    with pytest.raises(ValueError):
        calibrate(d.inventory, d.bills, mode="nonsense")
