"""Savings scenarios. Every result is a modelled projection. Owner: Mahajan.

baseline is the bills table (contract 2.1). Netting is done month by month, so
solar used on site is an estimate. Banking of units between months is ignored.
Surplus earns export_rate_per_kwh (default 0, assumed) unless metering is net.
"""

from __future__ import annotations

import math
from dataclasses import fields

import pandas as pd

from urbansynq.bill import compute_bill
from urbansynq.config_models import BuildingConfig
from urbansynq.contracts import BillBreakdown, ScenarioResult
from urbansynq.solar import solar_hourly
from urbansynq.tariff_models import Tariff


def _prepare(baseline: pd.DataFrame) -> pd.DataFrame:
    if baseline.empty:
        raise ValueError("baseline has no months")
    df = baseline.copy().reset_index(drop=True)
    for column in ("kwh_export", "solar_generation_kwh"):
        if column not in df:
            df[column] = 0.0
        df[column] = df[column].fillna(0.0)
    return df


def _bills(df: pd.DataFrame, tariff: Tariff, export_rate: float) -> list[BillBreakdown]:
    result = []
    for row in df.itertuples():
        units, credit = row.kwh_import, row.kwh_export * export_rate
        if tariff.metering == "net":
            units, credit = max(row.kwh_import - row.kwh_export, 0.0), 0.0
        b = compute_bill(units, row.max_demand_kva, row.power_factor, tariff)
        result.append(
            BillBreakdown(
                b.energy_charge, b.demand_charge, b.fixed_charge, b.pf_adjustment,
                b.total - credit,
            )
        )
    return result


def _result(
    name: str,
    old: pd.DataFrame,
    new: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    export_rate: float,
    assumptions: dict[str, object],
    cost: float | None = None,
) -> ScenarioResult:
    before = _bills(old, tariff, export_rate)
    after = _bills(new, tariff, export_rate)
    n = len(old)
    mean = BillBreakdown(
        **{f.name: sum(getattr(b, f.name) for b in after) / n for f in fields(BillBreakdown)}
    )
    saving = (sum(b.total for b in before) - sum(b.total for b in after)) * 12 / n
    avoided = (
        (old.kwh_import - old.kwh_export).sum() - (new.kwh_import - new.kwh_export).sum()
    ) * 12 / n
    return ScenarioResult(
        name=name,
        new_monthly_kwh=pd.Series(new.kwh_import.to_numpy(), index=new.month.to_numpy()),
        new_max_demand_kva=float(new.max_demand_kva.max()),
        new_bill=mean,
        annual_saving=float(saving),
        co2_saved_kg=float(avoided * building.emissions_factor_kg_per_kwh),
        cost=cost,
        assumptions={"tariff_assumed": tariff.assumed, "metering": tariff.metering}
        | assumptions,
    )


def _expected_monthly(
    building: BuildingConfig, capacity_kwp: float, hourly: pd.Series | None
) -> pd.Series:
    """Expected kWh for calendar months 1 to 12."""
    if hourly is None:
        if building.solar is None:
            raise ValueError("the building config has no solar block")
        hourly = solar_hourly(
            capacity_kwp,
            building.building.location.lat,
            building.building.location.lon,
            building.solar.tilt_deg,
            building.solar.azimuth_deg,
        )
    return hourly.groupby(hourly.index.month).sum()


def _add_generation(df: pd.DataFrame, extra: pd.Series, tariff: Tariff) -> pd.DataFrame:
    """Extra solar cuts import first; the rest is exported (all of it if gross)."""
    new = df.copy()
    used = extra.clip(upper=new.kwh_import) if tariff.metering != "gross" else extra * 0
    new["kwh_import"] = new.kwh_import - used
    new["kwh_export"] = new.kwh_export + extra - used
    new["solar_generation_kwh"] = new.solar_generation_kwh + extra
    return new


def apply_existing_solar(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    hourly: pd.Series | None = None,
    threshold: float = 0.9,
    export_rate_per_kwh: float = 0.0,
) -> ScenarioResult:
    """Compare actual with expected generation and value the shortfall."""
    if building.solar is None:
        raise ValueError("the building config has no solar block")
    if "solar_generation_kwh" not in baseline or baseline.solar_generation_kwh.isna().any():
        raise ValueError("solar_generation_kwh is needed for every month")
    df = _prepare(baseline)
    monthly = _expected_monthly(building, building.solar.capacity_kwp, hourly)
    expected = df.month.str[5:7].astype(int).map(monthly)
    shortfall = (expected - df.solar_generation_kwh).clip(lower=0)
    low = df.month[df.solar_generation_kwh < threshold * expected].tolist()
    return _result(
        "existing_solar", df, _add_generation(df, shortfall, tariff), building, tariff,
        export_rate_per_kwh,
        {
            "expected_kwh": float(expected.sum()),
            "actual_kwh": float(df.solar_generation_kwh.sum()),
            "shortfall_months": low,
            "threshold_assumed": threshold,
        },
    )


