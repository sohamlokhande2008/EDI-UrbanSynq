# UrbanSynq: Shared Contracts v1

**Status:** v1, **locked by the group leader on Thu 3 Dec 2026** (task L1). Reconciled on 29 Nov with the code in `main`; the tariff additions and the validators were added on 3 Dec.
**Owner:** group leader. **Change policy:** nobody else edits this file. To request a change, message the group leader with the reason. A breaking change raises the version number and the leader updates the team READMEs.
**Companion files:** `urbansynq/contracts.py` (shared types and constants) and the example files `data/bills.example.csv`, `data/inventory.example.csv`, `data/tariff.example.yaml` and Dad's `data/building.example.json` (everyone codes against these).

The aim of this document is that five people write five modules in parallel and they fit together on the first try.

---

## 1. Conventions

| Topic | Rule |
|---|---|
| Language | Python 3.11+, type hints, short docstrings, `snake_case` names |
| Energy, power | Energy in **kWh**, real power in **kW**, apparent power in **kVA**, power factor as a number from 0 to 1 |
| Money | **INR**, as floats, rounded to 2 decimals only at output |
| Emissions | kg CO2 per kWh (`emissions_factor_kg_per_kwh`) |
| Months | Strings `YYYY-MM`; one row per calendar month |
| Hourly time | Hourly timestamps, **timezone-naive local time** (BDG2 sites are local time; the college is India Standard Time) |
| Missing values | `NaN` / `None`. Never fill silently. Where a value is a guess, it is flagged `assumed` |
| Weeks per month | **52 / 12 = 4.3333** (`contracts.WEEKS_PER_MONTH`) |
| Provenance | Every table has a `source` of `real` or `assumed`; every config object has an `assumed` flag |
| Labels in outputs | **measured** (from bills or meters), **modelled** (our calculation), **assumed** (a guess or placeholder). Never mix them in one number without saying so |
| College data | Lives in `data/college/` locally, git-ignored, **never in the public repo** |

---

## 2. Data tables

### 2.1 Bills table (`bills.csv`, schema `schemas.BillsSchema`, owner Risbud)

| Column | Type | Unit | Required | Rule |
|---|---|---|---|---|
| `month` | str | `YYYY-MM` | yes | unique |
| `kwh_import` | float | kWh | yes | >= 0; energy taken from the grid |
| `kwh_export` | float | kWh | no | >= 0; energy sent to the grid (net metering) |
| `solar_generation_kwh` | float | kWh | no | >= 0; from the inverter |
| `max_demand_kva` | float | kVA | yes | >= 0 |
| `power_factor` | float | - | yes | 0 < pf <= 1 |
| `energy_charge` | float | INR | no | >= 0 |
| `demand_charge` | float | INR | no | >= 0 |
| `fixed_charge` | float | INR | no | >= 0 |
| `other_charges` | float | INR | no | may be negative (for example a power-factor incentive) |
| `total_bill` | float | INR | yes | = energy + demand + fixed + other when all are given |
| `source` | str | - | yes | `real` or `assumed` |

**Calibration note:** because the college has rooftop solar, building consumption = `kwh_import` + `solar_generation_kwh` - `kwh_export`. Calibration compares the model with **grid import plus solar generation** (see section 6).
Example: `data/bills.example.csv` (12 months, all `assumed`, consistent with the example building).

### 2.2 Inventory table (`inventory.csv`, schema `schemas.InventorySchema`, owner Risbud)

| Column | Type | Rule |
|---|---|---|
| `block` | str | the panel `id` from the building config, for example `blockA` (not a display name such as "Block A") |
| `load_type` | str | one of `lighting`, `fans`, `ac`, `computers`, `lab`, `other` (`contracts.LOAD_TYPES`) |
| `count` | int | >= 0 |
| `rating_w` | float | > 0, watts per unit |
| `hours_per_day` | float | 0 to 24 |
| `days_per_week` | float | 0 to 7 |
| `notes` | str | free text; write `assumed` for guesses |

Example: `data/inventory.example.csv` (the loads of the example building, so `block` matches its panels).

