# UrbanSynq: Calibrated Building Energy Model and Savings Platform

**Project report: Draft Part 1 (Chapters 1 to 5)**

Group 4, CS-J, EDI Project 1, VIT Pune
Guide: Prof. Harshada Kolekar
Team members: `[TO FILL: names and roll numbers]`
Academic year: `[TO FILL]`

> **Draft status.** Part 1 covers the problem, background, design and method. Results, testing outcomes and conclusions (Chapters 6 to 10) follow in the final report. Text marked `[TO FILL]` or `[CONFIRM]` needs input from the group or a module owner. This draft contains no results from the college building, because that data was not yet in the model when it was written.

---

## Abstract (draft, to be rewritten with results)

A building's electricity bill gives one total, but that total is made of separate charges for energy, peak demand, a fixed fee and a power-factor adjustment. UrbanSynq is a configurable Python platform that combines a building's monthly bills, a load inventory, its electrical layout (single-line diagram) and its tariff into a calibrated, interactive model. The model is calibrated against measured bills using the monthly limits of ASHRAE Guideline 14 (NMBE within ±5% and CV(RMSE) within 15%). It then tests four savings options and ranks them by simple payback: performance and self-consumption of the existing rooftop solar system, solar expansion, power-factor correction and load shifting. The method is developed and tested on synthetic and public data (Building Data Genome Project 2); the college building is the final case study. The platform keeps measured and modelled results separate, labels every assumed number, and presents savings as projections, not guarantees. `[TO FILL: one sentence with the main college result once available.]`

---

## Chapter 1: Introduction

### 1.1 Background

Institutional buildings such as college campuses pay for electricity under tariffs that charge in several ways at once. A typical monthly bill includes an energy charge for each kilowatt-hour (kWh) used, a demand charge based on the highest apparent power (kVA) drawn, a fixed monthly charge, and an adjustment that rewards or penalises the building's power factor. The person reading the bill sees a single total. The reasons it rose or fell, such as a hot month with more cooling, a new lab, or a low power factor, are not visible in that number.

### 1.2 Motivation

Deciding what to do about a bill needs two things: knowing where the energy and money go inside the building, and being able to test a change before paying for it. Staff usually have the bills, some knowledge of the equipment, and a single-line diagram of the wiring, but not a tool that connects them. UrbanSynq is built to connect them: it turns bills and layout into a model that can answer "what happens to the bill if we change this?"

### 1.3 Case study

The case study is the college building. The college already has a rooftop solar installation, so the questions are not only "should we add solar?" but also "is the existing system doing its job?" and "how do we get more value from it?" The second and third questions depend on how much of the solar energy the building uses itself (self-consumption) and how much is exported or lost.

### 1.4 Scope

UrbanSynq is software only; no hardware or sensors are used. The core scope is:

- bill calculation from a tariff,
- calibration of a load-inventory model against measured monthly bills,
- a layout model of the electrical tree with load roll-up,
- four savings scenarios with payback, and
- an interactive dashboard and a generated PDF report.

Battery optimisation, anomaly detection and forecasting are stretch items, attempted only if the core is complete.

### 1.5 Report organisation

Chapter 2 states the problem and objectives. Chapter 3 gives the background needed to follow the method. Chapter 4 describes the system design. Chapter 5 explains the methodology. The final report adds implementation, testing, results, discussion and conclusions.

---

## Chapter 2: Problem Statement and Objectives

### 2.1 Problem statement

Given a building's monthly electricity bills, a load inventory (what equipment exists and how long it runs), its electrical layout, and its tariff, build a model that reproduces the measured bills within accepted calibration limits, shows how energy and cost are distributed across the building, and estimates the cost, saving and payback of alternative actions.

### 2.2 Objectives

| ID | Objective | How it is checked |
|---|---|---|
| O1 | Compute a bill breakdown (energy, demand, fixed, power-factor adjustment, total) from usage and a tariff | Hand-checked cases and property tests |
| O2 | Calibrate the inventory model so monthly NMBE is within ±5% and CV(RMSE) within 15% | Calibration result on bills; metrics tested against hand examples |
| O3 | Represent the wiring as a tree and roll up kW, monthly kWh and loading percentage to every node | Tests on a small tree with obvious totals |
| O4 | Evaluate four scenarios and rank them by payback, with assumptions listed | Scenario tests and output dictionary contract |
| O5 | Provide an interactive dashboard and a PDF report that keeps measured, modelled and assumed values separate | Generated report and demo |
| O6 | Deploy the app within free hosting limits, with no raw college data in the public repository | Deployment check and repository review |

