"""Standalone Starlette web server for the sleek UrbanSynq 3D SPA."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pvlib  # noqa: E402
from starlette.applications import Starlette  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import FileResponse, JSONResponse, Response  # noqa: E402
from starlette.routing import Mount, Route  # noqa: E402
from starlette.staticfiles import StaticFiles  # noqa: E402

from app.components.circuit_view import build_diagram_data  # noqa: E402
from urbansynq import payback, scenarios  # noqa: E402
from urbansynq.benchmark import run_bdg2_benchmark  # noqa: E402
from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings, load_metadata  # noqa: E402
from urbansynq.layout import load_building, rollup_loads  # noqa: E402
from urbansynq.solar import solar_hourly  # noqa: E402
from webapp.server import STATIC as WORKSPACE_STATIC  # noqa: E402
from webapp.server import workspace_response  # noqa: E402

STATIC_DIR = Path(__file__).with_name("static")
THREE_JS_PATH = ROOT / "app" / "components" / "vendor" / "three.min.js"
LAYOUT_PATH = ROOT / "data" / "building.representative_layout.json"
if not LAYOUT_PATH.is_file():
    LAYOUT_PATH = ROOT / "data" / "building.example.json"

_BENCH_CACHE: dict[str, dict] = {}
_WEATHER_CACHE: dict[tuple[float, float], pd.DataFrame] = {}


def _get_weather_offline(lat: float, lon: float) -> pd.DataFrame:
    key = (round(lat, 2), round(lon, 2))
    if key not in _WEATHER_CACHE:
        times = pd.date_range("2025-01-01", "2026-01-01", freq="h", inclusive="left", tz="UTC")
        cs = pvlib.location.Location(lat, lon).get_clearsky(times)
        cs["temp_air"] = 28.0
        cs["wind_speed"] = 2.0
        _WEATHER_CACHE[key] = cs
    return _WEATHER_CACHE[key]


def _serialize_benchmark(mode: str) -> dict:
    if mode not in ("ac_vs_rest", "global", "load_type"):
        mode = "ac_vs_rest"
    if mode in _BENCH_CACHE:
        return _BENCH_CACHE[mode]

    bench = run_bdg2_benchmark(mode=mode)
    buildings = []
    for rec in (*bench.train_results, *bench.test_results):
        annual_kwh = float(rec.measured.sum()) * (12.0 / max(1, rec.n_months))
        eui = annual_kwh / rec.sqm if rec.sqm > 0 else 0.0
        buildings.append(
            {
                "building_id": rec.building_id,
                "split": rec.split,
                "usage": rec.usage,
                "sqm": round(rec.sqm, 0),
                "n_months": rec.n_months,
                "nmbe": round(rec.nmbe, 2),
                "cv_rmse": round(rec.cv_rmse, 2),
                "mae_kwh": round(rec.mae_kwh, 0),
                "r2": round(rec.r2, 3),
                "passes_ashrae": rec.passes_ashrae,
                "eui": round(eui, 1),
                "months": list(rec.measured.index),
                "measured": [round(float(v), 1) for v in rec.measured.values],
                "predicted": [round(float(v), 1) for v in rec.predicted.values],
            }
        )

    payload = {
        "mode": mode,
        "learned_scales": bench.learned_scales,
        "train_agg": {k: round(v, 3) for k, v in bench.aggregate_metrics("train").items()},
        "test_agg": {k: round(v, 3) for k, v in bench.aggregate_metrics("test").items()},
        "buildings": buildings,
    }
    _BENCH_CACHE[mode] = payload
    return payload


async def index(request: Request) -> Response:
    return FileResponse(STATIC_DIR / "index.html")


async def three_js(request: Request) -> Response:
    return FileResponse(THREE_JS_PATH, media_type="application/javascript")


async def api_overview(request: Request) -> JSONResponse:
    meta_train = load_metadata(split="train").to_dict(orient="records")
    meta_test = load_metadata(split="test").to_dict(orient="records")
    G = load_building(LAYOUT_PATH)
    rollup = rollup_loads(G)
    topology = build_diagram_data(G, rollup)
    bench = _serialize_benchmark("ac_vs_rest")
    return JSONResponse(
        {
            "train_meta": meta_train,
            "test_meta": meta_test,
            "all_buildings": list_buildings(),
            "topology": topology,
            "train_agg": bench["train_agg"],
            "test_agg": bench["test_agg"],
            "learned_scales": bench["learned_scales"],
        }
    )


async def api_benchmark(request: Request) -> JSONResponse:
    mode = request.query_params.get("mode", "ac_vs_rest")
    return JSONResponse(_serialize_benchmark(mode))


async def api_building(request: Request) -> JSONResponse:
    bid = request.query_params.get("id")
    all_ids = list_buildings()
    if not bid or bid not in all_ids:
        bid = all_ids[0]
    src = BDG2Source(building_id=bid)
    bills = src.get_bills()
    hourly = src.get_hourly_load()
    cal = src.calibrate_model(mode="ac_vs_rest")

    hdf = hourly.copy()
    hdf["hour"] = hdf["timestamp"].dt.hour
    hdf["dow"] = hdf["timestamp"].dt.day_of_week
    pivot = hdf.groupby(["dow", "hour"])["kwh"].mean().unstack("hour").reindex(range(7)).fillna(0)
    heatmap = [[round(float(v), 2) for v in row] for row in pivot.values]

    sorted_kw = hdf["kwh"].sort_values(ascending=False).to_numpy()
    idx = np.linspace(0, len(sorted_kw) - 1, min(160, len(sorted_kw))).astype(int)
    ldc = [{"hour": int(i), "kw": round(float(sorted_kw[i]), 2)} for i in idx]

    # Typical 24-hour mean profile for 3D sun scrubber
    hourly_24 = [round(float(v), 2) for v in hdf.groupby("hour")["kwh"].mean().reindex(range(24))]

    return JSONResponse(
        {
            "building_id": bid,
            "split": src.split,
            "metadata": src.metadata,
            "months": bills["month"].tolist(),
            "kwh_import": [round(float(v), 1) for v in bills["kwh_import"].tolist()],
            "total_bill": [round(float(v), 1) for v in bills["total_bill"].tolist()],
            "measured": [round(float(v), 1) for v in cal.measured_monthly.values],
            "simulated": [round(float(v), 1) for v in cal.simulated_monthly.values],
            "nmbe": round(float(cal.nmbe), 2),
            "cv_rmse": round(float(cal.cv_rmse), 2),
            "passes_ashrae": bool(cal.passes_ashrae_monthly),
            "scale_factors": {k: round(float(v), 3) for k, v in cal.scale_factors.items()},
            "heatmap": heatmap,
            "ldc": ldc,
            "hourly_24": hourly_24,
        }
    )


async def api_scenarios(request: Request) -> JSONResponse:
    qp = request.query_params
    all_ids = list_buildings()
    bid = qp.get("id")
    if not bid or bid not in all_ids:
        bid = all_ids[0]
    shift_kwh = float(qp.get("shift_kwh", 500))
    extra_kwp = float(qp.get("extra_kwp", 15))
    target_pf = float(qp.get("target_pf", 0.98))
    demand_pct = float(qp.get("demand_pct", 10))

    src = BDG2Source(building_id=bid)
    bills = src.get_bills()
    building = src.get_building()
    tariff = src.get_tariff()
    loc = building.building.location
    weather = _get_weather_offline(loc.lat, loc.lon)

    solar_cfg = building.solar
    ex_h = (
        solar_hourly(
            solar_cfg.capacity_kwp,
            loc.lat,
            loc.lon,
            solar_cfg.tilt_deg,
            solar_cfg.azimuth_deg,
            weather=weather,
        )
        if solar_cfg is not None
        else None
    )
    add_h = (
        solar_hourly(
            max(0.5, extra_kwp),
            loc.lat,
            loc.lon,
            solar_cfg.tilt_deg,
            solar_cfg.azimuth_deg,
            weather=weather,
        )
        if solar_cfg is not None
        else None
    )

    results = [
        scenarios.apply_self_consumption(bills, building, tariff),
        scenarios.apply_load_shift(bills, building, tariff, shift_kwh_per_month=shift_kwh),
        scenarios.apply_solar_expansion(
            bills,
            building,
            tariff,
            extra_kwp=extra_kwp,
            cost_per_kwp=45000.0,
            hourly=add_h,
        ),
        scenarios.apply_pf_correction(
            bills,
            building,
            tariff,
            target_pf=target_pf,
            cost_per_kvar=1200.0,
        ),
        scenarios.apply_demand_reduction(
            bills,
            building,
            tariff,
            percent=demand_pct,
            cost=50000.0,
        ),
    ]

    if bills["solar_generation_kwh"].sum() > 0:
        results.insert(0, scenarios.apply_existing_solar(bills, building, tariff, hourly=ex_h))

    items = []
    for r in results:
        pb = payback.payback_years(r.cost, r.annual_saving) if r.cost else None
        items.append(
            {
                "name": r.name,
                "annual_saving": round(float(r.annual_saving), 0),
                "co2_saved_kg": round(float(r.co2_saved_kg), 0),
                "new_max_demand_kva": round(float(r.new_max_demand_kva), 1),
                "cost": round(float(r.cost), 0) if r.cost is not None else None,
                "payback_years": round(float(pb), 2) if pb is not None else None,
                "label": r.label,
            }
        )
    return JSONResponse({"building_id": bid, "scenarios": items})


async def download_split(request: Request) -> Response:
    split = request.path_params["split"]
    if split not in ("train", "test"):
        return JSONResponse({"error": "invalid split"}, status_code=400)
    df = load_metadata(split=split)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="bdg2_{split}_metadata.csv"'},
    )


async def api_health(request: Request) -> Response:
    return Response(json.dumps({"ok": True}), media_type="application/json")


async def workspace_index(request: Request) -> Response:
    return FileResponse(WORKSPACE_STATIC / "index.html")


async def workspace_api(request: Request) -> Response:
    """Serve the redesigned workspace while retaining the existing API routes."""
    try:
        result = await run_in_threadpool(
            workspace_response, request.path_params["operation"], dict(request.query_params)
        )
        if result is None:
            return JSONResponse({"error": "Unknown workspace operation."}, status_code=404)
        body, mime, filename = result
        headers = {"Content-Type": mime}
        if filename:
            headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return Response(body, headers=headers)
    except (ValueError, KeyError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception:
        logging.getLogger(__name__).exception("Workspace request failed")
        return JSONResponse({"error": "Unable to load model data."}, status_code=500)


routes = [
    Route("/", workspace_index),
    Route("/legacy", index),
    Route("/api/workspace/{operation}", workspace_api),
    Route("/vendor/three.min.js", three_js),
    Route("/api/health", api_health),
    Route("/api/overview", api_overview),
    Route("/api/benchmark", api_benchmark),
    Route("/api/building", api_building),
    Route("/api/scenarios", api_scenarios),
    Route("/api/download/{split}.csv", download_split),
    Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
    Mount("/", StaticFiles(directory=str(WORKSPACE_STATIC), html=True), name="workspace"),
]

app = Starlette(debug=False, routes=routes)


