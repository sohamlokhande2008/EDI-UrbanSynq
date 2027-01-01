"""Summaries of measured hourly energy for the workspace diagnostics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def hourly_diagnostics(hourly: pd.DataFrame) -> dict:
    """Summarize one-hour meter intervals without filling missing observations."""
    data = hourly.dropna(subset=["timestamp", "kwh"]).copy()
    if data.empty:
        raise ValueError("No hourly readings are available for this building.")
    data["weekday"] = data.timestamp.dt.day_of_week
    data["hour"] = data.timestamp.dt.hour
    means = data.groupby(["weekday", "hour"]).kwh.mean()
    heatmap = [
        [
            float(means.loc[(day, hour)]) if (day, hour) in means.index else None
            for hour in range(24)
        ]
        for day in range(7)
    ]
    # Each hourly kWh reading is the average kW over that one-hour interval.
    ranked = np.sort(data.kwh.to_numpy(dtype=float))[::-1]
    indices = np.unique(np.linspace(0, len(ranked) - 1, min(121, len(ranked))).astype(int))
    duration = [
        {"percent": float(i / max(1, len(ranked) - 1) * 100), "kw": float(ranked[i])}
        for i in indices
    ]
    peak = float(ranked[0])
    mean = float(ranked.mean())
    return {
        "heatmap": heatmap,
        "duration": duration,
        "peak_kw": peak,
        "mean_kw": mean,
        "load_factor": mean / peak if peak > 0 else None,
        "reading_count": len(ranked),
    }
