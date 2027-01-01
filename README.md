# UrbanSynq

Configurable Python platform that turns a building's electricity bills and single-line
diagram into a calibrated, interactive model, then tests savings options (solar,
power-factor correction, load shifting) with payback. No hardware is used.

Group 4, CS-J, EDI Project 1, VIT Pune. Guide: Prof. Harshada Kolekar.

## Team
| Role | Member |
|---|---|
| Testing, report and demo (repo, CI, tests, report) | Soham Rajesh Patil |
| Data and calibration | Soham Risbud |
| Layout and circuit view | Soham Dad |
| What-if simulator | Soham Mahajan |
| Group leader: dashboard and integration | Soham Lokhande |

## Setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

## Run checks
```bash
ruff check .
pytest --cov=urbansynq
```

## Run the app
From the repo root:
```bash
python -m uvicorn web.server:app --host 127.0.0.1 --port 8502
```
Open http://127.0.0.1:8502 for the UrbanSynq web workspace. It includes BDG2
hourly diagnostics, calibration, the Three.js circuit twin, scenarios and the
held-out benchmark. The earlier dashboard is available at `/legacy`.
See `webapp/README.md` for the portable build and data assumptions.

For the Streamlit app:
```bash
streamlit run app/Home.py
```
Only the `example` data source works for now; the others show a "not ready yet" message.

## Honesty rules
1. Measured and modelled results are always labelled separately.
2. Public data validates the method; college data is the final demonstration.
3. Every assumed number is flagged `assumed`.
4. Savings are projections, not guarantees.

## Privacy
Raw college files stay out of this repository (see `.gitignore`).
The deployed app uses only anonymised or aggregated numbers.

## Git rules
Use GitHub Desktop. Fetch/Pull before you start, edit only the files you own, commit with the task ID in the message (for example `R3: add metrics`), then push to `main`. A task counts as submitted when its file is pushed by its date. If the automatic check turns red after your push, fix it the same day. Never commit college data. Details: `docs/GIT_WORKFLOW.md`.

## Documentation
| File | What it is |
|---|---|
| `docs/contracts_v1.md` | Locked data tables, formulas, function signatures and golden test values (the authority) |
| `docs/CURRENT_STATUS.md` | What is built, what is pending, open problems |
| `docs/TECHNICAL_DECISIONS.md` | Why the code is the way it is |
| `docs/TASK_LOG.md` | Important changes by date |
| `docs/team_readmes/` | One brief per role |
| `docs/config_format.md` | Building config format |

