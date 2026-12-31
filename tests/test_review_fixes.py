import pytest
from starlette.testclient import TestClient

from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings
from web.server import app


def test_inventory_ignores_own_consumption():
    src = BDG2Source(list_buildings(split="test")[0], split="test")
    before = src.get_inventory()
    src._meta["mean_kwh"] *= 2
    assert src.get_inventory().equals(before)


def test_no_existing_solar_saving_without_generation():
    names = [s["name"] for s in TestClient(app).get("/api/scenarios").json()["scenarios"]]
    assert "existing_solar" not in names


@pytest.mark.parametrize("query", ["extra_kwp=abc", "target_pf=2", "extra_kwp=nan"])
def test_bad_input_is_rejected(query):
    assert TestClient(app).get(f"/api/scenarios?{query}").status_code == 400
