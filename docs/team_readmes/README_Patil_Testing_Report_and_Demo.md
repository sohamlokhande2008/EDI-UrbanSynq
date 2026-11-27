# UrbanSynq: README for the Testing, Report and Demo role

**Owner (write your name):** ______________________

## 0. How to use this file (read first)

1. Open a **new chat** in your own Claude account and paste this whole README.
2. Send: *"Read this README. I own the role in section 4. Tell me what to do first today, step by step, and ask me anything you need."*
3. Work **one task at a time**. Paste error messages exactly. Keep one chat per task.
4. Free plan tips: send one batched message per task (goal, inputs, file you want), start a fresh chat for each new task, and paste a short summary instead of the whole history. If you hit the limit, wait for the reset and do your own non-Claude work meanwhile.

### Instructions for Claude (the assistant reading this)

- Act as a patient mentor-programmer for an engineering student. Explain concepts in plain language and prepare the student for viva questions about their own module.
- Give **small, concrete steps**. Do not write the whole project at once. Ask which task the student is on and what they already have.
- Use the **tool stack in section 2** and follow the **contracts in section 3** exactly. If a contract or tool must change, tell the student to agree it with the group leader first.
- Write simple, typed, documented Python (3.11+), with pytest tests for anything that calculates numbers. Run-ready code, one file at a time.
- Never invent real data. Anything not measured must be labelled `assumed` in the data and in the output. Keep **measured** and **modelled** results separate.
- Stay inside the project scope. Stretch items (battery optimisation, anomaly detection, forecasting) are only attempted if the core is finished.
- If unsure about a fact (tariff rule, standard, library behaviour or version), say so and tell the student how to check it.

---

## 1. Project context

**Project:** UrbanSynq, a configurable Python platform that turns a building's electricity bills and electrical layout (single-line diagram) into a calibrated, interactive model. It shows where energy and money go and tests savings options (existing-solar performance and self-consumption, solar expansion, power-factor correction, load shifting) with payback. Group 4, CS-J, EDI Project 1, VIT Pune. Guide: Prof. Harshada Kolekar. **No hardware is used.**

**Case study:** our college building. **The college already has rooftop solar**, so the questions are "is it doing its job?" and "how do we get more value from it?".

### The data plan (important): college data comes LAST
1. **1 to 14 Dec:** build everything on **synthetic data** and **public hourly data (BDG2, Building Data Genome Project 2)**, with an **example tariff** and an **example layout**, all flagged `assumed`.
2. **15 to 18 Dec:** integrate and finish model testing. **Fri 18 Dec: model frozen (tag v0.2).**
3. **From Mon 21 Dec:** college bills, load inventory, layout, tariff and inverter export are brought in through a **data-source adapter**. No model code changes.
4. **By Wed 23 Dec:** final calibration and scenarios on college data.
5. **24 to 25 Dec:** final report, deployment, backup video, submission. 26 to 31 Dec is buffer only.

**Fallback:** if college data has not arrived by Mon 21 Dec, the final demo uses BDG2 plus the representative layout and public tariff, clearly labelled `assumed`.

**Privacy:** college bills and layout may be sensitive. Keep raw college files **out of the public repository** (use `.gitignore`); the deployed app uses only anonymised or aggregated numbers.

**Calibration standard (ASHRAE Guideline 14):** monthly NMBE within +/-5% and CV(RMSE) within 15%; hourly NMBE within +/-10% and CV(RMSE) within 30%.
NMBE = sum(M - S) / ((n - p) x mean(M)) x 100; CV(RMSE) = sqrt(sum((M - S)^2) / (n - p)) / mean(M) x 100 (M measured, S simulated, p usually 1; check the standard).

**Honesty rules:** (1) measured vs modelled results always labelled separately; (2) public data validates the method, college data is the final demonstration; (3) every assumed number flagged `assumed`; (4) savings are projections, not guarantees.

**Team roles:** Data and calibration | Layout and circuit view | What-if simulator | Testing, report and demo | Group leader: dashboard and integration.

---

## 2. Tool stack (final, no hardware)

