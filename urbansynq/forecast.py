"""UrbanPulse: ridge regression for daily electricity use.

It learns the shape of daily use (weekday and season) from the training buildings.
The size of a new building comes from its own uploaded bills.
"""

from functools import lru_cache

import numpy as np
import pandas as pd

from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings

NAME = "UrbanPulse"


def _features(days: pd.DatetimeIndex) -> np.ndarray:
    angle = 2 * np.pi * days.day_of_year.to_numpy() / 365.25
    waves = [f(k * angle) for k in (1, 2, 3) for f in (np.sin, np.cos)]
    return np.column_stack([np.eye(7)[days.day_of_week], *waves])


def _daily(building_id: str, split: str) -> pd.Series:
    df = BDG2Source(building_id, split=split)._hourly
    return df.set_index("timestamp")["kwh"].resample("D").sum(min_count=24).dropna()


@lru_cache(maxsize=1)
def train(alpha: float = 1.0) -> np.ndarray:
    """Fit on the training buildings, each scaled by its own average day."""
    series = [_daily(b, "train") for b in list_buildings(split="train")]
    x = np.vstack([_features(s.index) for s in series])
    y = np.concatenate([(s / s.mean()).to_numpy() for s in series])
    return np.linalg.solve(x.T @ x + alpha * np.eye(x.shape[1]), x.T @ y)


def shape(days: pd.DatetimeIndex) -> np.ndarray:
    return _features(days) @ train()


def forecast(bills: dict[str, float], month: str) -> dict:
    """Daily kWh for `month` ("YYYY-MM"), given monthly bills {"YYYY-MM": kWh}."""
    levels = []
    for m, kwh in bills.items():
        start = pd.Period(m, "M")
        days = pd.date_range(start.start_time, periods=start.days_in_month)
        levels.append(kwh / shape(days).sum())
    target = pd.Period(month, "M")
    days = pd.date_range(target.start_time, periods=target.days_in_month)
    daily = shape(days) * np.mean(levels)
    return {
        "model": NAME,
        "month": month,
        "total_kwh": round(float(daily.sum()), 1),
        "average_day_kwh": round(float(daily.mean()), 1),
        "daily": [
            {"date": d.strftime("%Y-%m-%d"), "kwh": round(float(v), 1)}
            for d, v in zip(days, daily, strict=True)
        ],
    }


@lru_cache(maxsize=1)
def evaluate() -> dict:
    """Test buildings: forecast each month from the previous month's bill only."""
    model_err, base_err = [], []
    for b in list_buildings(split="test"):
        monthly = _daily(b, "test").resample("MS").sum()
        for i in range(1, len(monthly)):
            prev, now = monthly.index[i - 1], monthly.index[i]
            pred = forecast({f"{prev:%Y-%m}": monthly.iloc[i - 1]}, f"{now:%Y-%m}")
            model_err.append(abs(pred["total_kwh"] / monthly.iloc[i] - 1))
            same = monthly.iloc[i - 1] * now.days_in_month / prev.days_in_month
            base_err.append(abs(same / monthly.iloc[i] - 1))
    return {
        "model_mape_pct": round(100 * float(np.mean(model_err)), 2),
        "baseline_mape_pct": round(100 * float(np.mean(base_err)), 2),
    }
