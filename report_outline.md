# UrbanSynq Project Report: Outline

**Project:** UrbanSynq, a configurable Python platform that turns a building's electricity bills and electrical layout into a calibrated, interactive model
**Group:** Group 4, CS-J, EDI Project 1, VIT Pune
**Guide:** Prof. Harshada Kolekar
**Outline owner:** Soham Rajesh Patil (Testing, report and demo)
**Status:** outline and draft part 1 due Sat 19 Dec; final report due Fri 25 Dec (`docs/UrbanSynq_Project_Report.pdf`)

Placeholders in square brackets, such as `[TO FILL]`, are for facts only the group or a module owner can supply. Nothing in the report may present modelled numbers as measured, and every assumed number must be labelled `assumed`.

---

## How the report is organised

| Part | Chapters | Draft due |
|---|---|---|
| Front matter | Title page, declaration, abstract, contents, lists of figures and tables | Part 1 (abstract is a draft, updated at the end) |
| Part 1: problem and method | Chapters 1 to 5 | **Sat 19 Dec** (`docs/report_draft_part1.md`) |
| Part 2: building, testing and results | Chapters 6 to 10, references, appendices | **Fri 25 Dec** (final PDF) |

---

## Front matter

| Item | Notes | Owner |
|---|---|---|
| Title page | Project title, group, class, guide, institute, academic year `[TO FILL]` | Soham |
| Declaration and acknowledgements | Names and roll numbers of all members `[TO FILL]` | Group leader |
| Abstract (150 to 250 words) | Problem, method, main result, limits. Write a draft now; rewrite once college results exist | Soham |
| Contents, figures, tables | Generated at the end | Soham |

---

## Part 1 (draft due Sat 19 Dec)

### Chapter 1: Introduction (about 2 pages)
- 1.1 Background: what an electricity bill contains and why one total hides the causes
- 1.2 Motivation: where energy and money go, and which changes are worth making
- 1.3 Case study: the college building, with existing rooftop solar ("is it doing its job, and how do we get more value from it?")
- 1.4 Scope: software only, no hardware; stretch items only if the core is finished
- 1.5 Report organisation

### Chapter 2: Problem statement and objectives (about 1.5 pages)
- 2.1 Problem statement
- 2.2 Objectives O1 to O6, each measurable
- 2.3 Scope, non-goals and stretch items
- 2.4 Honesty rules the whole project follows

### Chapter 3: Background and related work (about 4 pages)
- 3.1 Tariff structure: energy, demand, fixed, power-factor adjustment
- 3.2 Power factor and kVA demand
- 3.3 Model calibration and ASHRAE Guideline 14 (NMBE, CV(RMSE), limits)
- 3.4 Public benchmark data (Building Data Genome Project 2)
- 3.5 Solar modelling (pvlib, PVGIS) and self-consumption
- 3.6 Related tools and papers `[TO FILL: 3 to 5 sources found by the group]`

### Chapter 4: System design (about 4 pages)
- 4.1 Architecture and data flow
- 4.2 Data-source adapter (synthetic, BDG2, college)
- 4.3 Data contracts: bills, inventory, tariff, building config
- 4.4 Tool stack and why each tool was chosen
- 4.5 Engineering process: Git workflow, code review, CI

### Chapter 5: Methodology (about 6 pages)
- 5.1 Data plan and timeline (college data last)
- 5.2 Bill computation
- 5.3 From load inventory to monthly energy, and calibration
- 5.4 Layout roll-up
- 5.5 Scenarios: existing-solar performance, solar expansion, power-factor correction, load shifting
- 5.6 Payback and ranking
- 5.7 Validation approach (hand-checked cases, property tests, calibration limits)

---

## Part 2 (final due Fri 25 Dec)

### Chapter 6: Implementation (about 4 pages)
- 6.1 Repository structure and modules
- 6.2 Dashboard pages and circuit view `[TO FILL: group leader and layout owner]`
- 6.3 Report generator (ReportLab and Matplotlib)
- 6.4 Deployment on Streamlit Community Cloud and its limits `[TO FILL: who deployed, URL]`

### Chapter 7: Testing and validation (about 4 pages) *(Soham)*
- 7.1 Test strategy: what is tested and why
- 7.2 Hand-checked cases: metrics, bill, layout, payback
- 7.3 Property-based tests with Hypothesis
- 7.4 CI results and coverage (from `reports/coverage.txt`)
- 7.5 Defects found by tests `[TO FILL: real examples from the Git history]`

### Chapter 8: Results (about 6 pages)
- 8.1 Method validation on public data (BDG2)
- 8.2 College building: baseline, **measured** `[TO FILL after college data]`
- 8.3 Calibration against ASHRAE limits, **modelled vs measured** `[TO FILL]`
- 8.4 Scenario results ranked by payback, **modelled, assumed inputs flagged** `[TO FILL]`
- 8.5 Existing solar: performance and self-consumption `[TO FILL]`

### Chapter 9: Discussion and limitations (about 2 pages)
- What the results mean and what they do not
- Assumed inputs and how much they matter (sensitivity, if done)
- Data privacy: raw college files kept out of the public repository
- Savings are projections, not guarantees

### Chapter 10: Conclusion and future work (about 1 page)
- Objectives met or not, with evidence
- Future work: battery and peak shaving, anomaly detection, forecasting

### References
Standards, datasets, libraries, tariff order `[TO FILL]`. See the source list in `docs/report_draft_part1.md`.

### Appendices
| Appendix | Content |
|---|---|
| A | Data contracts (full column lists) |
| B | List of tests and what each checks |
| C | User guide: how to run and use the app |
| D | Individual contributions, with links to Git history (everyone is assessed individually) |
| E | Submission pack contents |

---

## Writing plan

| Date | Milestone |
|---|---|
| Sat 19 Dec | Outline and draft part 1 (Chapters 1 to 5) merged to `docs/` |
| Mon 21 to Wed 23 Dec | Collect module-owner text for Chapters 6 and 8; draft Chapter 7 |
| Wed 23 Dec | Final numbers from college data (or the labelled BDG2 fallback) |
| Thu 24 Dec | Draft complete; figures regenerated from final results; proofreading by one other member |
| Fri 25 Dec | Export `docs/UrbanSynq_Project_Report.pdf`; submission zip ready |

## Chapter owners and inputs

| Chapter | Writes | Needs input from |
|---|---|---|
| 1, 2, 3 | Soham | Guide's expectations, group's literature list |
| 4 | Soham | Group leader (architecture, dashboard) |
| 5.2, 5.3 | Soham | Data and calibration owner (confirm formulas and conversions) |
| 5.4 | Soham | Layout and circuit view owner |
| 5.5, 5.6 | Soham | What-if simulator owner |
| 6 | Each owner writes about their own module | All |
| 7 | Soham | Test results, CI history |
| 8, 9 | Soham with each owner | Final results JSON |
| 10 | Group | All |

## Quality checklist (use before each submission)

- [ ] Measured and modelled results are in separate sections or clearly labelled
- [ ] Every assumed number is marked `assumed`, including the emissions factor and tariff rates until verified
- [ ] Savings are called projections, not guarantees
- [ ] Every figure and table is numbered, captioned and referred to in the text
- [ ] Every formula is explained in words, with a worked example
- [ ] Sources are cited; no source is cited that nobody has opened
- [ ] No raw college data, names or sensitive numbers appear in the public repository
- [ ] Each member's contribution is written down (Appendix D) and matches the Git history
- [ ] One person who did not write the chapter has proofread it
