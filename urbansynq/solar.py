"""M3: hourly solar generation with pvlib (PVWatts ModelChain) + PVGIS TMY weather.

Conventions: azimuth 180 = due south (pvlib), tilt in degrees from horizontal.
Output is kWh per hour, indexed in Asia/Kolkata local time for a TMY
(typical meteorological year: 8760 hours, months taken from different real years).
This is MODELLED generation, not measured.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

LOCAL_TZ = "Asia/Kolkata"
DEFAULT_GAMMA_PDC = -0.004  # per degC, typical crystalline silicon (assumed)
DEFAULT_INVERTER_EFF = 0.96  # assumed


def load_tmy(lat: float, lon: float, cache_dir: str | Path | None = "data/cache") -> pd.DataFrame:
    """PVGIS typical-year weather. Cached to CSV so you hit the network once."""
    cache_file = None
    if cache_dir is not None:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        cache_file = Path(cache_dir) / f"tmy_{lat:.3f}_{lon:.3f}.csv"
        if cache_file.exists():
            return pd.read_csv(cache_file, index_col=0, parse_dates=True)

    from pvlib.iotools import get_pvgis_tmy

    # pvlib's return tuple has changed between versions; the weather DataFrame
    # is always the first element. Check your pinned version's docs.
    weather = get_pvgis_tmy(lat, lon, map_variables=True)[0]
    if cache_file is not None:
        weather.to_csv(cache_file)
    return weather


def solar_hourly(
    capacity_kwp: float,
    lat: float,
    lon: float,
    tilt: float,
    azimuth: float,
    *,
    weather: pd.DataFrame | None = None,
    cache_dir: str | Path | None = "data/cache",
) -> pd.Series:
    """kWh generated in each hour of a typical year for ``capacity_kwp`` of PV.

    Pass ``weather`` (columns ghi, dni, dhi, temp_air, wind_speed; UTC or
    tz-aware index) to run offline or in tests.
    """
    if capacity_kwp < 0:
        raise ValueError("capacity_kwp must be >= 0")
    if capacity_kwp == 0:
        idx = pd.date_range("2005-01-01", periods=8760, freq="h", tz=LOCAL_TZ)
        return pd.Series(0.0, index=idx, name="solar_kwh")

    from pvlib.location import Location
    from pvlib.modelchain import ModelChain
    from pvlib.pvsystem import PVSystem
    from pvlib.temperature import TEMPERATURE_MODEL_PARAMETERS

    if weather is None:
        weather = load_tmy(lat, lon, cache_dir)

    pdc0_w = capacity_kwp * 1000.0
    system = PVSystem(
        surface_tilt=tilt,
        surface_azimuth=azimuth,
        module_parameters={"pdc0": pdc0_w, "gamma_pdc": DEFAULT_GAMMA_PDC},
        inverter_parameters={"pdc0": pdc0_w, "eta_inv_nom": DEFAULT_INVERTER_EFF},
        temperature_model_parameters=TEMPERATURE_MODEL_PARAMETERS["sapm"]["open_rack_glass_glass"],
    )
    location = Location(lat, lon, tz=LOCAL_TZ)
    mc = ModelChain.with_pvwatts(system, location)
    mc.run_model(weather)

    ac_w = mc.results.ac.clip(lower=0).fillna(0.0)
    # Hourly mean power in W over a 1 h step equals Wh; /1000 -> kWh.
    kwh = ac_w / 1000.0
    kwh.index = kwh.index.tz_convert(LOCAL_TZ).floor("h")
    kwh = kwh[~kwh.index.duplicated(keep="first")]
    kwh.name = "solar_kwh"
    return kwh


def monthly_totals(hourly_kwh: pd.Series) -> pd.Series:
    """Sum hourly kWh into calendar months (index = month number 1..12)."""
    return hourly_kwh.groupby(hourly_kwh.index.month).sum().rename("solar_kwh_month")