### 2.3 Hourly load table (adapters' `get_hourly_load()`)

| Column | Type | Unit | Rule |
|---|---|---|---|
| `building_id` | str | - | one id per building (BDG2 has many) |
| `timestamp` | datetime | local, naive | hourly, sorted, no duplicates per building |
| `kwh_import` | float | kWh | energy from the grid in that hour |
| `solar_kwh` | float | kWh | optional |

---

## 3. Config files

### 3.1 Building config (`building.json`, validated by `config_models.BuildingConfig`, owner Dad)

Full description with examples: `docs/config_format.md`. Extra or misspelt fields are **rejected** (typos are caught).

| Field | Type | Rule |
|---|---|---|
| `building.name` | str | |
| `building.floor_area_m2` | float, optional | > 0 |
| `building.location.lat`, `.lon` | float | required (used by `solar.py`); lat -90 to 90, lon -180 to 180 |
| `tariff_file` | str | path to the tariff YAML, for example `data/tariff.example.yaml` |
| `emissions_factor_kg_per_kwh` | float | > 0; 0.82 is a placeholder until the official figure is checked |
| `emissions_factor_assumed` | bool | default true |
| `solar` (optional object) | | `capacity_kwp` > 0, `tilt_deg` 0 to 90, `azimuth_deg` 0 to 360, `install_year` optional, `assumed` |
| `nodes` | list | at least one node |

**The college's existing solar panels are a node of type `solar`**, whose `parent` is the panel the inverter feeds. The top-level `solar` object carries the tilt, azimuth and install year that `solar.py` needs. The node's `capacity_kwp` and the top-level `solar.capacity_kwp` must match (recommended check for `config_models.py`).

| Node `type` | Required fields |
|---|---|
| `utility` | `id` (the root; exactly one) |
| `transformer` | `id`, `parent`, `rating_kva` (> 0) |
| `panel` | `id`, `parent`, `rating_kva` (> 0) |
| `solar` | `id`, `parent`, `capacity_kwp` (> 0) |
| `load` | `id`, `parent`, `load_type`, `count` (> 0), `rating_w` (> 0), `hours_per_day` (0 to 24), `days_per_week` (0 to 7) |

Every node may also carry `assumed` (default true). `load_type` is one of `lighting`, `fans`, `ac`, `computers`, `lab`, `other`.

**Validation rules (enforced by the loader, with clear messages):** unique ids, exactly one `utility` root, every `parent` exists, no cycles, every node reachable from the root, and `load` and `solar` nodes are leaves.
Examples: `data/building.example.json` and `data/building.office_example.json` (a second building loaded with no code change).

### 3.2 Tariff (`tariff.yaml`, validated by `tariff_models.Tariff`, owner Mahajan)

| Field | Type | Unit | Rule |
|---|---|---|---|
| `category` | str | - | consumer category from the regulator's order |
| `energy_charge_per_kwh` | float, or list of slabs | INR/kWh | slab form: `[{start_hour, end_hour, rate}]`, hours 0 to 24 |
| `demand_charge_per_kva_month` | float | INR/kVA/month | |
| `fixed_charge_per_month` | float | INR | |
| `pf_threshold` | float | - | for example 0.90 |
| `pf_penalty_rate` | float | fraction | see the placeholder rule in section 6 |
| `pf_incentive_rate` | float | fraction | |
| `metering` | str | - | `net`, `gross` or `unknown` |
| `source_url` | str or null | - | the regulator's order; required once `assumed` is false |
| `assumed` | bool | - | true for placeholders |
| `billing_unit` | str | - | optional, `kWh` (default) or `kVAh`; some orders bill per kVAh |
| `wheeling_charge_per_unit` | float | INR/unit | optional, default 0; a separate component in some orders |

Example: `data/tariff.example.yaml` (placeholders, **not a real tariff**). It stays unchanged because the golden tests use it. The regulator's real tariff goes in `data/tariff.regulator.yaml` with `source_url` filled.

---

## 4. Python types