| Layer | Tool | Why |
|---|---|---|
| Language, environment | Python 3.11+, `uv` (optional), `pip` and a pinned `requirements.txt` | `uv` is fast; the pinned `requirements.txt` is what Streamlit Community Cloud reads |
| Tables | pandas | Main data handling |
| Big public data | DuckDB + PyArrow (Parquet) | BDG2 is large; prepare it offline and ship only small Parquet files |
| Validation | pandera (tables), Pydantic v2 (config, tariff) | Catches bad data and config early with clear errors |
| Numerics, calibration | NumPy, SciPy (`least_squares`) | Standard and enough for calibration |
| Solar | pvlib (+ PVGIS typical-year weather) | Standard PV model, free weather |
| Layout | NetworkX | The building wiring is a tree/graph |
| Optimisation (stretch) | CVXPY + HiGHS (`highspy`); SciPy `linprog` as fallback | Readable LP for battery/peak shaving |
| Sensitivity (optional) | SALib | Recognised sensitivity-analysis tool |
| ML (stretch only) | scikit-learn | Only if interval data exists |
| Dashboard | Streamlit (pinned version) + Plotly | Fastest path to an interactive Python app; free hosting |
| Circuit view | Custom SVG/JavaScript in `st.components.v1.html` | Reuses our prototype |
| Reports | ReportLab + Matplotlib | Pure-pip installs; avoids heavy extra dependencies |
| Testing | pytest, pytest-cov, Hypothesis | Hand-checked cases plus property tests |
| Code quality | Ruff (and pre-commit, optional) | Fast lint and format |
| CI | GitHub Actions | Runs tests on every push (check free-tier limits) |
| Collaboration | Git and GitHub, used through GitHub Desktop | Commits show who did what |
| Hosting | Streamlit Community Cloud (free) | Needs the code in GitHub and a `requirements.txt` at the repo root; apps sleep after 12 hours without traffic; resources are limited (about 2.7 GB memory as of its last documented figure), so ship small data |
| Development | VS Code, Jupyter | Familiar tools |

Dropped from the earlier plan: ESP32 and all hardware, SQLite, OR-Tools. Excel files are still readable through pandas.
**Check current versions when installing and pin them in `requirements.txt`.**

---

## 3. Shared contracts (v2; change only with the group leader's approval)

**Repository layout**
```
urbansynq/
  pyproject.toml  requirements.txt  README.md  .gitignore
  .github/workflows/ci.yml
  data/        templates/  bdg2_processed/  building.example.json  tariff.example.yaml   (college files: private, gitignored)
  urbansynq/   schemas.py config_models.py tariff_models.py metrics.py zones.py calibrate.py
               layout.py bill.py solar.py scenarios.py payback.py sensitivity.py optimise.py report.py
               data_sources/  synthetic.py  bdg2.py  college.py
  app/         Home.py  data_loader.py  pages/  components/
  scripts/     prepare_bdg2.py  baseline.py
  tests/  docs/  reports/  demo/
```

**Data-source adapter (same interface for synthetic, BDG2 and college data)**
```python
class DataSource(Protocol):
    name: str
    is_real: bool                       # False for synthetic or assumed data
    def get_bills(self) -> pd.DataFrame            # validated by schemas.BillsSchema
    def get_inventory(self) -> pd.DataFrame | None  # validated by schemas.InventorySchema
    def get_hourly_load(self) -> pd.DataFrame | None
    def get_building(self) -> BuildingConfig
    def get_tariff(self) -> Tariff
```

**Bills table columns:** `month` (YYYY-MM), `kwh_import`, `kwh_export` (optional), `solar_generation_kwh` (optional), `max_demand_kva`, `power_factor`, `energy_charge`, `demand_charge`, `fixed_charge`, `other_charges`, `total_bill`, `source` (`real` or `assumed`).

**Inventory table columns:** `block`, `load_type` (lighting, fans, ac, computers, lab, other), `count`, `rating_w`, `hours_per_day`, `days_per_week`, `notes`.

**Tariff (YAML, validated by a Pydantic model):** `category`, `energy_charge_per_kwh` (number or time-of-day slabs), `demand_charge_per_kva_month`, `fixed_charge_per_month`, `pf_threshold`, `pf_penalty_rate`, `pf_incentive_rate`, `metering` (`net`, `gross` or `unknown`), `source_url`, `assumed`.

**Building config (JSON, validated by a Pydantic model):**
```json
{
  "building": {"name": "Example building", "floor_area_m2": null,
               "location": {"lat": null, "lon": null}},
  "tariff_file": "data/tariff.example.yaml",
  "emissions_factor_kg_per_kwh": 0.82, "emissions_factor_assumed": true,
  "solar": {"capacity_kwp": null, "tilt_deg": null, "azimuth_deg": null,
            "install_year": null, "assumed": true},
  "nodes": [
    {"id": "grid", "type": "utility"},
    {"id": "tx1", "type": "transformer", "parent": "grid", "rating_kva": 250},
    {"id": "main", "type": "panel", "parent": "tx1", "rating_kva": 200},
    {"id": "blockA", "type": "panel", "parent": "main", "rating_kva": 60},
    {"id": "blockA_lights", "type": "load", "parent": "blockA", "load_type": "lighting",
     "count": 120, "rating_w": 36, "hours_per_day": 8, "days_per_week": 6}
  ]
}
```
(The emissions factor 0.82 is a placeholder; replace it with the official figure.)

