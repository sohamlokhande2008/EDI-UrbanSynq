"""Tests for urbansynq.metrics: NMBE and CV(RMSE), in percent.

Formulas (ASHRAE Guideline 14), M = measured, S = simulated:
    NMBE     = sum(M - S) / ((n - p) * mean(M)) * 100
    CV(RMSE) = sqrt(sum((M - S)^2) / (n - p)) / mean(M) * 100
"""

import math

import numpy as np
import pandas as pd
import pytest

metrics = pytest.importorskip("urbansynq.metrics")  # skipped until metrics.py is pushed
nmbe, cv_rmse = metrics.nmbe, metrics.cv_rmse


# ---------- Hand-computed example (the core P3 check) ----------

def test_nmbe_hand_example(hand_example):
    result = nmbe(hand_example["measured"], hand_example["simulated"], p=hand_example["p"])
    assert result == pytest.approx(hand_example["nmbe"])  # 14 / (4 * 100) * 100 = 3.5


def test_cv_rmse_hand_example(hand_example):
    result = cv_rmse(hand_example["measured"], hand_example["simulated"], p=hand_example["p"])
    assert result == pytest.approx(hand_example["cv_rmse"])  # sqrt(100 / 4) = 5 -> 5.0


def test_p_zero_changes_denominator(hand_example):
    # With p = 0, n - p = 5.
    # NMBE = 14 / (5 * 100) * 100 = 2.8 ; CV(RMSE) = sqrt(100 / 5) = sqrt(20) -> 4.4721...
    m, s = hand_example["measured"], hand_example["simulated"]
    assert nmbe(m, s, p=0) == pytest.approx(2.8)
    assert cv_rmse(m, s, p=0) == pytest.approx(math.sqrt(20))


# ---------- Simple sanity cases ----------

def test_perfect_match_gives_zero():
    m = [10, 20, 30, 40]
    assert nmbe(m, m) == pytest.approx(0.0)
    assert cv_rmse(m, m) == pytest.approx(0.0)


def test_nmbe_sign_over_prediction_is_negative():
    # Simulated above measured -> M - S is negative -> NMBE negative.
    assert nmbe([100, 100, 100], [110, 110, 110]) < 0


def test_nmbe_sign_under_prediction_is_positive():
    assert nmbe([100, 100, 100], [90, 90, 90]) > 0


def test_cv_rmse_is_never_negative():
    assert cv_rmse([100, 100, 100], [110, 90, 120]) >= 0


def test_accepts_list_numpy_and_pandas(hand_example):
    m, s = hand_example["measured"], hand_example["simulated"]
    expected = hand_example["nmbe"]
    assert nmbe(np.array(m), np.array(s)) == pytest.approx(expected)
    assert nmbe(pd.Series(m), pd.Series(s)) == pytest.approx(expected)


# ---------- Edge cases ----------
# NOTE: these assume bad input raises ValueError. Agree this behaviour with
# whoever owns metrics.py; change or delete these tests if it differs.

def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        nmbe([1, 2, 3], [1, 2])
    with pytest.raises(ValueError):
        cv_rmse([1, 2, 3], [1, 2])


def test_zero_mean_measured_raises():
    # mean(M) = 0 would divide by zero.
    with pytest.raises(ValueError):
        nmbe([0, 0, 0], [1, 1, 1])
    with pytest.raises(ValueError):
        cv_rmse([0, 0, 0], [1, 1, 1])