def apply_self_consumption(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    export_rate_per_kwh: float = 0.0,
) -> ScenarioResult:
    """Report solar used on site and surplus. It changes nothing, so saving is 0."""
    df = _prepare(baseline)
    generated = float(df.solar_generation_kwh.sum())
    surplus = float(df.kwh_export.sum())
    used = max(generated - surplus, 0.0)
    return _result(
        "self_consumption", df, df, building, tariff, export_rate_per_kwh,
        {
            "self_used_kwh": used,
            "surplus_kwh": surplus,
            "self_consumption_pct": used / generated * 100 if generated else 0.0,
        },
    )


def apply_load_shift(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    shift_kwh_per_month: float,
    export_rate_per_kwh: float = 0.0,
    cost: float | None = None,
) -> ScenarioResult:
    """Move flexible load into solar hours, using up surplus solar."""
    if shift_kwh_per_month < 0:
        raise ValueError("shift_kwh_per_month must be 0 or more")
    df = _prepare(baseline)
    moved = df[["kwh_import", "kwh_export"]].min(axis=1).clip(upper=shift_kwh_per_month)
    if tariff.metering == "gross":
        moved = moved * 0
    new = df.assign(kwh_import=df.kwh_import - moved, kwh_export=df.kwh_export - moved)
    return _result(
        "load_shift", df, new, building, tariff, export_rate_per_kwh,
        {"shift_kwh_per_month": shift_kwh_per_month, "time_of_day_rates_modelled": False},
        cost,
    )


def apply_solar_expansion(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    extra_kwp: float,
    cost_per_kwp: float,
    hourly: pd.Series | None = None,
    export_rate_per_kwh: float = 0.0,
) -> ScenarioResult:
    """Add capacity. hourly, if given, must be the output for extra_kwp."""
    if extra_kwp <= 0 or cost_per_kwp < 0:
        raise ValueError("extra_kwp must be above 0 and cost_per_kwp 0 or more")
    df = _prepare(baseline)
    monthly = _expected_monthly(building, extra_kwp, hourly)
    extra = df.month.str[5:7].astype(int).map(monthly)
    return _result(
        "solar_expansion", df, _add_generation(df, extra, tariff), building, tariff,
        export_rate_per_kwh,
        {"extra_kwp": extra_kwp, "cost_per_kwp_assumed": cost_per_kwp},
        extra_kwp * cost_per_kwp,
    )


def apply_pf_correction(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    target_pf: float = 0.99,
    cost_per_kvar: float | None = None,
    export_rate_per_kwh: float = 0.0,
) -> ScenarioResult:
    """Capacitors raise power factor, which also lowers kVA demand."""
    if not 0 < target_pf <= 1:
        raise ValueError("target_pf must be above 0 and at most 1")
    df = _prepare(baseline)
    new_pf = df.power_factor.clip(lower=target_pf)
    kw = df.max_demand_kva * df.power_factor
    kvar = max(
        p * (math.tan(math.acos(a)) - math.tan(math.acos(b)))
        for p, a, b in zip(kw, df.power_factor, new_pf, strict=True)
    )
    new = df.assign(power_factor=new_pf, max_demand_kva=kw / new_pf)
    cost = None if cost_per_kvar is None else kvar * cost_per_kvar
    return _result(
        "pf_correction", df, new, building, tariff, export_rate_per_kwh,
        {"target_pf": target_pf, "capacitor_kvar": kvar, "cost_per_kvar": cost_per_kvar},
        cost,
    )


def apply_demand_reduction(
    baseline: pd.DataFrame,
    building: BuildingConfig,
    tariff: Tariff,
    *,
    percent: float,
    cost: float | None = None,
    export_rate_per_kwh: float = 0.0,
) -> ScenarioResult:
    """Cut maximum demand by percent."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must be 0 to 100")
    df = _prepare(baseline)
    new = df.assign(max_demand_kva=df.max_demand_kva * (1 - percent / 100))
    return _result(
        "demand_reduction", df, new, building, tariff, export_rate_per_kwh,
        {"percent": percent, "demand_savings_are_estimates": True},
        cost,
    )
