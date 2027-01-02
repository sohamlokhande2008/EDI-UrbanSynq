from starlette.testclient import TestClient

from urbansynq.forecast import forecast
from web.server import app


def test_month_total_tracks_bill_level():
    low = forecast({"2026-12": 1000}, "2027-01")
    high = forecast({"2026-12": 2000}, "2027-01")
    assert len(low["daily"]) == 31
    assert abs(high["total_kwh"] - 2 * low["total_kwh"]) < 1


def test_api_and_page():
    client = TestClient(app)
    ok = client.post(
        "/api/forecast", json={"bills": [{"month": "2026-12", "kwh": 5000}], "month": "2027-01"}
    )
    assert ok.status_code == 200
    assert client.post("/api/forecast", json={"bills": [], "month": "2027-01"}).status_code == 400
    assert client.get("/studio").status_code == 200
