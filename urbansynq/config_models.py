"""Pydantic models that validate the building config JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Location(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class BuildingInfo(BaseModel):
    name: str
    floor_area_m2: float | None = Field(default=None, gt=0)
    location: Location


class SolarConfig(BaseModel):
    capacity_kwp: float = Field(gt=0)
    tilt_deg: float = Field(ge=0, le=90)
    azimuth_deg: float = Field(ge=0, le=360)
    install_year: int | None = None
    assumed: bool = True


LoadType = Literal["lighting", "fans", "ac", "computers", "lab", "other"]


class _NodeBase(BaseModel):
    """Fields every node has. extra='forbid' catches typos like 'rating_kv'."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    assumed: bool = True


class UtilityNode(_NodeBase):
    type: Literal["utility"]


class TransformerNode(_NodeBase):
    type: Literal["transformer"]
    parent: str
    rating_kva: float = Field(gt=0)


class PanelNode(_NodeBase):
    type: Literal["panel"]
    parent: str
    rating_kva: float = Field(gt=0)


class SolarNode(_NodeBase):
    type: Literal["solar"]
    parent: str
    capacity_kwp: float = Field(gt=0)


class LoadNode(_NodeBase):
    type: Literal["load"]
    parent: str
    load_type: LoadType
    count: int = Field(gt=0)
    rating_w: float = Field(gt=0)
    hours_per_day: float = Field(ge=0, le=24)
    days_per_week: float = Field(ge=0, le=7)


# Pydantic picks the right class by looking at the "type" field.
Node = Annotated[
    Union[UtilityNode, TransformerNode, PanelNode, SolarNode, LoadNode],
    Field(discriminator="type"),
]


class BuildingConfig(BaseModel):
    """The whole building config file."""

    model_config = ConfigDict(extra="forbid")

    building: BuildingInfo
    tariff_file: str
    emissions_factor_kg_per_kwh: float = Field(gt=0)
    emissions_factor_assumed: bool = True
    solar: SolarConfig | None = None
    nodes: list[Node] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_tree_basics(self) -> "BuildingConfig":
        """Cross-node checks that a single node cannot do on its own."""
        ids = [n.id for n in self.nodes]

        # 1. ids must be unique
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"Duplicate node ids: {duplicates}")

        # 2. exactly one utility (the root)
        utilities = [n.id for n in self.nodes if n.type == "utility"]
        if len(utilities) != 1:
            raise ValueError(
                f"Expected exactly one 'utility' node, found {len(utilities)}: {utilities}"
            )

        # 3. every parent must exist
        id_set = set(ids)
        for n in self.nodes:
            parent = getattr(n, "parent", None)
            if parent is not None and parent not in id_set:
                raise ValueError(
                    f"Node '{n.id}' has parent '{parent}', which does not exist"
                )

        # 4. loads and solar nodes must be leaves (nothing hangs below them)
        leaf_types = {"load", "solar"}
        leaf_ids = {n.id for n in self.nodes if n.type in leaf_types}
        for n in self.nodes:
            parent = getattr(n, "parent", None)
            if parent in leaf_ids:
                raise ValueError(
                    f"Node '{n.id}' is attached to '{parent}', "
                    "but loads and solar nodes cannot have children"
                )
        # 5. the solar nodes in the tree must match the top-level solar block
        solar_nodes = [n for n in self.nodes if n.type == "solar"]
        if self.solar is not None and solar_nodes:
            total = sum(n.capacity_kwp for n in solar_nodes)
            if abs(total - self.solar.capacity_kwp) > 1e-6:
                raise ValueError(
                    f"Solar capacity mismatch: solar nodes total {total:g} kWp "
                    f"but the 'solar' block says {self.solar.capacity_kwp:g} kWp"
                )
        return self


def load_config(path: str | Path) -> BuildingConfig:
    """Read a building JSON file and validate it."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return BuildingConfig.model_validate(data)