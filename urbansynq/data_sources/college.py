"""College data-source adapter (reads private files in data/college/)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from urbansynq.config_models import BuildingConfig, load_config
from urbansynq.schemas import validate_bills, validate_inventory
from urbansynq.tariff_models import Tariff, load_tariff

_ROOT = Path(__file__).resolve().parents[2]
_COLLEGE_DIR = _ROOT / "data" / "college"


class CollegeDataMissing(FileNotFoundError):
    """Raised when private college data files have not been placed in data/college/."""


class CollegeSource:
    """DataSource adapter for the college's measured bills, inventory, and layout."""

    name: str = "college"
    is_real: bool = True

    def __init__(self, data_dir: Path | None = None) -> None:
        self._dir = data_dir or _COLLEGE_DIR

    def _require_file(self, filename: str) -> Path:
        path = self._dir / filename
        if not path.is_file():
            raise CollegeDataMissing(
                f"College file {filename!r} not found in {self._dir}. "
                "See data/college/README.md for expected files."
            )
        return path

    def get_bills(self) -> pd.DataFrame:
        return validate_bills(pd.read_csv(self._require_file("bills.csv")))

    def get_inventory(self) -> pd.DataFrame:
        return validate_inventory(pd.read_csv(self._require_file("inventory.csv")))

    def get_hourly_load(self) -> pd.DataFrame | None:
        hourly = self._dir / "hourly_load.csv"
        if not hourly.is_file():
            return None
        df = pd.read_csv(hourly)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df

    def get_building(self) -> BuildingConfig:
        return load_config(self._require_file("building.json"))

    def get_tariff(self) -> Tariff:
        return load_tariff(self._require_file("tariff.yaml"))


def get_source(data_dir: Path | None = None) -> CollegeSource:
    """Factory function returning a configured CollegeSource."""
    return CollegeSource(data_dir=data_dir)
