"""Calibration: scale inventory-based estimates to match billed consumption.

The model is  simulated[m] = sum over load types lt of  scale[lt] * nominal[lt] * season[lt][m]
and we choose the scale factors with scipy.optimize.least_squares.

The target is what the building CONSUMED, not only what it imported:
    consumption = kwh_import + solar_generation_kwh - kwh_export
because the college has rooftop solar. If the solar columns are absent, the
result says so in `notes` (import only is then a lower bound of consumption).
A partly filled solar column raises an error: gaps are never filled silently.

Modes (`mode`):
  "global"     one factor for everything (start here)
  "ac_vs_rest" two factors: AC and everything else (identifiable from seasons)
  "load_type"  one factor per load type. Load types with the same seasonal
               shape cannot be separated by monthly bills; a weak pull towards
               1.0 keeps the fit stable and a note is added. Treat as indicative.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from urbansynq.metrics import check_ashrae, cv_rmse, nmbe
from urbansynq.zones import zone_monthly_by_month

BOUNDS = (0.1, 5.0)
RIDGE = 0.02  # relative weight of the pull towards 1.0 in "load_type" mode


@dataclass
class CalibrationResult:
    scale_factors: dict
    simulated_monthly: pd.Series
    measured_monthly: pd.Series
    nmbe: float
    cv_rmse: float
    mode: str
    n_months: int
    passes_ashrae_monthly: bool
    notes: list = field(default_factory=list)


def measured_consumption(bills_df: pd.DataFrame) -> tuple[pd.Series, list]:
    """Monthly consumption in kWh and notes about what was (not) available."""
    notes: list = []
    for col in ("kwh_import",):
        if bills_df[col].isna().any():
            raise ValueError("kwh_import has missing months; fix or remove them first")
    total = bills_df["kwh_import"].astype(float).copy()
    for col, sign, label in (
        ("solar_generation_kwh", 1.0, "solar generation"),
        ("kwh_export", -1.0, "export"),
    ):
        if col not in bills_df.columns or bills_df[col].isna().all():
            notes.append(f"{label} not provided: calibrated without it (assumed 0)")
            continue
        if bills_df[col].isna().any():
            raise ValueError(f"{col} is partly missing; fill it explicitly or drop the column")
        total = total + sign * bills_df[col].astype(float)
    total.index = bills_df["month"].to_numpy()
    total.name = "measured_kwh"
    return total, notes


def _groups(mode: str, load_types: list[str]) -> dict[str, list[str]]:
    if mode == "global":
        return {"all": list(load_types)}
    if mode == "ac_vs_rest":
        return {"ac": [x for x in load_types if x == "ac"],
                "rest": [x for x in load_types if x != "ac"]}
    if mode == "load_type":
        return {x: [x] for x in load_types}
    raise ValueError("mode must be 'global', 'ac_vs_rest' or 'load_type'")


def calibrate(inventory_df: pd.DataFrame, bills_df: pd.DataFrame, tariff=None,
              mode: str = "global", p: int = 1) -> CalibrationResult:
    """Fit scale factors to the bills. `tariff` is accepted for the contract; the
    current fit is on kWh only and does not use it."""
    measured, notes = measured_consumption(bills_df)
    months = list(measured.index)
    if len(months) < 12:
        notes.append(
            f"only {len(months)} months of bills: below the 12 needed for a reliable calibration"
        )

    shaped = zone_monthly_by_month(inventory_df, months)  # months x load types
    groups = {g: [lt for lt in lts if lt in shaped.columns]
              for g, lts in _groups(mode, list(shaped.columns)).items()}
    groups = {g: lts for g, lts in groups.items() if lts}
    names = list(groups)
    basis = np.column_stack([shaped[groups[g]].sum(axis=1).to_numpy() for g in names])
    y = measured.to_numpy()
    scale_ref = y.mean()

    def resid(x):
        r = (basis @ x - y) / scale_ref
        if mode == "load_type":
            r = np.concatenate([r, RIDGE * (x - 1.0)])
        return r

    sol = least_squares(resid, x0=np.ones(len(names)), bounds=BOUNDS)
    scales = dict(zip(names, map(float, sol.x), strict=True))
    if mode == "load_type":
        notes.append("per-load-type factors are only indicative: monthly bills cannot "
                     "separate loads with the same seasonal shape")
    if any(abs(v - b) < 1e-6 for v in scales.values() for b in BOUNDS):
        notes.append("a scale factor hit its bound (0.1 or 5.0): check the inventory")

    sim = pd.Series(basis @ sol.x, index=measured.index, name="simulated_kwh")
    n, c = nmbe(y, sim.to_numpy(), p), cv_rmse(y, sim.to_numpy(), p)
    ok = check_ashrae(n, c, "monthly")["passes"]
    return CalibrationResult(scales, sim, measured, n, c, mode, len(months), ok, notes)


def residual_pattern(result: CalibrationResult) -> dict:
    """Is the leftover error a constant bias or seasonal? Simple diagnostics.

    Returns the mean residual (bias) and the correlation of the residual with
    the calendar month sequence; a strong correlation points to a seasonal gap.
    """
    r = (result.measured_monthly - result.simulated_monthly).to_numpy()
    mean_m = result.measured_monthly.mean()
    bias_pct = float(r.mean() / mean_m * 100)
    spread_pct = float(r.std() / mean_m * 100)
    if r.std() < 1e-9:
        corr = 0.0
    else:
        corr = float(np.corrcoef(np.cos(2 * np.pi * np.arange(len(r)) / 12), r)[0, 1])
    return {"bias_pct": bias_pct, "residual_spread_pct": spread_pct, "seasonal_corr": corr}