Defined in `urbansynq/contracts.py`: `BillBreakdown`, `CalibrationResult`, `LoadRollup`, `ScenarioResult`, the `DataSource` protocol, and the constants `LOAD_TYPES`, `NODE_TYPES`, `SCENARIO_NAMES`, `WEEKS_PER_MONTH`, `LIMITS`. Import from there; do not redefine them.

## 5. Function signatures

| Function | File | Owner | Input to output |
|---|---|---|---|
| `nmbe(measured, simulated, p=1)` | `metrics.py` | Risbud | arrays to float (percent) |
| `cv_rmse(measured, simulated, p=1)` | `metrics.py` | Risbud | arrays to float (percent) |
| `zone_monthly_kwh(inventory_df)` | `zones.py` | Risbud | inventory table to DataFrame (`block`, `load_type`, `kwh_month`) |
| `calibrate(inventory_df, bills_df, tariff)` | `calibrate.py` | Risbud | to `CalibrationResult` |
| `load_building(path)` | `layout.py` | Dad | JSON path to `networkx.DiGraph` (node attributes = node fields) |
| `rollup_loads(G, diversity_factor=0.7, power_factor=0.9)` | `layout.py` | Dad | graph to `dict[node_id, LoadRollup]` with keys `kw`, `kwh_month`, `loading_pct` (None if the node has no rating), `overloaded` |
| `compute_bill(kwh, max_demand_kva, power_factor, tariff)` | `bill.py` | Mahajan | to `BillBreakdown` (one month) |
| `solar_hourly(capacity_kwp, lat, lon, tilt, azimuth)` | `solar.py` | Mahajan | to `pandas.Series` of kWh per hour (typical year, naive local time) |
| `apply_<scenario>(baseline, building, tariff, **params)` | `scenarios.py` | Mahajan | to `ScenarioResult` (`name` from `SCENARIO_NAMES`) |
| `payback_years(cost, annual_saving)` | `payback.py` | Mahajan | to float (years; `inf` if the saving is <= 0) |
| `rank_scenarios(results)` | `payback.py` | Mahajan | `list[ScenarioResult]` to DataFrame sorted by payback |
| `build_report(results, out_path)` | `report.py` | Patil | dict of results to PDF file |
| `validate_bills(df)`, `validate_inventory(df)` | `schemas.py` | Risbud | DataFrame to the same DataFrame, or a pandera error that lists every bad row |
| `load_config(path)` | `config_models.py` | Dad | building JSON path to `BuildingConfig` |
| `load_tariff(path)` | `tariff_models.py` | Mahajan | tariff YAML path to `Tariff` |

Every function raises `ValueError` with a plain message on bad input, and never returns silently wrong numbers.

---

## 6. Formulas fixed by the contract

These make sure everyone computes the same thing.

