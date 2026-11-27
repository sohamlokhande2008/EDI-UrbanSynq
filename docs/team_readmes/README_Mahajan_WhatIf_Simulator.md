# UrbanSynq: README for the What-If Simulator role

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

## 4. Your role: What-if simulator

**You own:** `tariff_models.py`, `bill.py`, `solar.py`, `scenarios.py`, `payback.py`, `sensitivity.py`, `optimise.py` (stretch) and the tariff file.
**Tools you use most:** Pydantic v2, pandas, NumPy, pvlib, SALib (optional), CVXPY with HiGHS (stretch).

**Why it matters:** this is where the project produces savings numbers. The college **already has solar**, so scenarios start from the existing panels.

### Tasks and submission dates
| Task | File(s) to submit | Date | Done looks like |
|---|---|---|---|
| M1 | `urbansynq/tariff_models.py, data/tariff.example.yaml` | Wed 02 Dec | Pydantic tariff model; example file with source link, flagged assumed |
| M2 | `urbansynq/bill.py` | Sat 05 Dec | compute_bill returns the full breakdown |
| M3 | `urbansynq/solar.py` | Tue 08 Dec | Hourly kWh from pvlib with PVGIS typical-year weather; example notebook |
| M4 | `urbansynq/scenarios.py (part 1)` | Fri 11 Dec | Existing-solar performance and self-consumption scenarios |
| M5 | `urbansynq/payback.py, docs/payback_example.md` | Mon 14 Dec | Payback and ranking with a worked example |
| M6 | `urbansynq/scenarios.py (part 2)` | Wed 16 Dec | Power-factor correction, load shifting, demand reduction, solar expansion |
| M7 | `urbansynq/sensitivity.py` | Fri 18 Dec | Tariff +/-10% and solar-size sensitivity table |
| M8 | `urbansynq/optimise.py (stretch) or docs/battery_future_work.md` | Sat 19 Dec | Battery peak shaving with CVXPY and HiGHS, or a future-work note |
| M9 | `reports/scenarios_college.md` | Tue 22 Dec | Scenarios run on college data with the real tariff |
| M10 | `reports/savings_summary.csv` | Thu 24 Dec | Final ranked savings table, labelled modelled |

### What to build, in order
1. **Tariff model and file:** Pydantic model for the tariff keys in section 3. Fill the example from a state regulator order and keep the `source_url`. Flag it `assumed` until replaced by the college tariff.
2. **`bill.compute_bill`:** energy charge (flat or time-of-day), demand charge (max demand kVA x rate), fixed charge and a power-factor adjustment (penalty below the threshold, incentive above, if the tariff has one). Read the rules from the regulator's order; do not assume them. Return a breakdown.
3. **`solar.solar_hourly`:** hourly kWh from installed kWp with pvlib (ModelChain with PVWatts) and PVGIS typical-year weather. Compare with the inverter export when available.
4. **Scenarios** (each returns the dict in section 3):
   - *Existing solar performance:* expected vs actual generation; flag shortfalls.
   - *Self-consumption:* solar used on site vs surplus. Depends on net or gross metering (`tariff.metering`); check which applies.
   - *Load shifting:* move flexible loads (pumps, lab equipment) into solar hours.
   - *Solar expansion:* extra capacity on free roof area, with realistic cited costs.
   - *Power-factor correction:* capacitor kVAR = P x (tan(phi1) - tan(phi2)).
   - *Demand reduction:* cut maximum demand by x%.
5. **Payback and ranking:** `payback_years = cost / annual_saving`. Rank scenarios by payback.
6. **Sensitivity:** vary tariff +/-10% and solar size; SALib is optional.
7. **Battery (stretch, 19 Dec):** peak shaving as an LP with CVXPY and HiGHS, only if the core is finished **and** 15 to 30 minute data exists. Otherwise write a short future-work note.
8. **College run (from 22 Dec):** swap in the real tariff and run scenarios on college data.

### Pitfalls
- Hourly data understates peak demand, so demand-charge savings are estimates. Say so.
- Every cost and rate has a source or is flagged `assumed`.
- Savings are projections, labelled **modelled**.

### Viva questions to prepare
What is power factor and why does it affect the bill? How is payback calculated? Net vs gross metering? Why are savings projections?

### Definition of done
Tariff model, bill function, solar function, at least four scenarios with tests, a payback ranking and a sensitivity table, all labelled modelled.
