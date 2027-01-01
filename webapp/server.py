"""Serve the UrbanSynq workspace and its model-backed JSON endpoints."""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import math
import tempfile
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from urbansynq.benchmark import run_bdg2_benchmark
from urbansynq.data_sources.bdg2 import BDG2Source, list_buildings
from urbansynq.layout import load_building, rollup_loads, scale_load
from urbansynq.payback import payback_years
from urbansynq.scenarios import (
    apply_demand_reduction,
    apply_existing_solar,
    apply_load_shift,
    apply_pf_correction,
    apply_self_consumption,
    apply_solar_expansion,
)
from webapp.diagnostics import hourly_diagnostics

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
MODES = {"global", "ac_vs_rest", "load_type"}
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/panels.js": ("panels.js", "text/javascript; charset=utf-8"),
    "/insights.js": ("insights.js", "text/javascript; charset=utf-8"),
    "/city.svg": ("city.svg", "image/svg+xml"),
}


@lru_cache(maxsize=1)
def buildings():
    from urbansynq.data_sources.bdg2 import load_metadata

    rows = load_metadata()
    return [
        {
            "id": str(r.building_id),
            "name": str(r.building_id).split("_")[-1],
            "site": str(r.site_id),
            "usage": str(r.primaryspaceusage),
            "area": float(r.sqm),
            "hours": int(r.valid_hours),
        }
        for r in rows.itertuples()
    ]


@lru_cache(maxsize=16)
def workspace(building_id, mode):
    if building_id not in list_buildings() or mode not in MODES:
        raise ValueError("Choose an available building and calibration mode.")
    source = BDG2Source(building_id)
    bills = source.get_bills()
    calibration = source.calibrate_model(mode)
    return source, bills, calibration


def overview(building_id, mode):
    source, bills, cal = workspace(building_id, mode)
    hourly = source.get_hourly_load()
    hourly["month_number"] = hourly.timestamp.dt.month
    hourly["hour"] = hourly.timestamp.dt.hour
    profiles = hourly.groupby(["month_number", "hour"]).kwh.mean()
    daily = [
        [float(profiles.get((month, hour), 0)) for hour in range(24)] for month in range(1, 13)
    ]
    months = [
        {
            "month": str(month),
            "measured": float(cal.measured_monthly.loc[month]),
            "modelled": float(cal.simulated_monthly.loc[month]),
            "peak_kva": float(bills.loc[bills.month == month, "max_demand_kva"].iloc[0]),
            "bill": float(bills.loc[bills.month == month, "total_bill"].iloc[0]),
        }
        for month in cal.measured_monthly.index
    ]
    return {
        "building": next(b for b in buildings() if b["id"] == building_id),
        "mode": mode,
        "months": months,
        "daily": daily,
        "diagnostics": hourly_diagnostics(hourly),
        "annual_kwh": sum(m["measured"] for m in months),
        "peak_kva": max(m["peak_kva"] for m in months),
        "annual_bill": sum(m["bill"] for m in months),
        "nmbe": float(cal.nmbe),
        "cv_rmse": float(cal.cv_rmse),
        "passes": bool(cal.passes_ashrae_monthly),
        "scales": cal.scale_factors,
        "notes": cal.notes,
        "hours": len(hourly),
        "tariff_assumed": source.get_tariff().assumed,
    }


def circuit(node=None, factor=1.0):
    graph = load_building(ROOT / "data" / "building.representative_layout.json")
    if node and factor != 1:
        graph = scale_load(graph, factor, node=node)
    loads = rollup_loads(graph)
    return {
        "nodes": [
            {
                "id": n,
                "parent": next(iter(graph.predecessors(n)), None),
                **dict(graph.nodes[n]),
                **loads[n],
            }
            for n in graph
        ],
        "assumed": True,
        "preview_node": node,
        "factor": factor,
    }


