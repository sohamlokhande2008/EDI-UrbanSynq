# UrbanSynq

A configurable Python platform that turns a building's electricity bills and electrical layout (single-line diagram) into a calibrated, interactive model. It shows where energy and money go and tests savings options (existing-solar performance, solar expansion, power-factor correction, load shifting) with payback.

Group 4, CS-J, EDI Project 1, VIT Pune. Guide: Prof. Harshada Kolekar. No hardware is used.

## Status
Early development (December 2026). Work uses synthetic data and public hourly data (BDG2) first; college data is added last through a data-source adapter. See `docs/contracts_v1.md`.

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest
streamlit run app/Home.py
```
Optional stretch tools (battery optimisation, sensitivity, ML): `pip install -r requirements-optional.txt`.

## Repository layout
```
urbansynq/      core library (schemas, metrics, calibration, layout, bill, solar, scenarios, payback, report)
  data_sources/ synthetic, BDG2 and college adapters (same interface)
app/            Streamlit dashboard (Home.py, pages/, components/)
scripts/        data preparation and baseline scripts
tests/          pytest tests
data/           templates and small processed files only
docs/           contracts, format notes, team READMEs
reports/        validation and results reports
```

## Rules
- Use GitHub Desktop. Fetch/Pull before you start, edit only the files you own, commit with your task ID in the message, push to `main`. A task is submitted when its file is pushed to `main` by the date on the task board. See `docs/GIT_WORKFLOW.md`.
- **No college data in this public repo** (bills, layout, inventory, tariff files from the college). Keep them in `data/college/` locally; they are git-ignored.
- Never commit large raw datasets (GitHub rejects files over 100 MB). BDG2 is prepared into small Parquet files with `scripts/prepare_bdg2.py`.
- Anything not measured is labelled `assumed`. Measured and modelled results are always labelled separately.
- Check the BDG2 licence before redistributing any of its data.

## Team
Roles: Data and calibration | Layout and circuit view | What-if simulator | Testing, report and demo | Group leader: dashboard and integration. Each member's README is in `docs/team_readmes/`.
