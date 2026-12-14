# Technical decisions

Short record of choices that shape the code. Contracts (fields, formulas, signatures) live in `docs/contracts_v1.md`; do not repeat them here. "In code" says whether the repo already reflects the decision (checked 6 Dec 2026, `main` at `299fc84`).

| # | Decision | Why | In code? |
|---|---|---|---|
| 1 | **No hardware** (ESP32 and sensors dropped). Inputs are bills, tariff, single-line diagram, load inventory | Removes delivery risk and cost; matches what every institution already has | Yes, nothing hardware-related exists |
| 2 | **College data comes last.** Build and test on synthetic data and public BDG2 data, then plug in college data through one adapter interface (`DataSource` in `urbansynq/contracts.py`) | The college may hand data over late; the model must not wait for it | Interface defined; only the `example` source works in `app/data_loader.py`; adapters not written |
| 3 | **Public BDG2 data validates the method; the college building is the final demonstration** | Honest framing: BDG2 is North America and Europe, hourly kWh only, no layouts or kVA | Planned (`scripts/prepare_bdg2.py` not written) |
| 4 | **Measured / modelled / assumed labels everywhere**; example data flagged `assumed`; savings are projections | Evaluators must be able to tell evidence from estimates | Yes: `source` and `assumed` fields, banner in `app/ui.py` |
| 5 | **Existing rooftop solar is a node of type `solar` under the panel it feeds**; top-level `solar` block holds tilt, azimuth, install year; capacities must match | Matches how the circuit is drawn and how Dad implemented it; contract was changed to fit the code | Yes (`config_models.py`, tested) |
| 6 | **Diversity factor 0.7 and power factor 0.9 are assumed defaults, passed as parameters** to `rollup_loads`, not stored in the config | Simple; callers (and sensitivity runs) can override | Yes (`layout.py`) |
| 7 | **Validation split:** Pydantic v2 for config and tariff (`extra="forbid"`, typos rejected); pandera for tables (bills, inventory) | Fail early with clear messages | Yes (`config_models.py`, `tariff_models.py`, `schemas.py`) |
| 8 | **Example files live in `data/`** (`*.example.*`), not `data/examples/` | Teammates already put them there | Yes |
| 9 | **`data/tariff.example.yaml` stays a fixed test fixture** (golden bill 132,200); the real tariff goes in **`data/tariff.regulator.yaml`** | Replacing the example's numbers would break the golden test | Yes (file exists; contents unverified) |
| 10 | **Tariff model has two optional fields, `billing_unit` (kWh or kVAh) and `wheeling_charge_per_unit`**, defaults keep old behaviour | Some Maharashtra orders bill per kVAh and list wheeling separately | Fields exist; `bill.py` does not exist yet, so unused |
| 11 | **Dashboard: Streamlit + Plotly**, multipage via `app/pages/`; circuit view is custom SVG/JavaScript embedded with `st.components.v1.html`; all data access goes through `app/data_loader.py` | Fastest interactive Python app for students; free hosting; prototype already existed | Yes |
| 12 | **Pages add the repo root to `sys.path` at the top** (`noqa: E402`) | `streamlit run app/Home.py` only puts `app/` on the path; avoids requiring an install to run the app | Yes (every page). `pip install -e .` installs `urbansynq*` only |
| 13 | **Calibration approach:** SciPy `least_squares`, against grid import plus solar generation, with a synthetic-data self-test first; Guideline 14 limits (monthly NMBE +/-5%, CV(RMSE) 15%; hourly +/-10%, 30%) | Bills can be matched for the wrong reasons; the self-test guards against that | Constants in `contracts.py`; `calibrate.py` and `metrics.py` not written |
| 14 | **Big public data handled offline** with DuckDB and Parquet; the deployed app ships only small processed files | Streamlit Community Cloud has limited memory (per its docs, about 2.7 GB as of Feb 2024; recheck) | Planned |
| 15 | **Stretch only:** battery peak shaving with CVXPY + HiGHS (SciPy `linprog` fallback), SALib sensitivity, scikit-learn anomaly detection (needs interval data) | Keep core scope achievable by 25 Dec | In `requirements-optional.txt` only; nothing implemented |
| 16 | **Reports:** ReportLab + Matplotlib | Pure-pip installs, no browser or GTK dependency | Dependency listed; `report.py` not written |
| 17 | **Git workflow for beginners:** GitHub Desktop, push to `main`, each person edits only their own files, task submitted when pushed by its board date | Team is not fluent in Git; file ownership keeps conflicts rare | Documented in `docs/GIT_WORKFLOW.md`; **`README.md` still describes branches and PRs** |
| 18 | **Public repo, private college data:** `data/college/*` git-ignored, deployed app shows anonymised numbers only | Repo is public; college files may be sensitive | Yes for `data/college/`; no wider pattern (see CURRENT_STATUS issue 9) |
| 19 | **Quality gates:** ruff (rules E, F, I, B, line length 100), pytest with `pythonpath = ["."]`, Python 3.11+ | Keeps five contributors consistent; plain `pytest` needs the path line | Yes (`pyproject.toml`, `.github/workflows/ci.yml`) |
| 20 | **Shared types in `urbansynq/contracts.py`** (`BillBreakdown`, `CalibrationResult`, `ScenarioResult`, `LoadRollup` TypedDict, `DataSource`); scenarios return `ScenarioResult` | One definition everyone imports | Yes; only `LoadRollup`-shaped data is used so far |
| 21 | **Scenario functions take `baseline` = the bills table (contract 2.1), the building config and the tariff.** Netting is month by month; banking of units between months is ignored; export credit `export_rate_per_kwh` defaults to 0 (assumed) unless metering is net | Keeps scenarios simple and tied to the contract tables | Yes in Mahajan's `scenarios.py`, but the file is not yet in `urbansynq/` |
| 22 | **Temporary `pytest.importorskip` guards** in `tests/test_metrics.py` and `tests/test_bill.py` until `metrics.py` and `bill.py` are in place; remove them once the modules land | Lets `main` stay green while modules arrive | Prepared, not yet pushed |

## Open or reversible
- Streamlit and the other libraries are **unpinned**; pin before deploying. A different dashboard framework was not compared in depth (no reliable independent comparison found); revisit only on performance problems.
- Whether energy is billed per kWh or per kVAh for the college is unknown; decision 10 depends on the real bill.
- Whether CI's plain `pandera` install matches local `pandera[pandas]`: checked only in a clean Python 3.12 environment (schema, tariff and config tests pass), not on the CI runner.
