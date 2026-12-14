"""Simple payback and ranking. Owner: Mahajan."""

from __future__ import annotations

import math

import pandas as pd

from urbansynq.contracts import ScenarioResult


def payback_years(cost: float, annual_saving: float) -> float:
    """Years to recover cost; inf if there is no saving."""
    if cost < 0:
        raise ValueError("cost must be 0 or more")
    return cost / annual_saving if annual_saving > 0 else math.inf


def rank_scenarios(results: list[ScenarioResult]) -> pd.DataFrame:
    """Shortest payback first. Unknown cost gives a blank payback, listed last."""
    rows = [
        {
            "name": r.name,
            "annual_saving": round(r.annual_saving, 2),
            "cost": r.cost,
            "payback_years": None if r.cost is None else payback_years(r.cost, r.annual_saving),
            "co2_saved_kg": round(r.co2_saved_kg, 2),
            "label": r.label,
        }
        for r in results
    ]
    columns = ["name", "annual_saving", "cost", "payback_years", "co2_saved_kg", "label"]
    table = pd.DataFrame(rows, columns=columns)
    return table.sort_values("payback_years", na_position="last").reset_index(drop=True)
