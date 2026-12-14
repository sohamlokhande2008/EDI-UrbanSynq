"""Tariff +/-10 % and solar-size sensitivity (modelled). Owner: Mahajan."""

from __future__ import annotations

import pandas as pd

from urbansynq.config_models import BuildingConfig
from urbansynq.payback import payback_years
from urbansynq.scenarios import apply_solar_expansion
from urbansynq.solar import solar_hourly
from urbansynq.tariff_models import Tariff


def scale_tariff(tariff: Tariff, factor: float) -> Tariff:
    """Multiply the energy, demand, fixed and wheeling rates by factor."""
    data = tariff.model_dump()
    rate = data["energy_charge_per_kwh"]
    if isinstance(rate, list):
        data["energy_charge_per_kwh"] = [s | {"rate": s["rate"] * factor} for s in rate]
    else:
        data["energy_charge_per_kwh"] = rate * factor
    for key in (
        "demand_charge_per_kva_month",
        "fixed_charge_per_month",
        "wheeling_charge_per_unit",
    ):
        data[key] *= factor
    return Tariff(**data)


def sensitivity_table(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    sizes_kwp: list[float],
    cost_per_kwp: float,
    hourly_per_kwp: pd.Series | None = None,
) -> pd.DataFrame:
    """Saving and payback for each tariff level and extra solar size."""
    if hourly_per_kwp is None:
        if building.solar is None:
            raise ValueError("the building config has no solar block")
        place = building.building.location
        hourly_per_kwp = solar_hourly(
            1, place.lat, place.lon, building.solar.tilt_deg, building.solar.azimuth_deg
        )
    rows = []
    for factor in (0.9, 1.0, 1.1):
        for size in sizes_kwp:
            r = apply_solar_expansion(
                baseline, building, scale_tariff(tariff, factor),
                extra_kwp=size, cost_per_kwp=cost_per_kwp, hourly=hourly_per_kwp * size,
            )
            rows.append(
                {
                    "tariff_factor": factor,
                    "extra_kwp": size,
                    "annual_saving": round(r.annual_saving, 2),
                    "payback_years": payback_years(r.cost, r.annual_saving),
                    "label": r.label,
                }
            )
    return pd.DataFrame(rows)
