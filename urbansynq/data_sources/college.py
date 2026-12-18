"""Adapter for locally held college data.

Private input files live under data/college/ and are intentionally excluded
from version control. The adapter never fabricates missing measurements.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from urbansynq.config_models import BuildingConfig, load_config
from urbansynq.schemas import validate_bills, validate_inventory
from urbansynq.tariff_models import Tariff, load_tariff


_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DATA_DIR = _ROOT / "data" / "college"


class CollegeDataMissing(FileNotFoundError):
    """Raised when a required private college data file is unavailable."""


class CollegeSource:
    """Data source for private college files stored outside the public repo."""

    name = "college"
    is_real = True

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self._dir = Path(data_dir) if data_dir is not None else _DEFAULT_DATA_DIR

    def _required_path(self, filename: str) -> Path:
        path = self._dir / filename
        if not path.is_file():
            raise CollegeDataMissing(
                f"Required college data file is missing: {path}. "
                "Place the approved private file in data/college/."
            )
        return path

    def get_bills(self) -> pd.DataFrame:
        """Load and validate the required monthly bills CSV."""
        return validate_bills(pd.read_csv(self._required_path("bills.csv")))

    def get_inventory(self) -> pd.DataFrame:
        """Load and validate the required equipment inventory CSV."""
        return validate_inventory(pd.read_csv(self._required_path("inventory.csv")))

    def get_hourly_load(self) -> pd.DataFrame | None:
        """Load optional hourly meter data; return None when it is not supplied."""
        path = self._dir / "hourly.csv"
        if not path.is_file():
            return None
        frame = pd.read_csv(path, parse_dates=["timestamp"])
        frame["timestamp"] = pd.to_datetime(frame["timestamp"])
        return frame

    def get_building(self) -> BuildingConfig:
        """Load the private building configuration."""
        return load_config(self._required_path("building.json"))

    def get_tariff(self) -> Tariff:
        """Load the college tariff configuration."""
        return load_tariff(self._required_path("tariff.yaml"))
