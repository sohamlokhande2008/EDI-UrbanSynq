# Current status

**As of Fri 11 Dec 2026, `main` at `29c04b6`.** Written from the actual repo (files, tests, history), not from plans.
Read next: `README.md` (setup), `docs/contracts_v1.md` (locked contracts, the authority), `docs/GIT_WORKFLOW.md`, `docs/team_readmes/`, `docs/TECHNICAL_DECISIONS.md`, `docs/TASK_LOG.md`.
The schedule and file list (`UrbanSynq_Files_To_Submit_v2.xlsx`, 52 files) is **not in the repo** (`*.xlsx` is git-ignored); the group leader keeps it.
**Targets:** BDG2 training and validation done, model frozen (`v0.2`) by **Wed 23 Dec**; real campus test by **31 Jan 2027**.

**Project:** UrbanSynq turns a building's bills and single-line diagram into a calibrated, interactive model and tests savings (existing rooftop solar, power-factor correction, load shifting). Group 4, CS-J, EDI Project 1. No hardware. College data arrives last.

## How to verify
```bash
pip install -r requirements.txt -r requirements-dev.txt && pip install -e .
ruff check . ; pytest -q ; streamlit run app/Home.py      # from the repo root
```
**Result on `main` as it stands: failing.** `pytest` stops at collection (`tests/test_metrics.py`, `tests/test_bill.py`) and ruff reports 6 errors, all in those two files. On a scratch copy with Mahajan's root files moved into place and the two tests guarded and lint-fixed: ruff clean, 98 passed, 1 skipped (metrics). GitHub Actions was not readable; expect red.

## Implementation state
| Area | State | Notes |
|---|---|---|
| config_models, layout, circuit view | Done (Dad) | solar node under its panel; `rollup_loads(diversity 0.7, pf 0.9)` assumed defaults |
| schemas.py (pandera) | Done (Risbud) | `validate_bills`, `validate_inventory` |
| tariff_models.py, contracts.py | Done | |
| App: Home, Baseline, Circuit view, What-if shell, data_loader, ui | Done (skeleton) | Only the `example` source works |
| **bill, solar, scenarios (6), payback, sensitivity** (Mahajan) | **Written but in the wrong place** | Uploaded 10 Dec at the **repo root**, with `test_scenarios.py`, `payback_example.md`, `battery_future_work.md`, `solar_example.ipynb`. Not importable as `urbansynq.*` until moved. Once moved, Patil's bill tests and Mahajan's scenario tests pass |
| **Not started** | | `metrics.py`, `zones.py`, `calibrate.py`, `report.py`; adapters `data_sources/{synthetic,bdg2,college}.py`; `scripts/prepare_bdg2.py`, `scripts/baseline.py`; `data/bdg2_processed/` is empty |

## Data state
Example files are placeholders (`assumed`). `data/tariff.regulator.yaml` is unverified (energy 2.50, demand 300, fixed 0, pf rates 0; kWh vs kVAh and category unchecked). College data not received (target: bills and diagram by 15 Jan). `docs/data_request.pdf` is a blank letter; whether it was sent is unknown.

## Unresolved issues and dependencies
0. **`main` is red.** Causes: (a) `urbansynq/metrics.py` (Risbud, R3, due 4 Dec) does not exist; (b) 6 ruff errors in Patil's `test_bill.py` and `test_metrics.py`; (c) Mahajan's files sit at the repo root. Fix: move his files (`bill.py payback.py scenarios.py sensitivity.py solar.py` to `urbansynq/`, `test_scenarios.py` to `tests/`, the two `.md` to `docs/`, the notebook to `notebooks/`); replace the two test files with the guarded, lint-fixed versions (they skip until `metrics.py` exists); Risbud pushes `metrics.py` (API: `nmbe`/`cv_rmse(measured, simulated, p=1)`, percent, list/ndarray/Series, `ValueError` on length mismatch or zero mean).
1. `requirements.txt` unpinned (needed to deploy).
2. Tariff numbers unverified (see Data state); `bill.py` is only as right as `tariff.regulator.yaml`.
3. `data/templates/inventory_template.csv` uses "Block A", not panel ids.
4. Circuit-view cost is still a flat Rs 8/kWh until Dad swaps in `compute_bill`.
5. `.gitignore` protects only `data/college/*`.
6. Dashboard wiring pending: Baseline needs `zones.py` (page already shows zones when it exists); What-if page needs a wiring decision (scenarios take `baseline` = bills table, building config, tariff).
7. College data adapter: no agreed factory name (proposal: each adapter module exposes `get_source()`), and `show_circuit` takes a file path while `DataSource.get_building()` returns a config object. Decide before the 18 Jan loader task.
8. Chain: `metrics.py` blocks calibration, BDG2 preparation blocks validation, college data blocks the final run and report.
9. Stale: `docs/NEXT_BUILD_29NOV.md`.
