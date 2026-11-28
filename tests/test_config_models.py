"""Tests for urbansynq.config_models."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from urbansynq.config_models import BuildingConfig, load_config

EXAMPLE = Path(__file__).resolve().parent.parent / "data" / "building.example.json"


def minimal(nodes):
    """A valid config wrapper around a custom list of nodes."""
    return {
        "building": {"name": "t", "location": {"lat": 18.5, "lon": 73.8}},
        "tariff_file": "t.yaml",
        "emissions_factor_kg_per_kwh": 0.82,
        "nodes": nodes,
    }


GRID = {"id": "grid", "type": "utility"}
PANEL = {"id": "p", "type": "panel", "parent": "grid", "rating_kva": 10}


def test_example_file_loads():
    cfg = load_config(EXAMPLE)
    assert len(cfg.nodes) == 16


def test_minimal_config_is_valid():
    BuildingConfig.model_validate(minimal([GRID, PANEL]))


def test_duplicate_ids_rejected():
    with pytest.raises(ValidationError, match="Duplicate"):
        BuildingConfig.model_validate(minimal([GRID, PANEL, PANEL]))


def test_missing_parent_rejected():
    bad = {**PANEL, "parent": "ghost"}
    with pytest.raises(ValidationError, match="does not exist"):
        BuildingConfig.model_validate(minimal([GRID, bad]))


def test_two_utilities_rejected():
    with pytest.raises(ValidationError, match="exactly one"):
        BuildingConfig.model_validate(minimal([GRID, {"id": "g2", "type": "utility"}]))


def test_negative_rating_rejected():
    bad = {**PANEL, "rating_kva": -5}
    with pytest.raises(ValidationError):
        BuildingConfig.model_validate(minimal([GRID, bad]))


def test_typo_field_rejected():
    bad = {"id": "p", "type": "panel", "parent": "grid", "rating_kv": 10}
    with pytest.raises(ValidationError):
        BuildingConfig.model_validate(minimal([GRID, bad]))


def test_load_cannot_have_children():
    load = {"id": "l", "type": "load", "parent": "p", "load_type": "lighting",
            "count": 1, "rating_w": 10, "hours_per_day": 1, "days_per_week": 1}
    child = {"id": "c", "type": "panel", "parent": "l", "rating_kva": 5}
    with pytest.raises(ValidationError, match="cannot have children"):
        BuildingConfig.model_validate(minimal([GRID, PANEL, load, child]))