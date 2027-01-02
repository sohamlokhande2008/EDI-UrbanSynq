"""Standalone Starlette web server for the sleek UrbanSynq 3D SPA."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pvlib  # noqa: E402
from starlette.applications import Starlette  # noqa: E402
from starlette.exceptions import HTTPException  # noqa: E402
from starlette.middleware import Middleware  # noqa: E402
from starlette.middleware.gzip import GZipMiddleware  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import FileResponse, JSONResponse, Response  # noqa: E402
from starlette.routing import Mount, Route  # noqa: E402
from starlette.staticfiles import StaticFiles  # noqa: E402

from app.components.circuit_view import build_diagram_data  # noqa: E402
from urbansynq import forecast, payback, scenarios  # noqa: E402
from urbansynq.benchmark import _evaluate_source, _predict_with_scales, _r2_score  # noqa: E402
from urbansynq.calibrate import calibrate, measured_consumption  # noqa: E402
from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings, load_metadata  # noqa: E402
from urbansynq.layout import load_building, rollup_loads  # noqa: E402
from urbansynq.metrics import check_ashrae, cv_rmse, nmbe  # noqa: E402
from urbansynq.solar import solar_hourly  # noqa: E402

STATIC_DIR = Path(__file__).with_name("static")
THREE_JS_PATH = ROOT / "app" / "components" / "vendor" / "three.min.js"
LAYOUT_PATH = ROOT / "data" / "building.representative_layout.json"
if not LAYOUT_PATH.is_file():
    LAYOUT_PATH = ROOT / "data" / "building.example.json"

_BENCH_CACHE: dict[tuple[str, str, int], dict] = {}
_WEATHER_CACHE: dict[tuple[float, float], pd.DataFrame] = {}
_BUILDING_CACHE: dict[str, dict] = {}
_SOURCE_CACHE: dict[str, BDG2Source] = {}
_OVERVIEW_CACHE: dict | None = None


def _get_source_cached(bid: str) -> BDG2Source:
    if bid not in _SOURCE_CACHE:
        _SOURCE_CACHE[bid] = BDG2Source(building_id=bid)
    return _SOURCE_CACHE[bid]


def _get_weather_offline(lat: float, lon: float) -> pd.DataFrame:
    key = (round(lat, 2), round(lon, 2))
    if key not in _WEATHER_CACHE:
        times = pd.date_range("2025-01-01", "2026-01-01", freq="h", inclusive="left", tz="UTC")
        cs = pvlib.location.Location(lat, lon).get_clearsky(times)
        cs["temp_air"] = 28.0
        cs["wind_speed"] = 2.0
        _WEATHER_CACHE[key] = cs
    return _WEATHER_CACHE[key]


def _extra_error_metrics(m_arr: np.ndarray, p_arr: np.ndarray) -> dict[str, float]:
    diff = m_arr - p_arr
    rmse = float(np.sqrt(np.mean(diff**2)))
    mae = float(np.mean(np.abs(diff)))
    safe_m = np.where(np.abs(m_arr) < 1e-6, np.nan, m_arr)
    mape = float(np.nanmean(np.abs(diff / safe_m)) * 100.0)
    max_err = float(np.max(np.abs(diff)))
    return {
        "rmse_kwh": round(rmse, 1),
        "mae_kwh": round(mae, 1),
        "mape_pct": round(0.0 if np.isnan(mape) else mape, 2),
        "max_err_kwh": round(max_err, 1),
    }


def _agg_metrics(records: list[dict]) -> dict[str, float]:
    if not records:
        return {
            "nmbe": 0.0,
            "nmbe_signed": 0.0,
            "cv_rmse": 0.0,
            "rmse_kwh": 0.0,
            "mae_kwh": 0.0,
            "mape_pct": 0.0,
            "r2": 0.0,
            "pass_rate": 0.0,
            "count": 0.0,
        }
    return {
        "nmbe": round(float(np.mean([abs(r["nmbe"]) for r in records])), 2),
        "nmbe_signed": round(float(np.mean([r["nmbe"] for r in records])), 2),
        "cv_rmse": round(float(np.mean([r["cv_rmse"] for r in records])), 2),
        "rmse_kwh": round(float(np.mean([r["rmse_kwh"] for r in records])), 1),
        "mae_kwh": round(float(np.mean([r["mae_kwh"] for r in records])), 1),
        "mape_pct": round(float(np.mean([r["mape_pct"] for r in records])), 2),
        "r2": round(float(np.mean([r["r2"] for r in records])), 3),
        "pass_rate": round(
            float(np.mean([100.0 if r["passes_ashrae"] else 0.0 for r in records])),
            1,
        ),
        "count": float(len(records)),
    }


def _build_record(
    building_id: str,
    split: str,
    usage: str,
    sqm: float,
    months: list[str],
    measured: pd.Series,
    predicted: pd.Series,
    own_params: dict[str, float] | None = None,
) -> dict:
    m_arr = measured.to_numpy(dtype=float)
    p_arr = predicted.to_numpy(dtype=float)
    p_deg = 1 if len(m_arr) > 1 else 0
    n_val = float(nmbe(m_arr, p_arr, p=p_deg))
    c_val = float(cv_rmse(m_arr, p_arr, p=p_deg))
    r2_val = _r2_score(m_arr, p_arr)
    passed = check_ashrae(n_val, c_val, "monthly")["passes"]
    errs = _extra_error_metrics(m_arr, p_arr)
    annual_kwh = float(m_arr.sum()) * (12.0 / max(1, len(months)))
    eui = annual_kwh / sqm if sqm > 0 else 0.0
    residuals_pct = [
        round(float((m - p) / m * 100.0), 2) if abs(m) > 1e-6 else 0.0
        for m, p in zip(m_arr, p_arr, strict=True)
    ]
    return {
        "building_id": building_id,
        "split": split,
        "usage": usage,
        "sqm": round(sqm, 0),
        "n_months": len(months),
        "nmbe": round(n_val, 2),
        "cv_rmse": round(c_val, 2),
        "r2": round(r2_val, 3),
        "passes_ashrae": passed,
        "eui": round(eui, 1),
        "months": months,
        "measured": [round(float(v), 1) for v in m_arr],
        "predicted": [round(float(v), 1) for v in p_arr],
        "residuals_pct": residuals_pct,
        "own_params": own_params or {},
        **errs,
    }


def _compute_param_stats(per_building: list[dict]) -> tuple[dict[str, float], list[dict]]:
    all_keys = sorted({k for item in per_building for k in item["params"]})
    learned: dict[str, float] = {}
    stats: list[dict] = []
    for k in all_keys:
        vals = [float(item["params"][k]) for item in per_building if k in item["params"]]
        mean_v = float(np.mean(vals))
        std_v = float(np.std(vals))
        learned[k] = round(mean_v, 4)
        stats.append(
            {
                "param": k,
                "mean": round(mean_v, 4),
                "std": round(std_v, 4),
                "min": round(float(np.min(vals)), 4),
                "max": round(float(np.max(vals)), 4),
                "cv_pct": round((std_v / abs(mean_v) * 100.0) if abs(mean_v) > 1e-9 else 0.0, 2),
            }
        )
    return learned, stats


def _serialize_benchmark(
    mode: str = "ac_vs_rest",
    holdout: str = "spatial",
    train_months: int = 8,
) -> dict:
    if mode not in ("ac_vs_rest", "global", "load_type"):
        mode = "ac_vs_rest"
    if holdout not in ("spatial", "temporal"):
        holdout = "spatial"
    train_months = max(4, min(10, int(train_months)))
    cache_key = (mode, holdout, train_months if holdout == "temporal" else 0)
    if cache_key in _BENCH_CACHE:
        return _BENCH_CACHE[cache_key]

    per_train_params: list[dict] = []
    train_records: list[dict] = []
    test_records: list[dict] = []

    if holdout == "spatial":
        train_ids = list_buildings(split="train")
        test_ids = list_buildings(split="test")
        train_sources = [BDG2Source(building_id=bid, split="train") for bid in train_ids]
        for src in train_sources:
            cal = calibrate(src.get_inventory(), src.get_bills(), src.get_tariff(), mode=mode)
            per_train_params.append(
                {
                    "building_id": src.building_id,
                    "params": {k: round(float(v), 4) for k, v in cal.scale_factors.items()},
                }
            )
        learned_scales, param_stats = _compute_param_stats(per_train_params)
        own_map = {d["building_id"]: d["params"] for d in per_train_params}

        for src in train_sources:
            ev = _evaluate_source(src, "train", mode, learned_scales)
            train_records.append(
                _build_record(
                    ev.building_id,
                    "train",
                    ev.usage,
                    ev.sqm,
                    list(ev.measured.index),
                    ev.measured,
                    ev.predicted,
                    own_params=own_map.get(ev.building_id),
                )
            )
        for bid in test_ids:
            src = BDG2Source(building_id=bid, split="test")
            ev = _evaluate_source(src, "test", mode, learned_scales)
            test_records.append(
                _build_record(
                    ev.building_id,
                    "test",
                    ev.usage,
                    ev.sqm,
                    list(ev.measured.index),
                    ev.measured,
                    ev.predicted,
                )
            )
    else:
        # Temporal holdout: train on first `train_months` months, test on future unseen months
        all_ids = list_buildings()
        all_sources = [BDG2Source(building_id=bid) for bid in all_ids]
        for src in all_sources:
            bills = src.get_bills()
            inv = src.get_inventory()
            tr_bills = bills.iloc[:train_months].reset_index(drop=True)
            te_bills = bills.iloc[train_months:].reset_index(drop=True)
            cal = calibrate(inv, tr_bills, src.get_tariff(), mode=mode)
            params = {k: round(float(v), 4) for k, v in cal.scale_factors.items()}
            per_train_params.append({"building_id": src.building_id, "params": params})

            meta = src.metadata
            usage = str(meta.get("primaryspaceusage", "Education"))
            sqm = float(meta.get("sqm", 0.0))

            m_tr, _ = measured_consumption(tr_bills)
            p_tr = _predict_with_scales(inv, list(m_tr.index), mode, params)
            train_records.append(
                _build_record(
                    src.building_id,
                    "train",
                    usage,
                    sqm,
                    list(m_tr.index),
                    m_tr,
                    p_tr,
                    own_params=params,
                )
            )

            m_te, _ = measured_consumption(te_bills)
            p_te = _predict_with_scales(inv, list(m_te.index), mode, params)
            test_records.append(
                _build_record(
                    src.building_id,
                    "test",
                    usage,
                    sqm,
                    list(m_te.index),
                    m_te,
                    p_te,
                    own_params=params,
                )
            )
        learned_scales, param_stats = _compute_param_stats(per_train_params)

    train_agg = _agg_metrics(train_records)
    test_agg = _agg_metrics(test_records)
    cv_gap = round(test_agg["cv_rmse"] - train_agg["cv_rmse"], 2)
    r2_gap = round(test_agg["r2"] - train_agg["r2"], 3)
    gen_status = (
        "TIGHT FIT" if abs(cv_gap) <= 2.5 else ("GOOD" if abs(cv_gap) <= 5.0 else "DRIFT")
    )
    generalization = {
        "cv_rmse_gap": cv_gap,
        "r2_gap": r2_gap,
        "status": gen_status,
    }

    payload = {
        "mode": mode,
        "holdout": holdout,
        "train_months": train_months,
        "learned_scales": learned_scales,
        "param_stats": param_stats,
        "per_train_params": per_train_params,
        "train_agg": train_agg,
        "test_agg": test_agg,
        "generalization": generalization,
        "buildings": [*train_records, *test_records],
        "train_records": train_records,
        "test_records": test_records,
    }
    _BENCH_CACHE[cache_key] = payload
    return payload


def _number(qp, name: str, default: float, low: float, high: float) -> float:
    """Read a numeric query parameter, answering 400 for bad or out-of-range input."""
    try:
        value = float(qp.get(name, default))
    except ValueError:
        raise HTTPException(400, f"{name} must be a number") from None
    if not low <= value <= high:  # also rejects NaN
        raise HTTPException(400, f"{name} must be between {low} and {high}")
    return value

async def api_forecast(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        bills = {str(r["month"]): float(r["kwh"]) for r in body["bills"]}
        month = str(body["month"])
        rate = float(body.get("rate_per_kwh", forecast.DEFAULT_RATE_PER_KWH))
        ok = (
            0 < len(bills) <= 60
            and all(0 < v < 1e9 for v in bills.values())
            and 0 <= rate <= 1000
        )
        if not ok or not all(re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", m) for m in [month, *bills]):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Send months as YYYY-MM with kWh above zero") from None
    result = forecast.forecast(bills, month, rate_per_kwh=rate)
    return JSONResponse({**result, "test": forecast.evaluate()})


async def studio(request: Request) -> Response:
    return FileResponse(STATIC_DIR / "studio.html")


async def index(request: Request) -> Response:
    return FileResponse(STATIC_DIR / "index.html")


async def three_js(request: Request) -> Response:
    return FileResponse(
        THREE_JS_PATH,
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=86400"},
    )


async def api_overview(request: Request) -> JSONResponse:
    global _OVERVIEW_CACHE
    if _OVERVIEW_CACHE is None:
        meta_train = load_metadata(split="train").to_dict(orient="records")
        meta_test = load_metadata(split="test").to_dict(orient="records")
        G = load_building(LAYOUT_PATH)
        rollup = rollup_loads(G)
        topology = build_diagram_data(G, rollup)
        bench = _serialize_benchmark("ac_vs_rest", "spatial", 8)
        _OVERVIEW_CACHE = {
            "train_meta": meta_train,
            "test_meta": meta_test,
            "all_buildings": list_buildings(),
            "topology": topology,
            "train_agg": bench["train_agg"],
            "test_agg": bench["test_agg"],
            "generalization": bench["generalization"],
            "learned_scales": bench["learned_scales"],
        }
    return JSONResponse(_OVERVIEW_CACHE)


async def api_benchmark(request: Request) -> JSONResponse:
    qp = request.query_params
    mode = qp.get("mode", "ac_vs_rest")
    holdout = qp.get("holdout", "spatial")
    train_months = int(_number(qp, "train_months", 8, 4, 10))
    return JSONResponse(_serialize_benchmark(mode, holdout, train_months))


async def api_building(request: Request) -> JSONResponse:
    bid = request.query_params.get("id")
    all_ids = list_buildings()
    if not bid or bid not in all_ids:
        bid = all_ids[0]
    if bid in _BUILDING_CACHE:
        return JSONResponse(_BUILDING_CACHE[bid])

    src = _get_source_cached(bid)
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
    hourly_24 = [round(float(v), 2) for v in hdf.groupby("hour")["kwh"].mean().reindex(range(24))]

    payload = {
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
    _BUILDING_CACHE[bid] = payload
    return JSONResponse(payload)


async def api_scenarios(request: Request) -> JSONResponse:
    qp = request.query_params
    all_ids = list_buildings()
    bid = qp.get("id")
    if not bid or bid not in all_ids:
        bid = all_ids[0]
    shift_kwh = _number(qp, "shift_kwh", 500, 0, 1e7)
    extra_kwp = _number(qp, "extra_kwp", 15, 0, 10000)
    target_pf = _number(qp, "target_pf", 0.98, 0.5, 1)
    demand_pct = _number(qp, "demand_pct", 10, 0, 100)
    escalation_pct = _number(qp, "escalation_pct", 4.0, -50, 50)
    discount_pct = _number(qp, "discount_pct", 8.0, 0, 100)

    src = _get_source_cached(bid)
    bills = src.get_bills()
    building = src.get_building()
    tariff = src.get_tariff()
    loc = building.building.location
    has_gen = bills["solar_generation_kwh"].sum() > 0
    solar_cfg = building.solar
    weather = (
        _get_weather_offline(loc.lat, loc.lon)
        if solar_cfg is not None and (has_gen or extra_kwp > 0)
        else None
    )

    ex_h = (
        solar_hourly(
            solar_cfg.capacity_kwp,
            loc.lat,
            loc.lon,
            solar_cfg.tilt_deg,
            solar_cfg.azimuth_deg,
            weather=weather,
        )
        if solar_cfg is not None and has_gen
        else None
    )
    add_h = (
        solar_hourly(
            extra_kwp,
            loc.lat,
            loc.lon,
            solar_cfg.tilt_deg,
            solar_cfg.azimuth_deg,
            weather=weather,
        )
        if solar_cfg is not None and extra_kwp > 0
        else None
    )

    results = [
        *(
            [scenarios.apply_existing_solar(bills, building, tariff, hourly=ex_h)]
            if has_gen and solar_cfg is not None
            else []
        ),
        scenarios.apply_self_consumption(bills, building, tariff),
        scenarios.apply_load_shift(bills, building, tariff, shift_kwh_per_month=shift_kwh),
        *(
            [
                scenarios.apply_solar_expansion(
                    bills,
                    building,
                    tariff,
                    extra_kwp=extra_kwp,
                    cost_per_kwp=45000.0,
                    hourly=add_h,
                )
            ]
            if extra_kwp > 0 and solar_cfg is not None
            else []
        ),
        scenarios.apply_pf_correction(
            bills,
            building,
            tariff,
            target_pf=target_pf,
            cost_per_kvar=1200.0,
        ),
        *(
            [
                scenarios.apply_demand_reduction(
                    bills,
                    building,
                    tariff,
                    percent=demand_pct,
                    cost=50000.0,
                )
            ]
            if demand_pct > 0
            else []
        ),
    ]

    items = []
    for r in results:
        pb = payback.payback_years(r.cost, r.annual_saving) if r.cost else None
        items.append(
            {
                "name": r.name,
                "annual_saving": round(float(r.annual_saving), 0),
                "co2_saved_kg": round(float(r.co2_saved_kg), 0),
                "trees_eq": round(float(r.co2_saved_kg) / 21.0, 1),
                "new_max_demand_kva": round(float(r.new_max_demand_kva), 1),
                "cost": round(float(r.cost), 0) if r.cost is not None else None,
                "payback_years": round(float(pb), 2) if pb is not None else None,
                "label": r.label,
            }
        )

    # 10-year cumulative discounted net cashflow for the solar expansion measure
    sol = next((r for r in results if r.name == "solar_expansion"), None)
    capex = float(sol.cost or 0.0) if sol is not None else 0.0
    base_sav = float(sol.annual_saving) if sol is not None else 0.0
    esc = escalation_pct / 100.0
    disc = discount_pct / 100.0
    cashflow = []
    cum = -capex
    for yr in range(0, 11):
        if yr > 0:
            cf = base_sav * ((1.0 + esc) ** (yr - 1)) / ((1.0 + disc) ** yr)
            cum += cf
        cashflow.append({"year": yr, "cumulative_npv": round(cum, 0)})

    return JSONResponse(
        {
            "building_id": bid,
            "scenarios": items,
            "solar_cashflow_10y": cashflow,
            "solar_npv_10y": cashflow[-1]["cumulative_npv"],
        }
    )


async def download_split(request: Request) -> Response:
    split = request.path_params["split"]
    if split == "results":
        mode = request.query_params.get("mode", "ac_vs_rest")
        holdout = request.query_params.get("holdout", "spatial")
        train_months = int(_number(request.query_params, "train_months", 8, 4, 10))
        bench = _serialize_benchmark(mode, holdout, train_months)
        rows = [
            {
                "building_id": r["building_id"],
                "split": r["split"],
                "usage": r["usage"],
                "sqm": r["sqm"],
                "n_months": r["n_months"],
                "nmbe_pct": r["nmbe"],
                "cv_rmse_pct": r["cv_rmse"],
                "rmse_kwh": r["rmse_kwh"],
                "mae_kwh": r["mae_kwh"],
                "mape_pct": r["mape_pct"],
                "r2": r["r2"],
                "eui_kwh_m2_yr": r["eui"],
                "passes_ashrae_14": r["passes_ashrae"],
            }
            for r in bench["buildings"]
        ]
        csv_bytes = pd.DataFrame(rows).to_csv(index=False).encode("utf-8")
        return Response(
            content=csv_bytes,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="bdg2_benchmark_results.csv"'},
        )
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
    payload = {
        "ok": True,
        "buildings": len(list_buildings()),
        "splits": {
            "train": len(list_buildings(split="train")),
            "test": len(list_buildings(split="test")),
        },
    }
    return Response(json.dumps(payload), media_type="application/json")


routes = [
    Route("/", index),
    Route("/vendor/three.min.js", three_js),
    Route("/api/health", api_health),
    Route("/api/overview", api_overview),
    Route("/api/benchmark", api_benchmark),
    Route("/api/building", api_building),
    Route("/api/scenarios", api_scenarios),
    Route("/api/download/{split}.csv", download_split),
    Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
    Route("/studio", studio),
    Route("/api/forecast", api_forecast, methods=["POST"]),
]

app = Starlette(
    debug=False,
    routes=routes,
    middleware=[Middleware(GZipMiddleware, minimum_size=500)],
)
