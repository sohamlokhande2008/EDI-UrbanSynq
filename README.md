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

## Run the app (once app/Home.py exists)
```bash
streamlit run app/Home.py
```

## Honesty rules
1. Measured and modelled results are always labelled separately.
2. Public data validates the method; college data is the final demonstration.
3. Every assumed number is flagged `assumed`.
4. Savings are projections, not guarantees.

## Privacy
Raw college files stay out of this repository (see `.gitignore`).
The deployed app uses only anonymised or aggregated numbers.

## Git rules
One branch per task, pull request into `main`, one reviewer, CI must pass.