- **Zone energy:** `kwh_month = count * rating_w * hours_per_day * days_per_week * (52/12) / 1000`
- **Connected load:** `kw = count * rating_w / 1000`
- **Loading:** `demand_kva = kw * diversity_factor / power_factor`; `loading_pct = demand_kva / rating_kva * 100` (None if the node has no rating); `overloaded = loading_pct > 100`. The defaults, diversity 0.7 and power factor 0.9, are **assumed**; callers may override them. Solar nodes add no load. Totals roll up from the loads to each panel.
- **NMBE** = `sum(M - S) / ((n - p) * mean(M)) * 100`; **CV(RMSE)** = `sqrt(sum((M - S)^2) / (n - p)) / mean(M) * 100`. M = measured, S = simulated, p = 1 unless the standard says otherwise. A positive NMBE means the model under-predicts.
- **Guideline 14 limits** (`contracts.LIMITS`): monthly |NMBE| <= 5% and CV(RMSE) <= 15%; hourly |NMBE| <= 10% and CV(RMSE) <= 30%.
- **Calibration target:** measured = `kwh_import + solar_generation_kwh - kwh_export`; simulated = modelled building consumption. Compare month by month.
- **Bill (placeholder form, replace with the regulator's rules):** `energy = kwh * rate`; `demand = max_demand_kva * demand_rate`; `fixed = fixed_charge`; **PF adjustment** with `step = (pf - pf_threshold) / 0.01`: if `pf < threshold`, adjustment = `+ pf_penalty_rate * energy * (-step)`; if `pf > threshold`, adjustment = `- pf_incentive_rate * energy * step`. `total = energy + demand + fixed + pf_adjustment`.
- **Power-factor correction:** capacitor `kVAR = P_kw * (tan(phi1) - tan(phi2))`, where `phi = acos(pf)`.
- **CO2:** `kg = kwh_avoided * emissions_factor_kg_per_kwh`.
- **Payback:** `years = cost / annual_saving`.

---

## 7. Golden values (hand-checked; use them in tests)

| Check | Input | Expected |
|---|---|---|
| NMBE | measured [9000, 8500, 9500, 11000, 12000, 10500], simulated [9200, 8400, 9300, 10500, 12600, 10200], p=1 | **0.595 %** (about 0.6) |
| CV(RMSE) | same data | **3.942 %** (about 3.9) |
| Bill | kwh 10000, max demand 120 kVA, pf 0.92, example tariff | energy 80,000; demand 48,000; fixed 5,000; pf adjustment **-800**; total **132,200** |
| Zone energy | 10 lamps, 100 W, 10 h/day, 5 d/week | **216.67 kWh/month** |
| Loading | that load under a 50 kVA panel, called with `diversity_factor=1.0`, `power_factor=0.9` | kw 1.0; demand 1.111 kVA; **loading 2.22 %** |
| PF correction | P = 100 kW, pf 0.80 to 0.95 | **42.13 kVAR** |
| CO2 | 1000 kWh at 0.82 | **820 kg** |
| Payback | cost 400,000; annual saving 80,000 | **5.0 years** |

---

## 8. Data-source adapters

Three adapters implement `DataSource` and return the same tables, so no model code changes when the data source changes:

| Adapter | File | Owner | `is_real` | Used for |
|---|---|---|---|---|
| Synthetic | `data_sources/synthetic.py` | Risbud | False | testing with known parameters |
| BDG2 | `data_sources/bdg2.py` | Risbud | True (but not the college) | validating the method |
| College | `data_sources/college.py` | Risbud | True | the final demonstration |

The dashboard's `data_loader.py` (leader) picks one adapter. Until an adapter exists, the leader uses a stub that returns the example files.

## 9. Labelling rules

1. Anything not measured carries `assumed` in the data and is labelled in the UI and report.
2. Public data (BDG2) is described as **validation of the method**, not as results for the college.
3. Savings are always **modelled** projections (`ScenarioResult.label == "modelled"`).

## 10. File ownership

| Owner | Files |
|---|---|
| Group leader | `docs/contracts_v1.md`, `urbansynq/contracts.py`, `app/` (`Home.py`, `data_loader.py`, `pages/`), `requirements.txt` pins, releases |
| Risbud | `schemas.py`, `metrics.py`, `zones.py`, `calibrate.py`, `data_sources/*`, `scripts/*`, `data/templates/`, `data/bdg2_processed/` |
| Dad | `config_models.py`, `layout.py`, `app/components/circuit_view.*`, building example configs |
| Mahajan | `tariff_models.py`, `bill.py`, `solar.py`, `scenarios.py`, `payback.py`, `sensitivity.py`, `optimise.py`, tariff files |
| Patil | `tests/`, `.github/workflows/ci.yml`, `report.py`, `reports/`, `demo/`, repo setup |

Edit only your own files. If you need a change in someone else's file, ask the owner.

## 11. Change log

| Version | Date | Change |
|---|---|---|
| v1 draft | 2026-11-28 | First draft |
| v1 | 2026-11-29 | Reconciled with the code in `main`: solar is a node under its panel; examples live in `data/`; `rollup_loads` returns `overloaded` and takes diversity and power factor as parameters (defaults 0.7 and 0.9, assumed). Locked on 3 Dec |
| v1 locked | 2026-12-03 | Locked by the group leader. Added the optional tariff fields `billing_unit` and `wheeling_charge_per_unit`; the real tariff goes in `data/tariff.regulator.yaml` and `data/tariff.example.yaml` stays as the test fixture; validators listed in section 5; inventory `block` uses panel ids |
