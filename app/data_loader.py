"""Where every dashboard page gets its data (task L3)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

from urbansynq.config_models import BuildingConfig, load_config
from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings
from urbansynq.data_sources.synthetic import SyntheticSource
from urbansynq.schemas import validate_bills, validate_inventory
from urbansynq.tariff_models import Tariff
from urbansynq.tariff_models import load_tariff as _load_tariff

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    available: bool
    is_real: bool  # False for synthetic, public or placeholder data
    note: str


SOURCES: dict[str, Source] = {
    "example": Source(
        "example",
        "Example data (assumed placeholders)",
        True,
        False,
        "Files named *.example.* in data/",
    ),
    "synthetic": Source(
        "synthetic",
        "Synthetic data (known parameters)",
        True,
        False,
        "Generated via urbansynq.data_sources.synthetic",
    ),
    "bdg2": Source(
        "bdg2",
        "Public data (BDG2 Education)",
        True,
        True,
        "Processed BDG2 Education slice in data/bdg2_processed/",
    ),
    "college": Source(
        "college",
        "College data",
        False,
        True,
        "College data arrives from 21 Dec (R9)",
    ),
}


class SourceNotReady(RuntimeError):
    """Raised when a page asks for a source whose adapter does not exist yet."""


def _require(source: str) -> Source:
    if source not in SOURCES:
        raise KeyError(f"Unknown data source: {source!r}")
    info = SOURCES[source]
    if not info.available:
        raise SourceNotReady(f"{info.label} is not ready: {info.note}")
    return info


def list_bdg2_buildings() -> list[str]:
    """Return available BDG2 building IDs."""
    return list_buildings()


def building_path(source: str = "example") -> Path:
    """Path of the building config (JSON) for this source."""
    _require(source)
    if source == "bdg2":
        rep = DATA_DIR / "building.representative_layout.json"
        if rep.is_file():
            return rep
    return DATA_DIR / "building.example.json"


def tariff_path(source: str = "example") -> Path:
    """Path of the tariff file (YAML) for this source."""
    _require(source)
    return DATA_DIR / "tariff.example.yaml"


@st.cache_data
def load_bills(source: str = "example", building_id: str | None = None) -> pd.DataFrame:
    """Monthly bills table, validated against contract section 2.1."""
    _require(source)
    if source == "synthetic":
        return validate_bills(SyntheticSource().get_bills())
    if source == "bdg2":
        return BDG2Source(building_id=building_id).get_bills()
    return validate_bills(pd.read_csv(DATA_DIR / "bills.example.csv"))


@st.cache_data
def load_inventory(source: str = "example", building_id: str | None = None) -> pd.DataFrame:
    """Load inventory table, validated against contract section 2.2."""
    _require(source)
    if source == "synthetic":
        return validate_inventory(SyntheticSource().get_inventory())
    if source == "bdg2":
        return BDG2Source(building_id=building_id).get_inventory()
    return validate_inventory(pd.read_csv(DATA_DIR / "inventory.example.csv"))


@st.cache_data
def load_tariff(source: str = "example") -> Tariff:
    """Tariff settings, validated against contract section 3.2."""
    return _load_tariff(tariff_path(source))


def load_building_config(source: str = "example", building_id: str | None = None) -> BuildingConfig:
    """Load validated BuildingConfig for the given source."""
    _require(source)
    if source == "bdg2":
        return BDG2Source(building_id=building_id).get_building()
    return load_config(building_path(source))


@st.cache_data
def load_hourly(source: str = "example", building_id: str | None = None) -> pd.DataFrame | None:
    """Hourly load table (timestamp, kwh) when available for the source."""
    _require(source)
    if source == "synthetic":
        return SyntheticSource().get_hourly_load()
    if source == "bdg2":
        return BDG2Source(building_id=building_id).get_hourly_load()
    return None
