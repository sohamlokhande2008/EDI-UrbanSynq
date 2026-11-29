"""Shared types and constants for UrbanSynq (contracts v1).

Owner: group leader. Do not change without the group leader's approval, and update
docs/contracts_v1.md and the team READMEs if you do.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:  # these modules are written by teammates
    import pandas as pd

    from urbansynq.config_models import BuildingConfig
    from urbansynq.tariff_models import Tariff

CONTRACT_VERSION = "1"

Source = Literal["real", "assumed"]
Metering = Literal["net", "gross", "unknown"]

LOAD_TYPES = ("lighting", "fans", "ac", "computers", "lab", "other")
NODE_TYPES = ("utility", "transformer", "panel", "load")
SCENARIO_NAMES = (
    "existing_solar",
    "self_consumption",
    "load_shift",
    "solar_expansion",
    "pf_correction",
    "demand_reduction",
    "battery",  # stretch goal
)

WEEKS_PER_MONTH = 52 / 12

# Guideline 14 limits as (|NMBE| %, CV(RMSE) %)
LIMITS = {"monthly": (5.0, 15.0), "hourly": (10.0, 30.0)}


@dataclass(frozen=True)
class BillBreakdown:
    """One month's bill in INR. pf_adjustment is negative for an incentive."""

    energy_charge: float
    demand_charge: float
    fixed_charge: float
    pf_adjustment: float
    total: float


@dataclass(frozen=True)
class CalibrationResult:
    """Output of calibrate.calibrate()."""

    scale_factors: dict[str, float]  # keyed by load_type, or {"global": x}
    simulated_monthly: "pd.DataFrame"  # columns: month, kwh_simulated, kwh_measured
    nmbe: float  # percent
    cv_rmse: float  # percent
    n_months: int
    within_limits: bool
    notes: str = ""


@dataclass(frozen=True)
class LoadRollup:
    """Per-node result of layout.rollup_loads(); one per node id."""

    kw: float  # connected load
    kwh_month: float
    demand_kva: float  # kw * diversity_factor / assumed_power_factor
    loading_pct: float  # demand_kva / rating_kva * 100 (NaN if no rating)
    over_rating: bool  # loading_pct > 100


@dataclass(frozen=True)
class ScenarioResult:
    """Returned by every scenarios.apply_* function. Always a projection (modelled)."""

    name: str  # one of SCENARIO_NAMES
    new_monthly_kwh: "pd.Series"  # index: month (YYYY-MM)
    new_max_demand_kva: float
    new_bill: BillBreakdown  # one representative month, or the annual mean
    annual_saving: float  # INR per year, vs the calibrated baseline
    co2_saved_kg: float  # per year
    cost: float | None = None  # installation cost in INR, for payback
    assumptions: dict[str, object] = field(default_factory=dict)
    label: Literal["modelled"] = "modelled"


class DataSource(Protocol):
    """Same interface for the synthetic, BDG2 and college adapters."""

    name: str
    is_real: bool  # False for synthetic or assumed data

    def get_bills(self) -> "pd.DataFrame": ...  # validated by schemas.BillsSchema
    def get_inventory(self) -> "pd.DataFrame | None": ...  # schemas.InventorySchema
    def get_hourly_load(self) -> "pd.DataFrame | None": ...  # see contracts section 2.3
    def get_building(self) -> "BuildingConfig": ...
    def get_tariff(self) -> "Tariff": ...
