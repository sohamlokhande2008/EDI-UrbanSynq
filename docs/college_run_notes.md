# College data run: notes (task L8)

Fill this in while running the dashboard on college data. Raw college files stay in `data/college/` (git-ignored). **Do not paste bills, names or phone numbers here.**

## Inputs received
| Item | Received (date) | From | Complete? | Notes |
|---|---|---|---|---|
| Bills (12 months wanted) | | | | months covered: |
| Tariff category and order | | | | per kWh or per kVAh? |
| Single-line diagram | | | | |
| Load inventory (blocks surveyed) | | | | |
| Rooftop solar details and inverter export | | | | metering: net or gross? |

## Steps
1. Put the files in `data/college/` (bills, inventory, `building.college.json`).
2. Validate: `validate_bills`, `validate_inventory`, `load_config`, `load_tariff` pass with no errors.
3. Switch the dashboard source to `college` (needs the college adapter, task R9, and the loader change, task L3b).
4. Run calibration; record the result below.
5. Run each scenario; compare with Mahajan's `reports/scenarios_college.md`.
6. Check every page shows only the labels it should (measured, modelled, assumed).

## Results (copy from the app or reports)
- Months used: ____   Calibration monthly NMBE: ____ %   CV(RMSE): ____ %   Within limits (+/-5%, 15%)? ____
- Biggest block by consumption: ____   Panels over rating: ____
- Scenario table: see `reports/savings_summary.csv`.

## Problems and fixes
| Problem | Fix | Who |
|---|---|---|

## Decisions
- Fallback used (representative layout plus BDG2)? yes / no. Reason: ____
- Assumptions still in place (diversity factor, power factor, emissions factor, tariff rows): ____
