"""Tests for the web workspace and its measured hourly summaries."""

import asyncio
import json
from itertools import pairwise

import pandas as pd

from web.server import app
from webapp.diagnostics import hourly_diagnostics
from webapp.server import buildings, workspace_response


def test_hourly_diagnostics_preserve_missing_cells_and_rank_load():
    hourly = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(
                ["2025-01-06 01:00", "2025-01-13 01:00", "2025-01-07 02:00"]
            ),
            "kwh": [2.0, 4.0, 6.0],
        }
    )
    result = hourly_diagnostics(hourly)
    assert result["heatmap"][0][1] == 3
    assert result["heatmap"][1][2] == 6
    assert result["heatmap"][2][0] is None
    assert [p["kw"] for p in result["duration"]] == [6, 4, 2]
    assert result["duration"][-1]["percent"] == 100
    assert result["mean_kw"] == 4
    assert result["load_factor"] == 4 / 6


def test_zero_load_has_no_load_factor():
    hourly = pd.DataFrame({"timestamp": pd.to_datetime(["2025-01-06"]), "kwh": [0.0]})
    assert hourly_diagnostics(hourly)["load_factor"] is None


def request_path(path, query=b""):
    async def run():
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": "GET", "scheme": "http", "path": path, "raw_path": path.encode(),
            "query_string": query, "headers": [], "client": ("test", 123),
            "server": ("test", 80), "root_path": "",
        }
        await app(scope, receive, send)
        status = next(m["status"] for m in messages if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return status, body

    return asyncio.run(run())


def test_workspace_routes_and_legacy_routes():
    status, page = request_path("/")
    assert status == 200 and b"Hourly data" in page
    status, body = request_path("/api/workspace/buildings")
    assert status == 200 and json.loads(body) == buildings()
    assert request_path("/api/health")[0] == 200
    assert request_path("/legacy")[0] == 200
    assert request_path("/insights.js")[0] == 200
    assert request_path("/api/workspace/missing")[0] == 404
    assert request_path("/api/workspace/overview", b"building=unknown")[0] == 400


def test_overview_contains_real_hourly_diagnostics():
    body, _, _ = workspace_response("overview", {"building": buildings()[0]["id"]})
    data = json.loads(body)
    diag = data["diagnostics"]
    assert diag["reading_count"] == data["hours"]
    assert len(diag["heatmap"]) == 7 and all(len(row) == 24 for row in diag["heatmap"])
    assert diag["duration"][0]["kw"] == diag["peak_kw"]
    assert all(a["kw"] >= b["kw"] for a, b in pairwise(diag["duration"]))


def test_legacy_scenarios_omit_unmeasured_existing_solar():
    status, body = request_path("/api/scenarios")
    assert status == 200
    names = {row["name"] for row in json.loads(body)["scenarios"]}
    assert "existing_solar" not in names
    assert "solar_expansion" in names