### 2.3 Scope and non-goals

The project does not install or read from any hardware, does not guarantee savings, and does not replace a professional energy audit. Battery optimisation, anomaly detection and forecasting are outside the core scope.

### 2.4 Honesty rules

Four rules apply to every chapter, figure and result:

1. Measured and modelled results are always labelled and presented separately.
2. Public data validates the method; the college data is the final demonstration.
3. Every number that was not measured is flagged `assumed`, in the data and in the output.
4. Savings are projections, not guarantees.

---

## Chapter 3: Background and Related Work

### 3.1 Tariff structure

The tariff is described by an energy charge per kWh (a single rate or time-of-day slabs), a demand charge per kVA per month, a fixed monthly charge, and power-factor parameters: a threshold, a penalty rate and an incentive rate. It also records whether metering is net or gross. The monthly bill is the sum of the energy charge, demand charge, fixed charge, power-factor adjustment and any other charges.

The tariff rates used during development are example values and are flagged `assumed`. The college's actual tariff category and rates must be taken from the distribution company's tariff order and bills `[TO FILL: tariff category, order reference and date]`.

### 3.2 Power factor and kVA demand

Real power (kW) does useful work; apparent power (kVA) is what the supply system must deliver. They are related by power factor (PF):

> kVA = kW / PF

For the same real load, a lower power factor means higher kVA. Because the demand charge is based on kVA, and many tariffs also adjust the bill for power factor, correcting power factor (for example with capacitors) can reduce cost without reducing the energy used. This is the basis of the power-factor correction scenario.

### 3.3 Model calibration and ASHRAE Guideline 14

A building model built from an equipment inventory is only an estimate. It is calibrated by adjusting uncertain inputs until its output matches measured data. ASHRAE Guideline 14 defines two statistics for judging the match, where M is the measured value, S the simulated value, n the number of data points and p a correction for fitted parameters (usually 1; to be checked against the standard):

> NMBE = Σ(M − S) / ((n − p) × mean(M)) × 100
>
> CV(RMSE) = √( Σ(M − S)² / (n − p) ) / mean(M) × 100

NMBE measures overall bias; positive and negative errors can cancel. CV(RMSE) measures the typical size of the error, so it catches errors that NMBE hides. The accepted limits are:

| Data interval | NMBE | CV(RMSE) |
|---|---|---|
| Monthly | within ±5% | within 15% |
| Hourly | within ±10% | within 30% |

A short worked example shows the calculation. Take five measured values M = [80, 90, 100, 110, 120] with mean 100 and simulated values S = [72, 84, 100, 110, 120], with p = 1. The differences M − S are [8, 6, 0, 0, 0], with sum 14 and sum of squares 100. Then NMBE = 14 / (4 × 100) × 100 = 3.5%, and CV(RMSE) = √(100 / 4) / 100 × 100 = 5.0%. This example is also used as an automated test in the project.

### 3.4 Public benchmark data

Building Data Genome Project 2 (BDG2) is a public collection of hourly energy-meter data from many buildings. It is used here to develop and validate the method before college data is available, so the pipeline does not depend on one building's data. Results from BDG2 demonstrate that the method works; they are not results for the college. `[TO FILL: full citation, checked against the source.]`

### 3.5 Solar modelling and self-consumption

Photovoltaic output is estimated with pvlib, a standard open-source library, using typical-year weather data from PVGIS, which is free. The model needs the system capacity (kWp), location, tilt and azimuth. For a building with existing solar, three quantities matter: how much the system generates, how much the building uses directly (self-consumption), and how much is exported or lost. Missing or assumed solar parameters are flagged `assumed`. `[TO FILL: citations for pvlib and PVGIS, checked against the sources.]`

### 3.6 Related tools and papers

`[TO FILL: three to five sources. Suggested search terms: "building energy model calibration ASHRAE Guideline 14", "utility bill disaggregation", "power factor correction payback institutional building", "rooftop solar self-consumption campus". For each source write two sentences: what it did, and how UrbanSynq differs. Cite only sources the group has actually opened.]`

---

## Chapter 4: System Design

### 4.1 Architecture and data flow

```
 data sources              validation            model                 outputs
 ───────────              ──────────            ─────                 ───────
 synthetic   ┐
 BDG2        ├─► adapter ─► schemas ─► zones ─► calibrate ─► scenarios ─► dashboard
 college     ┘   (same         (pandera,  layout   bill         payback     report (PDF)
                  interface)    Pydantic)  solar
```

Every data source is read through the same adapter interface. Model code does not know which source it is using, so the final switch from public data to college data needs no change to the model.

