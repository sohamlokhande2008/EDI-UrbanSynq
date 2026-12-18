"""PDF report generator for UrbanSynq (ReportLab + Matplotlib).

Public API (shared contract)
    build_report(results: dict, out_path: str) -> None

Run ``python -m urbansynq.report`` to write ``reports/template.pdf`` from dummy data.
Run ``python -m urbansynq.report some/other/path.pdf`` to choose the output path.

Honesty rules built into the layout
    * MEASURED results (bills, meter data) and MODELLED results (simulation,
      scenarios) always sit in separate sections, each with its own tag.
    * Anything not measured carries an ASSUMED tag.
    * Savings are projections, not guarantees (printed on every page).

Expected ``results`` structure (lists may also be pandas Series or numpy arrays)::

    {
      "building_name": "Example building",
      "data_source": {"name": "Synthetic example", "is_real": False},
      "dummy": True,                      # optional: prints a DUMMY DATA banner
      "baseline": {                       # MEASURED
          "months": ["2025-01", ...],
          "measured_kwh": [...],
          "measured_bill": [...],         # optional
      },
      "calibration": {                    # MODELLED vs MEASURED
          "level": "monthly",             # or "hourly"
          "months": [...], "measured_kwh": [...], "simulated_kwh": [...],
          "nmbe": 1.2, "cv_rmse": 4.5,    # percent
      },
      "scenarios": [                      # MODELLED
          {"name": "...", "cost": 400000, "annual_saving": 80000,
           "co2_saved_kg": 12000, "assumed": True, "assumptions": ["..."]},
      ],
      "assumptions": ["..."],             # optional extra assumptions
    }
"""

from __future__ import annotations

import io
import math
import sys
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

matplotlib.use("Agg")  # no display needed (works on servers and CI)

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

# ASHRAE Guideline 14 limits (percent): (max |NMBE|, max CV(RMSE))
LIMITS = {"monthly": (5.0, 15.0), "hourly": (10.0, 30.0)}

PAGE_WIDTH_MM = 210 - 2 * 18  # A4 width minus left and right margins
FOOTER_TEXT = "Savings are projections, not guarantees."

# Tag colours: measured = green, modelled = blue, assumed = orange
TAG_COLOURS = {
    "MEASURED": "#1b7f3b",
    "MODELLED": "#1f5fbf",
    "ASSUMED": "#c76a00",
}
PASS_COLOUR = "#1b7f3b"
FAIL_COLOUR = "#b3261e"
HEADER_BG = colors.HexColor("#e8eef7")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _tag(label: str) -> str:
    """Coloured inline tag, e.g. [MEASURED], for ReportLab Paragraph markup."""
    return f'<font color="{TAG_COLOURS[label]}"><b>[{label}]</b></font>'


def _money(value: float) -> str:
    """Rupee amounts as 'Rs 1,20,000'-style plain text (Helvetica has no rupee sign)."""
    return f"Rs {value:,.0f}"


def _payback(cost: float, annual_saving: float) -> float:
    """Simple payback in years; infinity when there is no saving."""
    return cost / annual_saving if annual_saving > 0 else math.inf


def _nmbe(measured: list[float], simulated: list[float], p: int = 1) -> float:
    n = len(measured)
    mean_m = sum(measured) / n
    return sum(m - s for m, s in zip(measured, simulated, strict=True)) / ((n - p) * mean_m) * 100


def _cv_rmse(measured: list[float], simulated: list[float], p: int = 1) -> float:
    n = len(measured)
    mean_m = sum(measured) / n
    sq = sum((m - s) ** 2 for m, s in zip(measured, simulated, strict=True))
    return math.sqrt(sq / (n - p)) / mean_m * 100


