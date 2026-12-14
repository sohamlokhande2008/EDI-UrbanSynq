# Task log

Important changes only, newest last. Dates are 2026. Source: repo history (`git log`) plus planning work done outside the repo. For the plan itself see the task board (not in the repo) and `docs/CURRENT_STATUS.md`.

## Planning (outside the repo)
- **Scope settled:** UrbanSynq as a bills-and-layout platform with no hardware; college data last; existing rooftop solar built into the questions; exams to 28 Nov, so the main build runs 1 to 25 Dec (26 to 31 Dec buffer).
- **Documents produced for the team:** four role READMEs (`docs/team_readmes/`), the task board (50 tasks), a data-request letter, the review-day deck and FF 180 forms (kept by the leader, not in the repo).
- **Calibration limits and tool stack chosen** after research (see `docs/TECHNICAL_DECISIONS.md`).

## Repo history
| Date | Who | Change |
|---|---|---|
| 27 Nov | Leader | Starter kit: folder layout, CI (ruff + pytest), `.gitignore`, README, requirements files |
| 29 Nov | Dad | D1 to D7: example and office building configs, Pydantic config models, `load_building`, `rollup_loads`, circuit view with click-to-edit loads, tests |
| 29 Nov | Patil | README, `pyproject.toml`, `requirements.txt` upload; this **removed `pythonpath = ["."]`**, so plain `pytest` could not import the package (CI would fail) |
| 29 Nov | Leader | Added `contracts.py`, the contracts document, `data/*.example.*`, new tests; **restored the `pythonpath` line** |
| 30 Nov | Leader | Deleted duplicate root files (`contracts.py`, `contracts_v1.md`); README team table revised |
| 1 Dec | Leader | **Streamlit skeleton:** Home, Baseline, Circuit view, What-if shell, `data_loader.py`, `ui.py`, page tests |
| 1 Dec | `soham2-dev` (presumed Mahajan) | First tariff upload (M1), but at the repo root |
| 2 Dec | `sohamrizzbood` (presumed Risbud) | R2: `urbansynq/schemas.py` (pandera), inventory template, blank data-request letter `docs/data_request.pdf`; also stray root files |
| 3 Dec | Leader | Moved files into place (tariff model, tests, `data/tariff.regulator.yaml`, templates); data loader now validates with Risbud's schemas and Mahajan's model; **contracts locked** |
| 3 Dec | Patil | Uploaded a richer CI workflow as `ci (1).yml` (cache, coverage) |
| 4 Dec | Dad | `config_models.py` now checks the solar node capacity matches the `solar` block |
| 6 Dec | Leader | Deleted the stale root `docs_contracts_v1.md` and the duplicate `ci (1).yml` (the original `ci.yml` remains) |
| 6 Dec | Patil | P3: `tests/conftest.py` and `tests/test_metrics.py`; imports `urbansynq.metrics`, which is not in the repo, so **pytest fails at collection and ruff reports an import-order error** (first red state of `main` found) |
| 7 to 8 Dec | Leader | "Updated files" and "Updated readmes" commits (`d6d1b7f`, `4d2e316`) |
| 9 Dec | Patil | `tests/test_bill.py` (hand-checked cases and Hypothesis property tests); imports `urbansynq.bill`, not in place, so a second collection error |
| 10 Dec | `soham2-dev` (presumed Mahajan) | Uploaded `bill.py`, `solar.py`, `scenarios.py` (6 scenarios), `payback.py`, `sensitivity.py`, `test_scenarios.py`, `payback_example.md`, `battery_future_work.md`, `solar_example.ipynb`, **all at the repo root** |

## Decisions that changed during the work
- **Solar modelling:** contract changed from a `connected_to` field to a `solar` node under its panel, to match Dad's code (29 Nov).
- **Tariff files:** real tariff separated into `data/tariff.regulator.yaml`; the example file stays fixed for golden tests (3 Dec).
- **Git workflow:** simplified from branches and pull requests to push-to-`main` with file ownership (30 Nov). `README.md` was not updated to match.
- **Inventory `block` column:** must be a panel id, not a display name (3 Dec). The template still uses "Block A".

## Planning change (9 Dec)
- BDG2 training and validation now due **23 Dec**; real campus test by **31 Jan 2027**; 52-file schedule (`UrbanSynq_Files_To_Submit_v2.xlsx`, outside the repo).

## Session close (11 Dec)
- Verified on a copy of `main` at `299fc84`: ruff clean, 74 tests pass; `pip install -e .` works; real Streamlit server starts and reports healthy. At `c793ada` (7 Dec): pytest fails at collection and ruff reports one error because of `tests/test_metrics.py`; with that file excluded, 74 pass and ruff is clean.
- On a scratch copy with Mahajan's files moved into place and the two tests guarded: ruff clean, 98 passed, 1 skipped. Patil's metrics tests also pass against a contract-formula `metrics.py` (scratch, not delivered).
- Status documents refreshed. No working source code was changed to do it.
- Not verified: GitHub Actions result (page unreadable), whether the data request was sent, whether the regulator tariff numbers are right.