### 4.2 Data-source adapter

The adapter exposes the same methods for synthetic, BDG2 and college data: `get_bills()`, `get_inventory()`, `get_hourly_load()`, `get_building()` and `get_tariff()`, plus a `name` and an `is_real` flag. `is_real` is false for synthetic or assumed data, and the report uses it to label results.

### 4.3 Data contracts

All modules share fixed table and file formats, which allows five people to work in parallel.

**Bills table.** `month` (YYYY-MM), `kwh_import`, `kwh_export` (optional), `solar_generation_kwh` (optional), `max_demand_kva`, `power_factor`, `energy_charge`, `demand_charge`, `fixed_charge`, `other_charges`, `total_bill`, `source` (`real` or `assumed`).

**Inventory table.** `block`, `load_type` (lighting, fans, ac, computers, lab, other), `count`, `rating_w`, `hours_per_day`, `days_per_week`, `notes`.

**Tariff and building configuration.** The tariff is a YAML file and the building a JSON file, each validated by a Pydantic model. The building file describes the electrical tree as nodes (utility, transformer, panel, load) with parent links and ratings.

Tables are validated with pandera and configuration with Pydantic, so wrong or missing data fails early with a clear message.

### 4.4 Tool stack

| Layer | Tool | Reason |
|---|---|---|
| Language | Python 3.11+ | Familiar, strong data ecosystem |
| Tables | pandas | Main data handling |
| Large public data | DuckDB, PyArrow (Parquet) | BDG2 is large; prepared offline, small files shipped |
| Validation | pandera, Pydantic v2 | Early, clear errors for tables and configuration |
| Numerics | NumPy, SciPy (`least_squares`) | Standard and sufficient for calibration |
| Solar | pvlib, PVGIS weather | Standard PV model, free weather |
| Layout | NetworkX | Wiring is a tree |
| Dashboard | Streamlit, Plotly | Fastest path to an interactive Python app, free hosting |
| Reports | ReportLab, Matplotlib | Pure-pip installs, few dependencies |
| Testing | pytest, pytest-cov, Hypothesis | Hand-checked cases plus property tests |
| Code quality | Ruff | Fast linting |
| CI | GitHub Actions | Runs checks on every push |
| Hosting | Streamlit Community Cloud | Free; needs code in GitHub and a pinned `requirements.txt` |

Versions are pinned in `requirements.txt` `[CONFIRM: final pinned versions]`.

### 4.5 Engineering process

Each task is developed on its own Git branch and merged to `main` through a pull request with one reviewer, and the CI workflow must pass first. CI runs Ruff and pytest on every push. The Git history records who changed what, and each member is assessed individually from it.

---

## Chapter 5: Methodology

### 5.1 Data plan

Development follows a "college data last" plan. Until mid-December the model is built and tested on synthetic data and BDG2, with an example tariff and example layout, all flagged `assumed`. The model is then frozen (version tag v0.2, Fri 18 Dec). From Mon 21 Dec, college bills, load inventory, layout, tariff and inverter export are loaded through the adapter, with no change to model code. Final calibration and scenarios on college data are completed by Wed 23 Dec. If college data has not arrived by Mon 21 Dec, the final demonstration uses BDG2 with a representative layout and public tariff, clearly labelled `assumed`.

Raw college files may be sensitive and stay out of the public repository (listed in `.gitignore`); the deployed app uses only anonymised or aggregated numbers.

### 5.2 Bill computation

The bill engine takes energy used (kWh), maximum demand (kVA), power factor and a tariff, and returns a breakdown:

> total = energy charge + demand charge + fixed charge + power-factor adjustment

with energy charge = kWh × rate and demand charge = kVA × rate per kVA. The power-factor adjustment is positive for a penalty and negative for an incentive `[CONFIRM: exact rule and sign convention with the owner of bill.py]`.

*Worked example (example tariff, assumed).* With an energy rate of Rs 8 per kWh, a demand rate of Rs 400 per kVA and a fixed charge of Rs 1,000, a month with 10,000 kWh and 100 kVA gives 80,000 + 40,000 + 1,000 = Rs 121,000, with no power-factor adjustment. This case is also an automated test.

### 5.3 From inventory to monthly energy, and calibration

Each row of the load inventory gives connected power and an operating pattern. Monthly energy for a row is:

> kWh per month = count × rating (kW) × hours per day × days per week × weeks per month

`[CONFIRM: weeks-per-month conversion used by zones.py, for example 52/12.]` Summing rows by block and load type gives the zone energy table.

