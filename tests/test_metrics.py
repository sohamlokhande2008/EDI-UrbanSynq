import numpy as np
import pytest

from urbansynq.metrics import check_ashrae, cv_rmse, nmbe

# Hand example from the README
BILLED = [9000, 8500, 9500, 11000, 12000, 10500]
SIMULATED = [9200, 8400, 9300, 10500, 12600, 10200]


def test_nmbe_hand_example():
    # sum(M - S) = 300, n - p = 5, mean(M) = 10083.33 -> 0.5950 %
    assert nmbe(BILLED, SIMULATED) == pytest.approx(0.5950, abs=1e-3)


def test_cv_rmse_hand_example():
    # sum((M - S)^2) = 790000 -> sqrt(158000) = 397.49 -> 3.942 %
    assert cv_rmse(BILLED, SIMULATED) == pytest.approx(3.942, abs=1e-3)


def test_perfect_model_is_zero():
    assert nmbe(BILLED, BILLED) == 0.0
    assert cv_rmse(BILLED, BILLED) == 0.0


def test_sign_convention_under_prediction_is_positive():
    sim = [x * 0.9 for x in BILLED]
    assert nmbe(BILLED, sim) > 0
    sim = [x * 1.1 for x in BILLED]
    assert nmbe(BILLED, sim) < 0


def test_scale_invariance():
    a = nmbe(BILLED, SIMULATED), cv_rmse(BILLED, SIMULATED)
    k = 7.3
    b = nmbe(np.array(BILLED) * k, np.array(SIMULATED) * k), cv_rmse(
        np.array(BILLED) * k, np.array(SIMULATED) * k
    )
    assert a == pytest.approx(b)


def test_cv_rmse_never_negative_random():
    rng = np.random.default_rng(0)
    for _ in range(50):
        m = rng.uniform(1, 100, 24)
        s = rng.uniform(1, 100, 24)
        assert cv_rmse(m, s) >= 0


def test_p_changes_denominator():
    # more parameters -> smaller n - p -> larger CV(RMSE)
    assert cv_rmse(BILLED, SIMULATED, p=2) > cv_rmse(BILLED, SIMULATED, p=1)


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        nmbe([1, 2, 3], [1, 2])


def test_nan_raises_not_dropped():
    with pytest.raises(ValueError):
        cv_rmse([1, 2, float("nan")], [1, 2, 3])


def test_too_few_points_raises():
    with pytest.raises(ValueError):
        nmbe([5.0], [4.0], p=1)


def test_zero_mean_raises():
    with pytest.raises(ValueError):
        nmbe([1, -1], [0, 0])


def test_check_ashrae_monthly_and_hourly():
    r = check_ashrae(0.595, 3.942, "monthly")
    assert r["passes"] is True
    r = check_ashrae(-6.0, 3.0, "monthly")
    assert r["nmbe_ok"] is False and r["passes"] is False
    # same numbers pass at hourly limits
    assert check_ashrae(-6.0, 20.0, "hourly")["passes"] is True
    assert check_ashrae(0.0, 31.0, "hourly")["cv_rmse_ok"] is False
    with pytest.raises(ValueError):
        check_ashrae(0, 0, "daily")
