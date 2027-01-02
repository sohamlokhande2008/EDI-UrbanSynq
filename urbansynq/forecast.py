"""UrbanPulse: ridge regression for daily and monthly electricity forecasting.

Learns daily demand shape (weekday effect + 3-harmonic seasonal Fourier waves)
from the 5 BDG2 training buildings only. A new building's overall scale comes
solely from its own uploaded monthly bills.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings

NAME = "UrbanPulse"
ALGORITHM = "Ridge Regression (Weekday + 3-Harmonic Fourier)"
DEFAULT_ALPHA = 1.0
DEFAULT_RATE_PER_KWH = 8.0  # assumed INR/kWh
DEFAULT_EMISSIONS_KG_PER_KWH = 0.82  # assumed kg CO2/kWh


def _features(days: pd.DatetimeIndex) -> np.ndarray:
    angle = 2 * np.pi * days.day_of_year.to_numpy() / 365.25
    waves = [f(k * angle) for k in (1, 2, 3) for f in (np.sin, np.cos)]
    return np.column_stack([np.eye(7)[days.day_of_week], *waves])


def _daily(building_id: str, split: str) -> pd.Series:
    df = BDG2Source(building_id, split=split)._hourly
    return df.set_index("timestamp")["kwh"].resample("D").sum(min_count=24).dropna()


@lru_cache(maxsize=1)
def training_buildings() -> tuple[str, ...]:
    """Return the 5 BDG2 training building IDs used to fit UrbanPulse."""
    return tuple(list_buildings(split="train"))


@lru_cache(maxsize=4)
def train(alpha: float = DEFAULT_ALPHA) -> np.ndarray:
    """Fit on the training buildings, each normalized by its own mean day."""
    series = [_daily(b, "train") for b in training_buildings()]
    x = np.vstack([_features(s.index) for s in series])
    y = np.concatenate([(s / s.mean()).to_numpy() for s in series])
    return np.linalg.solve(x.T @ x + alpha * np.eye(x.shape[1]), x.T @ y)


def shape(days: pd.DatetimeIndex) -> np.ndarray:
    return np.clip(_features(days) @ train(), 0.05, None)


def forecast(
    bills: dict[str, float],
    month: str,
    *,
    rate_per_kwh: float = DEFAULT_RATE_PER_KWH,
    emissions_factor: float = DEFAULT_EMISSIONS_KG_PER_KWH,
) -> dict:
    """Forecast daily and monthly kWh for `month` ('YYYY-MM') from monthly bills."""
    if not bills:
        raise ValueError("Provide at least one monthly bill.")
    levels = []
    for m, kwh in bills.items():
        if kwh <= 0:
            raise ValueError(f"Bill kWh for {m} must be positive.")
        start = pd.Period(m, "M")
        days = pd.date_range(start.start_time, periods=start.days_in_month)
        levels.append(kwh / float(shape(days).sum()))

    target = pd.Period(month, "M")
    days = pd.date_range(target.start_time, periods=target.days_in_month)
    daily = shape(days) * float(np.mean(levels))

    daily_rows = [
        {
            "date": d.strftime("%Y-%m-%d"),
            "weekday": d.strftime("%a"),
            "is_weekend": bool(d.day_of_week >= 5),
            "kwh": round(float(v), 1),
            "cost_inr": round(float(v) * rate_per_kwh, 0),
        }
        for d, v in zip(days, daily, strict=True)
    ]

    weekday_vals = [r["kwh"] for r in daily_rows if not r["is_weekend"]]
    weekend_vals = [r["kwh"] for r in daily_rows if r["is_weekend"]]
    peak_day = max(daily_rows, key=lambda r: r["kwh"])
    low_day = min(daily_rows, key=lambda r: r["kwh"])
    total_kwh = float(daily.sum())

    return {
        "model": NAME,
        "algorithm": ALGORITHM,
        "alpha": DEFAULT_ALPHA,
        "trained_on": list(training_buildings()),
        "input_months": len(bills),
        "month": month,
        "days_in_month": len(daily_rows),
        "total_kwh": round(total_kwh, 1),
        "average_day_kwh": round(float(daily.mean()), 1),
        "weekday_avg_kwh": round(float(np.mean(weekday_vals)), 1) if weekday_vals else 0.0,
        "weekend_avg_kwh": round(float(np.mean(weekend_vals)), 1) if weekend_vals else 0.0,
        "peak_day": peak_day,
        "lowest_day": low_day,
        "estimated_bill_inr": round(total_kwh * rate_per_kwh, 0),
        "estimated_co2_kg": round(total_kwh * emissions_factor, 1),
        "rate_per_kwh": rate_per_kwh,
        "rate_assumed": True,
        "daily": daily_rows,
    }


@lru_cache(maxsize=1)
def evaluate() -> dict:
    """Out-of-sample test: forecast each month from only the previous month's bill."""
    model_err: list[float] = []
    base_err: list[float] = []
    test_ids = list(list_buildings(split="test"))
    for b in test_ids:
        monthly = _daily(b, "test").resample("MS").sum()
        for i in range(1, len(monthly)):
            prev, now = monthly.index[i - 1], monthly.index[i]
            pred = forecast({f"{prev:%Y-%m}": float(monthly.iloc[i - 1])}, f"{now:%Y-%m}")
            model_err.append(abs(pred["total_kwh"] / float(monthly.iloc[i]) - 1.0))
            same = float(monthly.iloc[i - 1]) * now.days_in_month / prev.days_in_month
            base_err.append(abs(same / float(monthly.iloc[i]) - 1.0))
    return {
        "model_mape_pct": round(100.0 * float(np.mean(model_err)), 2),
        "baseline_mape_pct": round(100.0 * float(np.mean(base_err)), 2),
        "test_buildings": test_ids,
        "samples": len(model_err),
    }