An uncalibrated inventory is only an approximation: ratings differ from actual draw, and hours are estimates. Calibration therefore fits scale factors per load type that bring the simulated monthly energy as close as possible to the measured bills, using least-squares fitting (SciPy `least_squares`) `[CONFIRM: factor bounds and which loads are fitted]`. The result reports NMBE and CV(RMSE) against the ASHRAE monthly limits in Section 3.3. A calibration outside the limits is reported as failing; the report does not hide it.

### 5.4 Layout roll-up

The building's wiring is stored as a directed tree: utility, transformer, main panel, sub-panels and loads. Each load has connected power (count × rating in kW). Each parent node's value is the sum of its children's values, computed from the leaves upward, for connected kW and monthly kWh. Loading percentage compares a node's kW with its rating:

> loading % = kW / rating (kVA) × 100 `[CONFIRM: power-factor assumption with the layout owner]`

*Worked example.* A main panel rated 50 kVA feeds two sub-panels, one with 3 kW of lights and fans and one with a 6 kW air-conditioner load. The main panel carries 9 kW, so its loading is 9 / 50 = 18%. This tree is the basis of the layout test.

### 5.5 Scenarios

Each scenario starts from the calibrated baseline and returns the same set of outputs: new monthly energy, new maximum demand, new bill, annual saving, CO₂ saved and a list of assumptions.

| Scenario | What changes | Main assumption to state |
|---|---|---|
| Existing solar: performance and self-consumption | Compare expected generation with recorded generation and export | Weather year (typical-year data), inverter data quality |
| Solar expansion | Extra capacity (kWp) reduces imported energy | Same tilt and azimuth, available roof area, cost per kWp |
| Power-factor correction | Higher power factor lowers kVA for the same kW, and removes any penalty | Target power factor, cost of capacitor bank |
| Load shifting | Part of a load moves to cheaper or lower-demand hours | Fraction of load that can move, tariff slabs |

CO₂ saved uses an emissions factor in kg per kWh. The value 0.82 is a placeholder flagged `assumed` until replaced with the official figure `[TO FILL: official source]`.

### 5.6 Payback and ranking

Simple payback is the cost divided by the annual saving:

> payback (years) = cost / annual saving

For example, a measure costing Rs 400,000 that saves Rs 80,000 a year has a payback of 5 years. Scenarios are ranked by payback, shortest first, and a scenario with no saving is shown as having no payback. Simple payback ignores the time value of money, maintenance and equipment ageing; these limits are stated in Chapter 9. Costs and savings are projections based on assumed inputs, not guarantees.

### 5.7 Validation approach

Correctness is checked at three levels:

1. **Hand-checked cases** with round numbers that can be verified with a calculator (the NMBE and CV(RMSE) example, a bill example, a small layout tree, and payback of 400,000 / 80,000 = 5 years).
2. **Property-based tests (Hypothesis)** that check rules which must hold for any valid input, for example that the bill total is never negative, that doubling the energy never lowers the energy charge, and that correcting power factor never increases cost.
3. **Calibration against ASHRAE Guideline 14**, which judges whether the model reproduces the measured bills well enough to trust its savings estimates.

Tests run automatically on every push through continuous integration. Results of this validation are reported in Chapter 7.

---

## Sources to cite (to be opened and checked before use)

The group should read each source and write the citation in the department's required format. Do not cite a source that has not been opened.

- ASHRAE Guideline 14, *Measurement of Energy, Demand, and Water Savings*: NMBE, CV(RMSE) and limits. Confirm the edition and the exact definition of *p*.
- Building Data Genome Project 2 dataset and its data descriptor paper. Confirm authors, year and journal from the dataset page.
- pvlib python documentation and its software paper.
- PVGIS (European Commission Joint Research Centre) documentation for typical-year weather data.
- The state electricity distribution company's tariff order and the college's electricity bills, for tariff category and rates.
- Official source for the grid emissions factor (kg CO₂ per kWh) for the relevant year.
- Documentation for pandera, Pydantic, NetworkX, SciPy, ReportLab, Streamlit and Hypothesis, where the report describes how each is used.

## Open items before Part 1 is final

- [ ] Team names, roll numbers and academic year on the title page
- [ ] Tariff category, order reference and rates (Section 3.1)
- [ ] All `[CONFIRM]` items checked with module owners (Sections 5.2 to 5.4)
- [ ] Related-work paragraph written from sources the group has read (Section 3.6)
- [ ] Citations written in the required format
- [ ] Figures: architecture diagram (Section 4.1) redrawn cleanly, single-line diagram example (Section 5.4)
- [ ] Proofread by one member who did not write it