def _fig_to_image(fig: plt.Figure, figsize: tuple[float, float]) -> Image:
    """Turn a Matplotlib figure into a ReportLab Image of full page width."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    width = PAGE_WIDTH_MM * mm
    return Image(buf, width=width, height=width * figsize[1] / figsize[0])


def _require(results: dict, key: str) -> Any:
    if key not in results:
        raise ValueError(f"results is missing the required key '{key}'")
    return results[key]


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _baseline_chart(months: list[str], kwh: list[float]) -> Image:
    size = (7.0, 2.1)
    fig, ax = plt.subplots(figsize=size)
    ax.bar(months, kwh, color=TAG_COLOURS["MEASURED"])
    ax.set_ylabel("Energy (kWh)")
    ax.set_title("Measured monthly energy import")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.3)
    return _fig_to_image(fig, size)


def _calibration_chart(
    months: list[str], measured: list[float], simulated: list[float]
) -> Image:
    size = (7.0, 2.1)
    fig, ax = plt.subplots(figsize=size)
    ax.plot(months, measured, marker="o", color=TAG_COLOURS["MEASURED"], label="Measured")
    ax.plot(
        months, simulated, marker="s", linestyle="--",
        color=TAG_COLOURS["MODELLED"], label="Modelled",
    )
    ax.set_ylabel("Energy (kWh)")
    ax.set_title("Measured vs modelled monthly energy")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(alpha=0.3)
    ax.legend()
    return _fig_to_image(fig, size)


def _scenario_chart(names: list[str], paybacks: list[float]) -> Image | None:
    finite = [(n, p) for n, p in zip(names, paybacks, strict=True) if math.isfinite(p)]
    if not finite:
        return None
    size = (7.0, 0.5 + 0.38 * len(finite))
    fig, ax = plt.subplots(figsize=size)
    labels = [n for n, _ in finite][::-1]  # best scenario at the top
    values = [p for _, p in finite][::-1]
    ax.barh(labels, values, color=TAG_COLOURS["MODELLED"])
    ax.set_xlabel("Simple payback (years)")
    ax.set_title("Scenario payback (modelled projections)")
    ax.grid(axis="x", alpha=0.3)
    return _fig_to_image(fig, size)


# ---------------------------------------------------------------------------
# Page furniture
# ---------------------------------------------------------------------------

def _on_page(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(18 * mm, 10 * mm, f"UrbanSynq  |  {FOOTER_TEXT}")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _table(data: list[list[Any]], col_widths_mm: list[float], align_right_from: int = 99):
    table = Table(data, colWidths=[w * mm for w in col_widths_mm], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if align_right_from < len(data[0]):
        style.append(("ALIGN", (align_right_from, 1), (-1, -1), "RIGHT"))
    table.setStyle(TableStyle(style))
    return table


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def build_report(results: dict, out_path: str) -> None:
    """Write a one-file PDF report for ``results`` to ``out_path``.

    Raises ValueError if a required section is missing from ``results``.
    """
    baseline = _require(results, "baseline")
    calibration = _require(results, "calibration")
    scenarios_in = _require(results, "scenarios")

    building = results.get("building_name", "Unnamed building")
    source = results.get("data_source", {"name": "Unknown", "is_real": False})
    is_real = bool(source.get("is_real", False))

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    base = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=base["Title"], fontSize=22, spaceAfter=6)
    h1 = ParagraphStyle("H1", parent=base["Heading1"], fontSize=14, spaceBefore=10)
    body = ParagraphStyle("B", parent=base["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("S", parent=body, fontSize=8, textColor=colors.grey)
    banner = ParagraphStyle(
        "Banner", parent=body, alignment=TA_CENTER, fontSize=10,
        textColor=colors.HexColor(FAIL_COLOUR), borderColor=colors.HexColor(FAIL_COLOUR),
        borderWidth=1, borderPadding=5, spaceBefore=6, spaceAfter=10,
    )

    story: list[Any] = []

    # ---- Title block -------------------------------------------------------
    story.append(Paragraph("UrbanSynq Savings Report", title))
    story.append(Paragraph(f"<b>{building}</b>", body))
    data_tag = "" if is_real else " " + _tag("ASSUMED")
    story.append(
        Paragraph(
            f"Data source: {source.get('name', 'Unknown')} "
            f"({'real data' if is_real else 'synthetic or assumed data'}){data_tag}"
            f" &nbsp;|&nbsp; Generated: {date.today().isoformat()}",
            body,
        )
    )
    if results.get("dummy"):
        story.append(
            Paragraph("<b>DUMMY DATA - this is a layout template, not a result.</b>", banner)
        )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"How to read this report: {_tag('MEASURED')} numbers come from bills or "
            f"meters. {_tag('MODELLED')} numbers come from the simulation. "
            f"{_tag('ASSUMED')} numbers are placeholders until real data replaces them.",
            body,
        )
    )

    # ---- 1. Baseline (MEASURED) -------------------------------------------
    months = [str(m) for m in baseline["months"]]
    kwh = [float(v) for v in baseline["measured_kwh"]]
    bills = baseline.get("measured_bill")
    bills = [float(v) for v in bills] if bills is not None else None

    story.append(Paragraph(f"1. Baseline {_tag('MEASURED')}", h1))
    rows = [["Item", "Value"]]
    rows.append(["Annual energy import", f"{sum(kwh):,.0f} kWh"])
    rows.append(["Average month", f"{sum(kwh) / len(kwh):,.0f} kWh"])
    peak = max(range(len(kwh)), key=kwh.__getitem__)
    rows.append(["Highest month", f"{months[peak]} ({kwh[peak]:,.0f} kWh)"])
    if bills:
        rows.append(["Annual electricity bill", _money(sum(bills))])
    story.append(KeepTogether([_table(rows, [70, 60], 1), Spacer(1, 6),
                               _baseline_chart(months, kwh)]))

    # ---- 2. Calibration (MODELLED vs MEASURED) -----------------------------
    level = str(calibration.get("level", "monthly")).lower()
    if level not in LIMITS:
        raise ValueError("calibration['level'] must be 'monthly' or 'hourly'")
    nmbe_limit, cv_limit = LIMITS[level]
    nmbe_val = float(calibration["nmbe"])
    cv_val = float(calibration["cv_rmse"])

    def status(ok: bool) -> str:
        colour = PASS_COLOUR if ok else FAIL_COLOUR
        return f'<font color="{colour}"><b>{"PASS" if ok else "FAIL"}</b></font>'

    cal_rows = [
        ["Metric", "Result", "ASHRAE 14 limit", "Status"],
        [
            "NMBE",
            f"{nmbe_val:+.2f} %",
            f"within +/-{nmbe_limit:g} %",
            Paragraph(status(abs(nmbe_val) <= nmbe_limit), body),
        ],
        [
            "CV(RMSE)",
            f"{cv_val:.2f} %",
            f"within {cv_limit:g} %",
            Paragraph(status(cv_val <= cv_limit), body),
        ],
    ]
    cal_block: list[Any] = [
        Paragraph(
            f"2. Calibration {_tag('MODELLED')} compared with {_tag('MEASURED')} "
            f"({level} limits)",
            h1,
        ),
        _table(cal_rows, [35, 35, 50, 25], 1),
        Spacer(1, 6),
    ]
    if "simulated_kwh" in calibration:
        cal_block.append(
            _calibration_chart(
                [str(m) for m in calibration.get("months", months)],
                [float(v) for v in calibration.get("measured_kwh", kwh)],
                [float(v) for v in calibration["simulated_kwh"]],
            )
        )
    story.append(KeepTogether(cal_block))

    # ---- 3. Scenarios (MODELLED), ranked by payback -------------------------
    scenarios = []
    for s in scenarios_in:
        cost = float(s["cost"])
        saving = float(s["annual_saving"])
        scenarios.append({**s, "cost": cost, "annual_saving": saving,
                          "payback": _payback(cost, saving)})
    scenarios.sort(key=lambda s: s["payback"])  # shortest payback first

    sc_rows = [["#", "Scenario", "Cost", "Saving / yr", "Payback (yrs)", "CO2 saved (kg/yr)"]]
    for i, s in enumerate(scenarios, start=1):
        payback_txt = f"{s['payback']:.1f}" if math.isfinite(s["payback"]) else "no saving"
        assumed = " " + _tag("ASSUMED") if s.get("assumed", True) else ""
        sc_rows.append(
            [
                str(i),
                Paragraph(f"{s['name']}{assumed}", body),
                _money(s["cost"]),
                _money(s["annual_saving"]),
                payback_txt,
                f"{float(s.get('co2_saved_kg', 0)):,.0f}",
            ]
        )
    sc_block: list[Any] = [
        Paragraph(f"3. Scenarios {_tag('MODELLED')} ranked by payback", h1),
        _table(sc_rows, [8, 58, 26, 26, 24, 32], 2),
        Spacer(1, 6),
    ]
    chart = _scenario_chart([s["name"] for s in scenarios], [s["payback"] for s in scenarios])
    if chart is not None:
        sc_block.append(chart)
    story.append(KeepTogether(sc_block))

    # ---- 4. Assumptions ---------------------------------------------------
    story.append(Paragraph(f"4. Assumptions {_tag('ASSUMED')}", h1))
    notes: list[str] = list(results.get("assumptions", []))
    for s in scenarios:
        for a in s.get("assumptions", []):
            notes.append(f"{s['name']}: {a}")
    if not notes:
        notes = ["No assumptions were listed for this report."]
    for note in notes:
        story.append(Paragraph(f"&bull; {note}", body))

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Measured and modelled results are kept apart on purpose. Public or "
            "synthetic data validates the method; real building data gives the final "
            "demonstration. " + FOOTER_TEXT,
            small,
        )
    )

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title="UrbanSynq Savings Report",
        author="UrbanSynq - Group 4, CS-J",
    )
    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)


# ---------------------------------------------------------------------------
# Dummy data and command line
# ---------------------------------------------------------------------------

def dummy_results() -> dict:
    """Clearly fake numbers used to draw the template. Never present as real."""
    months = [f"2025-{m:02d}" for m in range(1, 13)]
    measured = [41000, 39500, 44000, 52000, 56000, 48000,
                43000, 42500, 45000, 47000, 42000, 40500]
    simulated = [42500, 38800, 45200, 50500, 57800, 46500,
                 44100, 41800, 46200, 45600, 43100, 39600]
    rate_per_kwh = 8.0  # assumed
    return {
        "building_name": "Example building (dummy)",
        "data_source": {"name": "Synthetic example", "is_real": False},
        "dummy": True,
        "baseline": {
            "months": months,
            "measured_kwh": measured,
            "measured_bill": [round(k * rate_per_kwh * 1.15) for k in measured],
        },
        "calibration": {
            "level": "monthly",
            "months": months,
            "measured_kwh": measured,
            "simulated_kwh": simulated,
            "nmbe": _nmbe(measured, simulated),
            "cv_rmse": _cv_rmse(measured, simulated),
        },
        "scenarios": [
            {"name": "Solar expansion", "cost": 1_200_000, "annual_saving": 310_000,
             "co2_saved_kg": 45_000, "assumed": True,
             "assumptions": ["Extra 50 kWp, same tilt as existing array (dummy)"]},
            {"name": "Power-factor correction", "cost": 150_000, "annual_saving": 90_000,
             "co2_saved_kg": 0, "assumed": True,
             "assumptions": ["Capacitor bank lifts PF to 0.98 (dummy)"]},
            {"name": "Efficient lighting", "cost": 400_000, "annual_saving": 80_000,
             "co2_saved_kg": 9_000, "assumed": True,
             "assumptions": ["All tube lights replaced by LED (dummy)"]},
            {"name": "Load shifting", "cost": 20_000, "annual_saving": 40_000,
             "co2_saved_kg": 0, "assumed": True,
             "assumptions": ["Pumps moved to off-peak hours (dummy)"]},
        ],
        "assumptions": [
            "All numbers in this template are dummy values.",
            "Tariff rates and emissions factor are placeholders (ASSUMED).",
        ],
    }


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    out_path = args[0] if args else "reports/template.pdf"
    build_report(dummy_results(), out_path)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
