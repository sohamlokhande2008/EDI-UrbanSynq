"""BDG2 (Building Data Genome Project 2) data-source adapter.

Reads the compact Parquet slice in data/bdg2_processed/ produced by
scripts/prepare_bdg2.py (with separate train/test splits when present)
and adapts it to UrbanSynq's DataSource contract.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from urbansynq.bill import compute_bill
from urbansynq.calibrate import CalibrationResult, calibrate
from urbansynq.config_models import BuildingConfig, BuildingInfo, load_config
from urbansynq.schemas import validate_bills, validate_inventory
from urbansynq.tariff_models import Tariff, load_tariff

_ROOT = Path(__file__).resolve().parents[2]
_DATA_DIR = _ROOT / "data"
_BDG2_DIR = _DATA_DIR / "bdg2_processed"

HOURLY_FILE = "bdg2_education_hourly.parquet"
METADATA_FILE = "bdg2_education_metadata.parquet"
TRAIN_HOURLY_FILE = "bdg2_train_hourly.parquet"
TRAIN_METADATA_FILE = "bdg2_train_metadata.parquet"
TEST_HOURLY_FILE = "bdg2_test_hourly.parquet"
TEST_METADATA_FILE = "bdg2_test_metadata.parquet"

DEFAULT_ASSUMED_PF = 0.92


def _meta_and_hourly_paths(folder: Path, split: str | None) -> tuple[Path, Path]:
    if split == "train" and (folder / TRAIN_METADATA_FILE).is_file():
        return folder / TRAIN_METADATA_FILE, folder / TRAIN_HOURLY_FILE
    if split == "test" and (folder / TEST_METADATA_FILE).is_file():
        return folder / TEST_METADATA_FILE, folder / TEST_HOURLY_FILE
    return folder / METADATA_FILE, folder / HOURLY_FILE


def load_metadata(bdg2_dir: Path | None = None, split: str | None = None) -> pd.DataFrame:
    """Load BDG2 metadata table, optionally filtered to 'train' or 'test'."""
    if split not in (None, "train", "test"):
        raise ValueError("split must be None, 'train', or 'test'")
    folder = bdg2_dir or _BDG2_DIR
    meta_path, _ = _meta_and_hourly_paths(folder, split)
    if not meta_path.is_file():
        raise FileNotFoundError(
            f"BDG2 metadata not found at {meta_path}. Run scripts/prepare_bdg2.py first."
        )
    meta = pd.read_parquet(meta_path)
    if split is not None and "split" in meta.columns:
        meta = meta.loc[meta["split"] == split].reset_index(drop=True)
    return meta


def list_buildings(bdg2_dir: Path | None = None, split: str | None = None) -> list[str]:
    """Return available BDG2 building IDs from the processed metadata Parquet."""
    meta = load_metadata(bdg2_dir=bdg2_dir, split=split)
    return meta["building_id"].astype(str).tolist()


class BDG2Source:
    """DataSource adapter for a single BDG2 building."""

    name: str = "bdg2"
    is_real: bool = True  # public real-building meter data (used to validate the method)

    def __init__(
        self,
        building_id: str | None = None,
        bdg2_dir: Path | None = None,
        split: str | None = None,
    ) -> None:
        self._dir = bdg2_dir or _BDG2_DIR
        meta_path, hourly_path = _meta_and_hourly_paths(self._dir, split)
        if not hourly_path.is_file() or not meta_path.is_file():
            raise FileNotFoundError(
                f"Processed BDG2 files missing in {self._dir}. "
                "Run scripts/prepare_bdg2.py first."
            )

        meta_df = load_metadata(bdg2_dir=self._dir, split=split)
        available = meta_df["building_id"].astype(str).tolist()
        if not available:
            raise ValueError(f"BDG2 metadata contains no buildings for split={split!r}.")

        self.building_id = building_id or available[0]
        if self.building_id not in available:
            raise ValueError(
                f"Unknown BDG2 building_id {self.building_id!r}. Available: {available}"
            )

        self._meta = meta_df.loc[meta_df["building_id"] == self.building_id].iloc[0].to_dict()
        self.split: str = str(self._meta.get("split", split or "train"))
        hourly_all = pd.read_parquet(hourly_path)
        sub = hourly_all.loc[hourly_all["building_id"] == self.building_id, ["timestamp", "kwh"]]
        sub = sub.copy()
        sub["timestamp"] = pd.to_datetime(sub["timestamp"])
        self._hourly = sub.sort_values("timestamp").reset_index(drop=True)

    @property
    def metadata(self) -> dict:
        return dict(self._meta)

    def get_hourly_load(self) -> pd.DataFrame:
        return self._hourly.copy()

    def get_tariff(self) -> Tariff:
        return load_tariff(_DATA_DIR / "tariff.example.yaml")

    def get_building(self) -> BuildingConfig:
        layout_path = _DATA_DIR / "building.representative_layout.json"
        if not layout_path.is_file():
            layout_path = _DATA_DIR / "building.example.json"
        cfg = load_config(layout_path)
        sqm = self._meta.get("sqm")
        floor_area = float(sqm) if pd.notna(sqm) and float(sqm) > 0 else cfg.building.floor_area_m2
        updated_info = BuildingInfo(
            name=f"BDG2: {self.building_id}",
            floor_area_m2=floor_area,
            location=cfg.building.location,
        )
        return cfg.model_copy(update={"building": updated_info})

    def get_inventory(self) -> pd.DataFrame:
        """Return representative inventory scaled by floor area (assumed).

        The load per m2 comes from training buildings only, so this building's own
        consumption is never used.
        """
        inv = pd.read_csv(_DATA_DIR / "inventory.example.csv").copy()
        train = load_metadata(bdg2_dir=self._dir, split="train")
        intensity = float((train["mean_kwh"] / train["sqm"]).median())
        mean_kw = intensity * float(self._meta["sqm"])
        # Base example inventory is ~45-50 kW connected; scale count proportionally.
        scale = max(0.25, mean_kw / 35.0)
        inv["count"] = (inv["count"] * scale).round().astype(int).clip(lower=1)
        inv["notes"] = f"BDG2 representative inventory (assumed, scaled for {self.building_id})"
        return validate_inventory(inv)

    def get_bills(self) -> pd.DataFrame:
        """Aggregate hourly kWh into monthly bills using the example tariff."""
        tariff = self.get_tariff()
        df = self._hourly.copy()
        df["month"] = df["timestamp"].dt.strftime("%Y-%m")
        monthly = (
            df.groupby("month", sort=True)
            .agg(kwh_import=("kwh", "sum"), peak_kw=("kwh", "max"))
            .reset_index()
        )

        rows = []
        for row in monthly.itertuples():
            kwh = round(float(row.kwh_import), 2)
            max_demand_kva = round(float(row.peak_kw) / DEFAULT_ASSUMED_PF, 2)
            breakdown = compute_bill(kwh, max_demand_kva, DEFAULT_ASSUMED_PF, tariff)
            rows.append(
                {
                    "month": row.month,
                    "kwh_import": kwh,
                    "kwh_export": 0.0,
                    "solar_generation_kwh": 0.0,
                    "max_demand_kva": max_demand_kva,
                    "power_factor": DEFAULT_ASSUMED_PF,
                    "energy_charge": breakdown.energy_charge,
                    "demand_charge": breakdown.demand_charge,
                    "fixed_charge": breakdown.fixed_charge,
                    "other_charges": breakdown.pf_adjustment,
                    "total_bill": breakdown.total,
                    "source": "real",
                }
            )
        return validate_bills(pd.DataFrame(rows))

    def calibrate_model(self, mode: str = "ac_vs_rest") -> CalibrationResult:
        """Fit the UrbanSynq calibration model to this BDG2 building's monthly data."""
        return calibrate(self.get_inventory(), self.get_bills(), self.get_tariff(), mode=mode)


def get_source(building_id: str | None = None, split: str | None = None) -> BDG2Source:
    """Factory function returning a configured BDG2Source."""
    return BDG2Source(building_id=building_id, split=split)