@lru_cache(maxsize=3)
def benchmark(mode):
    if mode not in MODES:
        raise ValueError("Choose an available calibration mode.")
    result = run_bdg2_benchmark(mode)
    rows = []
    for r in [*result.train_results, *result.test_results]:
        rows.append(
            {
                "id": r.building_id,
                "split": r.split,
                "usage": r.usage,
                "area": r.sqm,
                "months": r.n_months,
                "nmbe": r.nmbe,
                "cv_rmse": r.cv_rmse,
                "mae": r.mae_kwh,
                "r2": r.r2,
                "passes": abs(r.nmbe) <= 5 and r.cv_rmse <= 15,
            }
        )
    return {
        "rows": rows,
        "scales": result.learned_scales,
        "train": result.aggregate_metrics("train"),
        "test": result.aggregate_metrics("test"),
    }


@lru_cache(maxsize=1)
def solar_per_kwp():
    import pandas as pd
    import pvlib

    from urbansynq.solar import solar_hourly

    loc = BDG2Source(list_buildings()[0]).get_building().building.location
    times = pd.date_range("2025-01-01", "2026-01-01", freq="h", inclusive="left", tz="UTC")
    weather = pvlib.location.Location(loc.lat, loc.lon).get_clearsky(times)
    weather["temp_air"] = 28.0
    weather["wind_speed"] = 2.0
    return solar_hourly(1, loc.lat, loc.lon, 18, 180, weather=weather)


def scenario(building_id, mode, kind, value, cost=0.0, generation=0.0, exports=0.0):
    source, bills, _ = workspace(building_id, mode)
    building, tariff = source.get_building(), source.get_tariff()
    if (
        not all(math.isfinite(v) and v >= 0 for v in (cost, generation, exports))
        or exports > generation
    ):
        raise ValueError(
            "Costs and solar inputs must be non-negative. Exports cannot exceed generation."
        )
    bills = bills.copy()
    # Optional user estimates are distributed evenly and explicitly labelled as assumed.
    bills["solar_generation_kwh"] = generation / len(bills)
    bills["kwh_export"] = exports / len(bills)
    if kind == "demand" and 0 <= value <= 50:
        result = apply_demand_reduction(bills, building, tariff, percent=value, cost=cost)
    elif kind == "pf" and 0.92 <= value <= 1:
        result = apply_pf_correction(bills, building, tariff, target_pf=value, cost_per_kvar=cost)
    elif kind == "solar" and 1 <= value <= 100:
        result = apply_solar_expansion(
            bills,
            building,
            tariff,
            extra_kwp=value,
            cost_per_kwp=cost,
            hourly=solar_per_kwp() * value,
        )
    elif kind == "shift" and 0 <= value <= 3000:
        result = apply_load_shift(bills, building, tariff, shift_kwh_per_month=value, cost=cost)
    elif kind == "existing" and generation > 0:
        result = apply_existing_solar(
            bills, building, tariff, hourly=solar_per_kwp() * building.solar.capacity_kwp
        )
    elif kind == "self" and generation > 0:
        result = apply_self_consumption(bills, building, tariff)
    else:
        raise ValueError("Choose a supported scenario. Solar checks require generation estimates.")
    payback = payback_years(result.cost, result.annual_saving) if result.cost else None
    return {
        "name": result.name,
        "annual_saving": result.annual_saving,
        "co2_saved_kg": result.co2_saved_kg,
        "peak_kva": result.new_max_demand_kva,
        "assumptions": result.assumptions,
        "cost": result.cost,
        "payback": payback if payback is not None and math.isfinite(payback) else None,
        "monthly_kwh": [float(v) for v in result.new_monthly_kwh],
    }


def pdf_export(building_id, mode):
    from urbansynq.report import build_report

    d = overview(building_id, mode)
    months = [m["month"] for m in d["months"]]
    measured = [m["measured"] for m in d["months"]]
    modelled = [m["modelled"] for m in d["months"]]
    results = {
        "building_name": d["building"]["id"],
        "data_source": {"name": "BDG2 hourly meter readings", "is_real": True},
        "baseline": {"months": months, "measured_kwh": measured},
        "calibration": {
            "level": "monthly",
            "months": months,
            "measured_kwh": measured,
            "simulated_kwh": modelled,
            "nmbe": d["nmbe"],
            "cv_rmse": d["cv_rmse"],
        },
        "scenarios": [],
        "assumptions": [
            "Inventory and seasonal shapes are representative assumptions.",
            "Calibration uses the same months shown in this report.",
            "Tariff, power factor and circuit topology are illustrative assumptions.",
        ],
    }
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "report.pdf"
        build_report(results, str(path))
        return path.read_bytes()


