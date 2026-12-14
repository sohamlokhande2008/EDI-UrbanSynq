# Deploying the dashboard (Streamlit Community Cloud)

Task L9. **Live URL:** (fill in after deploying)

## Before you deploy
- [ ] `requirements.txt` has pinned versions (`name==x.y.z`) for every package the app imports.
- [ ] `main` is green (ruff and pytest pass).
- [ ] The repo is public and contains **no college data**. The deployed app uses only example and BDG2 data.
- [ ] Only small data files are committed (`data/*.example.*`, `data/bdg2_processed/*.parquet`). The full BDG2 dataset must never be loaded by the app.
- [ ] You have admin access to the GitHub repository (the repo owner deploys).

## Steps
1. Open share.streamlit.io and sign in with GitHub; authorise access to the repo.
2. Create a new app: repository `sohamlokhande2008/EDI-UrbanSynq`, branch `main`, main file path **`app/Home.py`**.
3. In the advanced settings, choose Python 3.11 if offered (CI uses 3.11).
4. Deploy and wait for the build log to finish. (Button names may differ slightly; check the current page.)
5. Open all four pages and the sidebar data-source picker. Selecting a source that is not ready must show a warning, not an error.
6. Reboot the app once from its menu and check it comes back.
7. Write the URL at the top of this file and in `README.md`.

## Known limits (from Streamlit's documentation; recheck before relying on them)
- Apps with no visitors go to sleep (documented as about 12 hours) and need a moment to wake.
- Memory is limited (about 2.7 GB in the last figure I saw, dated 2024). Keep data small.

## If it fails
| Symptom | Likely cause and fix |
|---|---|
| `ModuleNotFoundError` for a library | Missing from `requirements.txt`; add it pinned and push |
| `ModuleNotFoundError: urbansynq` or `app` | Each page adds the repo root to `sys.path` at the top; check nobody removed that block |
| Build fails on a version conflict | Re-pin from a clean local environment (`pip freeze`) |
| File not found for `data/...` | The file is not committed, or is git-ignored |
| Works locally, not online | Python version differs; set the same version in advanced settings |
