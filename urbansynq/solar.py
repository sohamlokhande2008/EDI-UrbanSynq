"""Modelled hourly solar generation with pvlib PVWatts. Owner: Mahajan."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib


def solar_hourly(
    capacity_kwp: float,
    lat: float,
    lon: float,
    tilt: float,
    azimuth: float,
    *,
    weather: pd.DataFrame | None = None,
    utc_offset_hours: float = 5.5,
) -> pd.Series:
    """Return kWh for each hour of a typical year, in naive local time (modelled).

    weather: UTC hourly table with ghi, dni, dhi, temp_air, wind_speed. If not
    given, it is downloaded from PVGIS (needs internet).
    Assumed: PVGIS default losses, -0.4 %/degC, open-rack panels, and the half
    hour of Indian time is rounded down to a whole hour.
    """
    if capacity_kwp <= 0:
        raise ValueError("capacity_kwp must be above 0")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("lat or lon is out of range")
    if not (0 <= tilt <= 90 and 0 <= azimuth <= 360):
        raise ValueError("tilt must be 0 to 90 and azimuth 0 to 360")

    if weather is None:
        weather = pvlib.iotools.get_pvgis_tmy(lat, lon)[0]

    system = pvlib.pvsystem.PVSystem(
        surface_tilt=tilt,
        surface_azimuth=azimuth,
        module_parameters={"pdc0": capacity_kwp * 1000, "gamma_pdc": -0.004},
        inverter_parameters={"pdc0": capacity_kwp * 1000},
        temperature_model_parameters=pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][
            "open_rack_glass_glass"
        ],
        losses_parameters={},
    )
    chain = pvlib.modelchain.ModelChain.with_pvwatts(
        system, pvlib.location.Location(lat, lon)
    )
    chain.run_model(weather)

    kwh = chain.results.ac.fillna(0).clip(lower=0).to_numpy() / 1000
    kwh = np.roll(kwh, int(utc_offset_hours))  # UTC to local
    index = pd.date_range("2025-01-01", periods=len(kwh), freq="h")
    return pd.Series(kwh, index=index, name="solar_kwh")
