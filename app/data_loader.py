"""Where every dashboard page gets its data (stub for task L3).

Today only the "example" source works: it reads the placeholder files in data/
(`*.example.*`), all flagged `assumed`. The other sources are declared but not
ready. When Risbud's adapters (synthetic, BDG2, college) land, only this file
changes; the pages stay the same.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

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
        False,
        False,
        "Waiting for the synthetic adapter (R5)",
    ),
    "bdg2": Source(
        "bdg2",
        "Public data (BDG2)",
        False,
        False,
        "Waiting for the BDG2 adapter (R4, R5)",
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


def building_path(source: str = "example") -> Path:
    """Path of the building config (JSON) for this source."""
    _require(source)
    return DATA_DIR / "building.example.json"


@st.cache_data
def load_bills(source: str = "example") -> pd.DataFrame:
    """Monthly bills table (contract section 2.1)."""
    _require(source)
    return pd.read_csv(DATA_DIR / "bills.example.csv")


@st.cache_data
def load_inventory(source: str = "example") -> pd.DataFrame:
    """Load inventory table (contract section 2.2)."""
    _require(source)
    return pd.read_csv(DATA_DIR / "inventory.example.csv")


@st.cache_data
def load_tariff(source: str = "example") -> dict:
    """Tariff settings (contract section 3.2)."""
    _require(source)
    return yaml.safe_load((DATA_DIR / "tariff.example.yaml").read_text(encoding="utf-8"))
