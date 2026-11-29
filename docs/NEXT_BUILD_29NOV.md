# What to build next (repo check on Sun 29 Nov 2026)

State of `main`: starter kit, plus Dad's D1 to D7 (config models, layout loader, load rollup, circuit view, office example, tests) and Patil's README, pyproject and requirements update. 39 tests passed on a local copy once the CI fix below is applied. No commits yet from Risbud or Mahajan (their first tasks are due 1 to 2 Dec).

## Fix first (group leader, today)
1. **CI is probably red.** Patil's pyproject change removed `pythonpath = ["."]`, so plain `pytest` cannot import `urbansynq` (reproduced locally: `ModuleNotFoundError`). Add this line back under `[tool.pytest.ini_options]` in `pyproject.toml` (the pack includes a fixed file). Then check the Actions tab.
2. Copy the update pack into the repo and push: new `docs/contracts_v1.md`, `urbansynq/contracts.py`, example files in `data/`, two new tests, updated team READMEs.
3. Pin versions in `requirements.txt` (Patil's TODO in the file).

## Group leader (L1 1 Dec, L2 3 Dec)
- Read and lock `docs/contracts_v1.md`. It now matches Dad's code (solar is a node under its panel; `rollup_loads` takes diversity 0.7 and power factor 0.9 as assumed defaults).
- Build the Streamlit skeleton (L2). Dad's `app/components/circuit_view.py` already has `show_circuit(...)`, so page 2 can show the real circuit view from `data/building.example.json` now (this also does most of L6).
- Then `app/data_loader.py` (L3) with a stub that returns the example files.

## Dad (D1 to D7 done, early)
- Add a validator in `config_models.py`: the `solar` node's `capacity_kwp` must equal the top-level `solar.capacity_kwp`, with a test.
- Optional helper in `layout.py`: `scale_load(G, node_id, factor)` returning a copy of the graph. Click-to-edit and Mahajan's load-shifting scenario can then share one function.
- Prepare a one-page intake sheet for the electrical department (panels, ratings, loads, which panel the inverter feeds). Keep it in Drive. D8 starts when the real diagram arrives (21 Dec).

## Risbud (R1 1 Dec, R2 2 Dec, R3 4 Dec)
- R1: send the data request (Drive, not the repo): 12 bills, tariff category, single-line diagram, inverter export, metering type.
- R2: `urbansynq/schemas.py` (pandera) that validates `data/bills.example.csv` and `data/inventory.example.csv`, plus `data/templates/inventory_template.csv`.
- R3: `urbansynq/metrics.py`; it must reproduce the golden values (NMBE 0.595%, CV(RMSE) 3.942%).

## Mahajan (M1 2 Dec, M2 5 Dec)
- M1: `urbansynq/tariff_models.py` (Pydantic) that validates `data/tariff.example.yaml`. Replace the placeholders with your state's real tariff and fill `source_url`; set `assumed: false` only once sourced.
- M2: `urbansynq/bill.py`; the golden test is 10,000 kWh, 120 kVA, pf 0.92 on the example tariff = 132,200.
- M3 (8 Dec): `solar.py` reads capacity, tilt and azimuth from Dad's `load_config(...)` (`cfg.solar`) and the location from `cfg.building.location`.

## Patil (P1 1 Dec, P2 3 Dec, P3 5 Dec)
- Fix or confirm the pytest `pythonpath` line and that CI is green; pin `requirements.txt`; add `pytest --cov` to CI.
- P3: `tests/test_metrics.py` with the golden values. Use `pytest.importorskip("urbansynq.metrics")` until Risbud's file lands.
- Dad already wrote `tests/test_layout.py` and `tests/test_rollup.py` (your P5). Review them and add edge cases (zero loads, a panel with no rating) instead of rewriting.
- P4: `tests/test_bill.py` from the golden bill.

## Everyone
- Commit messages start with the task ID (Dad's do; keep it up). Edit only your own files. Pull before you push.