**Function signatures**
- `metrics.nmbe(measured, simulated, p=1) -> float` and `metrics.cv_rmse(measured, simulated, p=1) -> float` (percent)
- `zones.zone_monthly_kwh(inventory_df) -> DataFrame`
- `calibrate.calibrate(inventory_df, bills_df, tariff) -> CalibrationResult` (`scale_factors`, `simulated_monthly`, `nmbe`, `cv_rmse`)
- `layout.load_building(path) -> networkx.DiGraph`; `layout.rollup_loads(G) -> dict[node_id, {"kw", "kwh_month", "loading_pct"}]`
- `bill.compute_bill(kwh, max_demand_kva, power_factor, tariff) -> BillBreakdown` (`energy_charge`, `demand_charge`, `fixed_charge`, `pf_adjustment`, `total`)
- `solar.solar_hourly(capacity_kwp, lat, lon, tilt, azimuth) -> pandas.Series` (kWh per hour)
- `scenarios.apply_*` return a dict: `new_monthly_kwh`, `new_max_demand_kva`, `new_bill`, `annual_saving`, `co2_saved_kg`, `assumptions`
- `payback.payback_years(cost, annual_saving) -> float`; `payback.rank_scenarios(list_of_dicts) -> DataFrame`
- `report.build_report(results: dict, out_path: str) -> None`

**Git rules (simple version, GitHub Desktop):** press Fetch/Pull before you start; edit only the files you own; commit with a short message starting with your task ID (for example `R3: add metrics`); Push to `main`; pull again before every push. A task counts as submitted when its file is pushed to `main` on or before the date in the table. If the automatic check turns red after your push, fix it the same day. Never commit college data.

---

## 4. Your role: Testing, report and demo

**You own:** the GitHub repository, `requirements.txt`, CI, `tests/`, `report.py`, the savings report PDF, the project report, the demo script and backup video, and the final submission pack.
**Tools you use most:** Git and GitHub, GitHub Actions, pytest, pytest-cov, Hypothesis, Ruff, ReportLab, Matplotlib.

**Why it matters:** tests prove the numbers are right, and the report and demo are what evaluators actually see.

### Tasks and submission dates
| Task | File(s) to submit | Date | Done looks like |
|---|---|---|---|
| P1 | `repo, pyproject.toml, requirements.txt, README.md` | Tue 01 Dec | Folder structure in place; all members invited |
| P2 | `.github/workflows/ci.yml` | Thu 03 Dec | CI runs ruff and pytest on every push |
| P3 | `tests/conftest.py, tests/test_metrics.py` | Sat 05 Dec | Hand-computed NMBE and CV(RMSE) example passes |
| P4 | `tests/test_bill.py` | Wed 09 Dec | Hand-checked cases plus Hypothesis property tests |
| P5 | `tests/test_layout.py` | Sat 12 Dec | Tiny tree with obvious totals passes |
| P6 | `urbansynq/report.py, reports/template.pdf` | Mon 14 Dec | PDF template generates from dummy data (ReportLab and Matplotlib) |
| P7 | `tests/test_scenarios.py, tests/test_calibrate.py, reports/coverage.txt` | Thu 17 Dec | Tests pass; coverage report saved |
| P8 | `docs/report_outline.md, report draft part 1` | Sat 19 Dec | Outline and first half of the project report |
| P9 | `docs/demo_script.md` | Tue 22 Dec | Five-minute demo script rehearsed |
| P10 | `reports/UrbanSynq_Savings_Report.pdf, demo/demo_backup.mp4` | Thu 24 Dec | Final PDF generated from college results; backup video recorded |
| P11 | `docs/UrbanSynq_Project_Report.pdf, submission zip` | Fri 25 Dec | Final project report and release zip ready |

### What to build, in order
1. **Repo:** folder layout from section 3, `.gitignore` (include college data files), a pinned `requirements.txt` at the repo root, `pyproject.toml`, a README with run steps, and all members invited. Streamlit Community Cloud needs admin rights on the repo to deploy, so agree who deploys.
2. **CI:** a GitHub Actions workflow that runs Ruff and pytest on every push. Check the free-tier limits.
3. **Tests:**
   - `nmbe` and `cv_rmse`: the hand example in Risbud's README.
   - `compute_bill`: round numbers you can verify by hand, plus **Hypothesis** property tests (total never negative, doubling kWh never lowers the energy charge, and so on).
   - `payback_years(400000, 80000) == 5`.
   - `rollup_loads`: a tiny tree where totals are obvious.
   - Edge cases: zeros, missing optional columns, negative inputs.
4. **Report generator:** `report.build_report(results, out_path)` makes one PDF with the baseline, calibration result (NMBE and CV(RMSE) against limits), scenario table ranked by payback, and clear labels: *measured*, *modelled*, *assumed*. Use ReportLab with Matplotlib figures.
5. **Project report and demo:** outline, draft part 1 (19 Dec), final (25 Dec). Demo of about 5 minutes: baseline, circuit view, change a load or scenario and watch the bill update, then the report. Record a backup video.
6. **Submission pack (25 Dec):** release zip, report PDFs, slides, backup video, FF 180 page. The leader emails the guide.

### Pitfalls
- Commit early. GitHub history is the evidence of who did what, and everyone is assessed individually.
- Never let the report present modelled numbers as measured.
- Keep the deployed app within Streamlit Community Cloud limits: small data, pinned versions, no raw college files.

### Viva questions to prepare
Why test? What does Hypothesis add over normal tests? How do you know the bill calculation is right? What is in the final report? How was the app deployed?

### Definition of done
Passing tests in CI, a generated PDF report, a deployed or recorded demo, and a complete submission pack by 25 December.
