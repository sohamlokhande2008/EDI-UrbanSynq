"""Build a portable UrbanSynq snapshot from the repository's model and BDG2 data."""

from __future__ import annotations

import argparse
import base64
import json
import shutil
from pathlib import Path

from webapp.circuit_scene import circuit_scene_html
from webapp.server import STATIC, benchmark, buildings, circuit, overview, scenario

MODES = ("ac_vs_rest", "global", "load_type")


def make_snapshot():
    sites = buildings()
    data = {
        "buildings": sites,
        "overview": {},
        "benchmark": {},
        "circuit": circuit(),
        "circuit_scene": circuit_scene_html(),
        "scenarios": {},
    }
    for site in sites:
        bid = site["id"]
        data["overview"][bid] = {mode: overview(bid, mode) for mode in MODES}
        choices = {
            "demand": range(51),
            "pf": [i / 100 for i in range(92, 101)],
            "solar": range(1, 101),
        }
        data["scenarios"][bid] = {}
        for kind, values in choices.items():
            entries = {}
            for value in values:
                result = scenario(bid, "ac_vs_rest", kind, value, cost=1)
                key = f"{value:.2f}" if kind == "pf" else str(value)
                entries[key] = {k: v for k, v in result.items() if k != "monthly_kwh"}
            data["scenarios"][bid][kind] = entries
    data["benchmark"] = {mode: benchmark(mode) for mode in MODES}
    return data


def build(out: Path, single_file: Path | None = None):
    payload = json.dumps(make_snapshot(), separators=(",", ":"), allow_nan=False)
    snapshot = "window.URBANSYNQ_SNAPSHOT=" + payload.replace("<", "\\u003c") + ";"
    out.mkdir(parents=True, exist_ok=True)
    for name in ("styles.css", "panels.js", "insights.js", "app.js", "city.svg"):
        shutil.copyfile(STATIC / name, out / name)
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/styles.css"', 'href="./styles.css"')
    html = html.replace('src="/city.svg"', 'src="./city.svg"')
    html = html.replace(
        '<script defer src="/panels.js"></script>',
        '<script src="./snapshot.js"></script>\n  <script defer src="./panels.js"></script>',
    )
    html = html.replace(
        '<script defer src="/app.js"></script>', '<script defer src="./app.js"></script>'
    )
    html = html.replace(
        '<script defer src="/insights.js"></script>', '<script defer src="./insights.js"></script>'
    )
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "snapshot.js").write_text(snapshot, encoding="utf-8")
    if single_file:
        css = (STATIC / "styles.css").read_text(encoding="utf-8")
        js = "\n".join(
            (STATIC / name).read_text(encoding="utf-8")
            for name in ("panels.js", "insights.js", "app.js")
        )
        art = base64.b64encode((STATIC / "city.svg").read_bytes()).decode("ascii")
        portable = html.replace(
            '<link rel="stylesheet" href="./styles.css">', "<style>" + css + "</style>"
        )
        portable = portable.replace(
            'src="./city.svg"', 'src="data:image/svg+xml;base64,' + art + '"'
        )
        portable = portable.replace(
            '<script src="./snapshot.js"></script>', "<script>" + snapshot + "</script>"
        )
        portable = portable.replace('<script defer src="./panels.js"></script>', "")
        portable = portable.replace('<script defer src="./insights.js"></script>', "")
        portable = portable.replace(
            '<script defer src="./app.js"></script>',
            "<script>document.addEventListener('DOMContentLoaded',function(){"
            + js
            + "});</script>",
        )
        single_file.parent.mkdir(parents=True, exist_ok=True)
        single_file.write_text(portable, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("site"))
    parser.add_argument("--single-file", type=Path)
    args = parser.parse_args()
    build(args.out, args.single_file)
    print(f"Static site written to {args.out.resolve()}")


if __name__ == "__main__":
    main()
