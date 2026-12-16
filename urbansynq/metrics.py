"""Calibration metrics from ASHRAE Guideline 14: NMBE and CV(RMSE), in percent.

    NMBE     = sum(M - S) / ((n - p) * mean(M)) * 100
    CV(RMSE) = sqrt(sum((M - S)^2) / (n - p)) / mean(M) * 100

M is measured, S is simulated, n is the number of data points and p is the
number of model parameters (the contract default is p = 1; check the standard
for your model). A positive NMBE means the model under-predicts on average.

Bad input raises ValueError. Missing values are never dropped silently.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np

# ASHRAE Guideline 14 acceptance limits (percent): (|NMBE| max, CV(RMSE) max)
LIMITS = {
    "monthly": (5.0, 15.0),
    "hourly": (10.0, 30.0),
}


def _prepare(measured: Sequence[float], simulated: Sequence[float], p: int):
    m = np.asarray(measured, dtype=float)
    s = np.asarray(simulated, dtype=float)
    if m.ndim != 1 or s.ndim != 1:
        raise ValueError("measured and simulated must be 1-D sequences")
    if m.shape != s.shape:
        raise ValueError(
            f"measured and simulated must have the same length ({m.size} vs {s.size})"
        )
    if np.isnan(m).any() or np.isnan(s).any():
        raise ValueError(
            "NaN found in measured or simulated. Remove or fix missing values "
            "explicitly; they are never dropped silently."
        )
    n = m.size
    if n - p <= 0:
        raise ValueError(f"need more than p={p} data points, got n={n}")
    mean_m = m.mean()
    if mean_m == 0:
        raise ValueError("mean of measured values is zero; the metrics are undefined")
    return m, s, n, mean_m


def nmbe(measured: Sequence[float], simulated: Sequence[float], p: int = 1) -> float:
    """Normalised mean bias error in percent."""
    m, s, n, mean_m = _prepare(measured, simulated, p)
    return float(np.sum(m - s) / ((n - p) * mean_m) * 100.0)


def cv_rmse(measured: Sequence[float], simulated: Sequence[float], p: int = 1) -> float:
    """Coefficient of variation of the RMSE in percent."""
    m, s, n, mean_m = _prepare(measured, simulated, p)
    return float(np.sqrt(np.sum((m - s) ** 2) / (n - p)) / mean_m * 100.0)


def check_ashrae(nmbe_pct: float, cv_rmse_pct: float, resolution: str = "monthly") -> dict:
    """Compare results with the Guideline 14 limits.

    resolution is "monthly" (NMBE within +/-5, CV(RMSE) within 15) or
    "hourly" (NMBE within +/-10, CV(RMSE) within 30).
    """
    if resolution not in LIMITS:
        raise ValueError(f"resolution must be one of {sorted(LIMITS)}")
    nmbe_lim, cv_lim = LIMITS[resolution]
    nmbe_ok = abs(nmbe_pct) <= nmbe_lim
    cv_ok = cv_rmse_pct <= cv_lim
    return {
        "resolution": resolution,
        "nmbe": nmbe_pct,
        "nmbe_limit": nmbe_lim,
        "nmbe_ok": bool(nmbe_ok),
        "cv_rmse": cv_rmse_pct,
        "cv_rmse_limit": cv_lim,
        "cv_rmse_ok": bool(cv_ok),
        "passes": bool(nmbe_ok and cv_ok),
    }
