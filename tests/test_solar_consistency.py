"""Contract v1: solar node capacity must match the top-level solar block."""

import pytest
from pydantic import ValidationError

from urbansynq.config_models import BuildingConfig


def config(node_kwp, block_kwp):
    return {
        "building": {"name": "t", "location": {"lat": 18.5, "lon": 73.8}},
        "tariff_file": "t.yaml",
        "emissions_factor_kg_per_kwh": 0.82,
        "solar": {"capacity_kwp": block_kwp, "tilt_deg": 18, "azimuth_deg": 180},
        "nodes": [
            {"id": "grid", "type": "utility"},
            {"id": "main", "type": "panel", "parent": "grid", "rating_kva": 100},
            {"id": "pv", "type": "solar", "parent": "main", "capacity_kwp": node_kwp},
        ],
    }


def test_matching_capacities_are_accepted():
    BuildingConfig.model_validate(config(50, 50))


def test_mismatched_capacities_are_rejected():
    with pytest.raises(ValidationError, match="Solar capacity mismatch"):
        BuildingConfig.model_validate(config(50, 40))