def solar_sensitivity(building_id, mode, size, cost):
    from urbansynq.sensitivity import sensitivity_table

    if not math.isfinite(size) or not 1 <= size <= 100 or not math.isfinite(cost) or cost < 0:
        raise ValueError("Choose a solar size from 1 to 100 kWp and a non-negative unit cost.")
    source, bills, _ = workspace(building_id, mode)
    sizes = sorted({round(max(1, size * 0.5), 1), round(size, 1), round(min(100, size * 1.5), 1)})
    table = sensitivity_table(
        bills,
        source.get_building(),
        source.get_tariff(),
        sizes_kwp=sizes,
        cost_per_kwp=cost,
        hourly_per_kwp=solar_per_kwp(),
    )
    return [
        {
            "tariff_factor": float(r.tariff_factor),
            "size": float(r.extra_kwp),
            "saving": float(r.annual_saving),
            "payback": float(r.payback_years) if math.isfinite(r.payback_years) else None,
        }
        for r in table.itertuples()
    ]


def csv_export(data):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(
        ["Month", "Measured kWh", "Modelled kWh", "Peak kVA (assumed PF)", "Example bill INR"]
    )
    for m in data["months"]:
        writer.writerow(
            [
                m["month"],
                round(m["measured"], 2),
                round(m["modelled"], 2),
                round(m["peak_kva"], 2),
                round(m["bill"], 2),
            ]
        )
    return out.getvalue().encode("utf-8")


def workspace_response(operation, query):
    """Return a workspace response for both the standalone and ASGI servers."""
    bid = query.get("building", buildings()[0]["id"])
    mode = query.get("mode", "ac_vs_rest")
    if operation == "circuit-scene":
        from webapp.circuit_scene import circuit_scene_html

        return circuit_scene_html().encode(), "text/html; charset=utf-8", None
    if operation == "export":
        return csv_export(overview(bid, mode)), "text/csv; charset=utf-8", "urbansynq-monthly.csv"
    if operation == "report":
        return pdf_export(bid, mode), "application/pdf", "urbansynq-report.pdf"
    if operation == "buildings":
        data = buildings()
    elif operation == "overview":
        data = overview(bid, mode)
    elif operation == "circuit":
        factor = float(query.get("factor", "1"))
        if not math.isfinite(factor) or not 0.25 <= factor <= 2:
            raise ValueError("Preview factor must be between 0.25 and 2.")
        data = circuit(query.get("node") or None, factor)
    elif operation == "benchmark":
        data = benchmark(mode)
    elif operation == "scenario":
        data = scenario(
            bid, mode, query.get("kind", ""), float(query.get("value", "0")),
            float(query.get("cost", "0")), float(query.get("generation", "0")),
            float(query.get("exports", "0")),
        )
    elif operation == "sensitivity":
        data = solar_sensitivity(bid, mode, float(query.get("size", "15")),
                                 float(query.get("cost", "45000")))
    else:
        return None
    return json.dumps(data, allow_nan=False).encode(), "application/json", None


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path.startswith("/api/workspace/"):
            operation = url.path.removeprefix("/api/workspace/")
        elif url.path.startswith("/api/"):
            operation = url.path.removeprefix("/api/")
        else:
            operation = ""
        if url.path in ASSETS:
            name, mime = ASSETS[url.path]
            return self.respond(200, (STATIC / name).read_bytes(), mime)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        try:
            result = workspace_response(operation, query) if operation else None
            if result is None:
                return self.respond(404, b"Not found", "text/plain; charset=utf-8")
            body, mime, filename = result
            self.respond(200, body, mime, filename)
        except (ValueError, KeyError) as exc:
            self.respond(400, json.dumps({"error": str(exc)}).encode(), "application/json")
        except Exception:
            logger.exception("Workspace request failed")
            self.respond(
                500,
                b'{"error":"Unable to load model data. Check the server logs."}',
                "application/json",
            )

    def log_message(self, format, *args):
        logger.info(format, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8502)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"UrbanSynq workspace running at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
