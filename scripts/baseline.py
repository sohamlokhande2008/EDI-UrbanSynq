"""Baseline chart: modelled kWh by load type per month versus billed consumption.

Run from the repository root:
    python scripts/baseline.py                 # synthetic data (assumed)
    python scripts/baseline.py --out reports/baseline.png

Everything shown from the synthetic source is ASSUMED, and the chart says so.
Measured (billed) and modelled (inventory) quantities are drawn differently.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from urbansynq.calibrate import measured_consumption  # noqa: E402
from urbansynq.data_sources.synthetic import generate  # noqa: E402
from urbansynq.zones import zone_monthly_by_month  # noqa: E402


def make_chart(inventory, bills, out_path: str, assumed: bool = True) -> None:
    measured, _ = measured_consumption(bills)
    months = list(measured.index)
    modelled = zone_monthly_by_month(inventory, months)  # uncalibrated inventory estimate

    fig, ax = plt.subplots(figsize=(11.5, 5.2))
    modelled.plot(kind="bar", stacked=True, ax=ax, width=0.75, colormap="tab20c")
    ax.plot(range(len(months)), measured.to_numpy(), color="black", marker="o",
            linewidth=2, label="Billed consumption (import + solar - export)")
    ax.set_ylabel("kWh per month")
    ax.set_xlabel("Month")
    ax.set_xticklabels(months, rotation=45, ha="right")
    title = "Baseline: inventory estimate (bars, modelled) vs billed consumption (line, measured)"
    if assumed:
        title += "\nSYNTHETIC / ASSUMED DATA"
    ax.set_title(title, fontsize=11)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8, frameon=False)
    fig.tight_layout()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="reports/baseline.png")
    ap.add_argument("--noise", type=float, default=2.0, help="synthetic noise, percent")
    args = ap.parse_args()
    d = generate(noise_pct=args.noise)
    make_chart(d.inventory, d.bills, args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
