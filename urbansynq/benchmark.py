"""Train/Test benchmark runner for BDG2 buildings.

Fits calibration scale factors on the TRAINING split only, then evaluates
those learned parameters out-of-sample on the unseen TESTING split so there
is zero data leakage.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from urbansynq.calibrate import _groups, calibrate, measured_consumption
from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings, load_metadata
from urbansynq.metrics import check_ashrae, cv_rmse, nmbe
from urbansynq.zones import zone_monthly_by_month


@dataclass(frozen=True)
class BuildingEvaluation:
    """Per-building evaluation record for train or test split."""

    building_id: str
    split: str
    usage: str
    sqm: float
    n_months: int
    nmbe: float
    cv_rmse: float
    mae_kwh: float
    r2: float
    passes_ashrae: bool
    measured: pd.Series
    predicted: pd.Series


@dataclass(frozen=True)
class BenchmarkResult:
    """Complete BDG2 Train/Test benchmark output."""

    mode: str
    learned_scales: dict[str, float]
    train_results: list[BuildingEvaluation]
    test_results: list[BuildingEvaluation]

    def summary_table(self) -> pd.DataFrame:
        """Return a tidy DataFrame comparing all train and test buildings."""
        rows = []
        for rec in (*self.train_results, *self.test_results):
            rows.append(
                {
                    "Building": rec.building_id,
                    "Split": rec.split.upper(),
                    "Type": rec.usage,
                    "Area (m²)": round(rec.sqm, 0),
                    "Months": rec.n_months,
                    "NMBE (%)": round(rec.nmbe, 2),
                    "CV(RMSE) (%)": round(rec.cv_rmse, 2),
                    "MAE (kWh)": round(rec.mae_kwh, 0),
                    "R²": round(rec.r2, 3),
                    "ASHRAE 14": "PASS" if rec.passes_ashrae else "FAIL",
                }
            )
        return pd.DataFrame(rows)

    def aggregate_metrics(self, split: str) -> dict[str, float]:
        """Compute mean metrics and pass rate for 'train' or 'test'."""
        recs = self.train_results if split == "train" else self.test_results
        if not recs:
            return {"nmbe": 0.0, "cv_rmse": 0.0, "r2": 0.0, "pass_rate": 0.0, "count": 0.0}
        return {
            "nmbe": float(np.mean([abs(r.nmbe) for r in recs])),
            "cv_rmse": float(np.mean([r.cv_rmse for r in recs])),
            "r2": float(np.mean([r.r2 for r in recs])),
            "pass_rate": float(np.mean([100.0 if r.passes_ashrae else 0.0 for r in recs])),
            "count": float(len(recs)),
        }


def _r2_score(measured: np.ndarray, predicted: np.ndarray) -> float:
    ss_res = float(np.sum((measured - predicted) ** 2))
    ss_tot = float(np.sum((measured - np.mean(measured)) ** 2))
    if ss_tot <= 1e-12:
        return 1.0 if ss_res <= 1e-12 else 0.0
    return 1.0 - ss_res / ss_tot


def _predict_with_scales(
    inventory_df: pd.DataFrame,
    months: list[str],
    mode: str,
    scales: dict[str, float],
) -> pd.Series:
    shaped = zone_monthly_by_month(inventory_df, months)
    groups = _groups(mode, list(shaped.columns))
    pred = np.zeros(len(months), dtype=float)
    for gname, lts in groups.items():
        cols = [lt for lt in lts if lt in shaped.columns]
        if not cols:
            continue
        factor = float(scales.get(gname, 1.0))
        pred += factor * shaped[cols].sum(axis=1).to_numpy()
    return pd.Series(pred, index=pd.Index(months, name="month"), name="predicted_kwh")


def _evaluate_source(
    src: BDG2Source,
    split: str,
    mode: str,
    scales: dict[str, float],
    intensity: float,
) -> BuildingEvaluation:
    bills = src.get_bills()
    inv = src.get_inventory(reference_mean_kw=_reference_load(src, intensity))
    measured, _ = measured_consumption(bills)
    months = list(measured.index)
    predicted = _predict_with_scales(inv, months, mode, scales)

    m_arr = measured.to_numpy(dtype=float)
    p_arr = predicted.to_numpy(dtype=float)
    n_val = float(nmbe(m_arr, p_arr, p=1))
    c_val = float(cv_rmse(m_arr, p_arr, p=1))
    mae_val = float(np.mean(np.abs(m_arr - p_arr)))
    r2_val = _r2_score(m_arr, p_arr)
    passed = check_ashrae(n_val, c_val, "monthly")["passes"]
    meta = src.metadata

    return BuildingEvaluation(
        building_id=src.building_id,
        split=split,
        usage=str(meta.get("primaryspaceusage", "Education")),
        sqm=float(meta.get("sqm", 0.0)),
        n_months=len(months),
        nmbe=n_val,
        cv_rmse=c_val,
        mae_kwh=mae_val,
        r2=r2_val,
        passes_ashrae=passed,
        measured=measured,
        predicted=predicted,
    )


def training_intensity() -> float:
    """Median mean kW per square metre from training metadata only."""
    meta = load_metadata(split="train")
    area = pd.to_numeric(meta["sqm"], errors="coerce")
    mean = pd.to_numeric(meta["mean_kwh"], errors="coerce")
    intensity = (mean / area).replace([np.inf, -np.inf], np.nan)
    valid = intensity[(area > 0) & (mean > 0) & intensity.notna()]
    if valid.empty:
        raise ValueError("Training buildings need positive area and mean hourly load.")
    return float(valid.median())


def _reference_load(src: BDG2Source, intensity: float) -> float:
    area = float(src.metadata["sqm"])
    if not np.isfinite(area) or area <= 0:
        raise ValueError("Benchmark buildings need a positive floor area.")
    return area * intensity


def run_bdg2_benchmark(mode: str = "ac_vs_rest") -> BenchmarkResult:
    """Train calibration parameters on BDG2 train split and evaluate on unseen test split."""
    train_ids = list_buildings(split="train")
    test_ids = list_buildings(split="test")

    if not train_ids or not test_ids:
        raise ValueError("Both 'train' and 'test' BDG2 splits must contain at least one building.")

    intensity = training_intensity()

    # 1. Fit each training building and aggregate learned scale factors (mean across train set).
    per_building_scales: list[dict[str, float]] = []
    train_sources: list[BDG2Source] = []
    for bid in train_ids:
        src = BDG2Source(building_id=bid, split="train")
        cal = calibrate(
            src.get_inventory(reference_mean_kw=_reference_load(src, intensity)),
            src.get_bills(), src.get_tariff(), mode=mode,
        )
        per_building_scales.append(dict(cal.scale_factors))
        train_sources.append(src)

    all_keys = sorted({k for d in per_building_scales for k in d})
    learned_scales = {
        k: round(float(np.mean([d[k] for d in per_building_scales if k in d])), 4)
        for k in all_keys
    }

    # 2. Evaluate learned parameters on both train and completely unseen test buildings.
    train_results = [
        _evaluate_source(src, "train", mode, learned_scales, intensity) for src in train_sources
    ]
    test_results = [
        _evaluate_source(
            BDG2Source(building_id=bid, split="test"), "test", mode, learned_scales, intensity
        )
        for bid in test_ids
    ]

    return BenchmarkResult(
        mode=mode,
        learned_scales=learned_scales,
        train_results=train_results,
        test_results=test_results,
    )


