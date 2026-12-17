"""Tests for app/data_loader.py (task L3)."""

import pytest

from app import data_loader
from urbansynq.tariff_models import Tariff


def test_example_bills_load_and_validate():
    bills = data_loader.load_bills("example")
    assert len(bills) == 12
    assert {"month", "kwh_import", "total_bill", "source"} <= set(bills.columns)


def test_example_inventory_loads_and_validates():
    inventory = data_loader.load_inventory("example")
    assert len(inventory) > 0
    assert set(inventory["load_type"]) <= {"lighting", "fans", "ac", "computers", "lab", "other"}


def test_example_tariff_is_a_validated_model():
    tariff = data_loader.load_tariff("example")
    assert isinstance(tariff, Tariff)
    assert tariff.assumed is True


def test_building_path_exists():
    assert data_loader.building_path("example").is_file()


@pytest.mark.parametrize("source", ["example", "synthetic", "bdg2"])
def test_ready_sources_load_and_validate(source):
    bills = data_loader.load_bills(source)
    inventory = data_loader.load_inventory(source)
    assert len(bills) == 12
    assert len(inventory) > 0


def test_sources_that_are_not_ready_say_so():
    with pytest.raises(data_loader.SourceNotReady):
        data_loader.load_bills("college")


def test_unknown_source_is_an_error():
    with pytest.raises(KeyError):
        data_loader.building_path("nonsense")
