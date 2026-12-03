"""Tariff settings, validated (contract section 3.2). Owner: Mahajan.

Load a tariff with `load_tariff("data/tariff.example.yaml")`. Bad files fail with a clear message.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

NonNegative = Annotated[float, Field(ge=0)]


class TimeSlab(BaseModel):
    """One time-of-day energy rate, hours from 0 to 24."""

    model_config = ConfigDict(extra="forbid")

    start_hour: float = Field(ge=0, le=24)
    end_hour: float = Field(ge=0, le=24)
    rate: NonNegative

    @model_validator(mode="after")
    def _start_before_end(self) -> TimeSlab:
        if self.start_hour >= self.end_hour:
            raise ValueError("start_hour must be smaller than end_hour")
        return self


class Tariff(BaseModel):
    """One consumer category's tariff. Extra or misspelt fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=1)
    energy_charge_per_kwh: NonNegative | list[TimeSlab]  # INR per unit, flat or by time of day
    demand_charge_per_kva_month: NonNegative
    fixed_charge_per_month: NonNegative
    pf_threshold: float = Field(gt=0, le=1)
    pf_penalty_rate: NonNegative
    pf_incentive_rate: NonNegative
    metering: Literal["net", "gross", "unknown"] = "unknown"
    source_url: HttpUrl | None = None
    assumed: bool = True

    # Optional additions (proposed, not yet in the contract). The defaults keep the old behaviour.
    billing_unit: Literal["kWh", "kVAh"] = "kWh"  # some orders bill per kVAh, not per kWh
    wheeling_charge_per_unit: NonNegative = 0.0  # INR per billing unit, if the order lists one

    @model_validator(mode="after")
    def _real_tariff_needs_a_source(self) -> Tariff:
        if not self.assumed and self.source_url is None:
            raise ValueError("source_url is required when assumed is false")
        return self


def load_tariff(path: str | Path) -> Tariff:
    """Read a tariff YAML file and validate it."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping of tariff fields")
    return Tariff(**data)
