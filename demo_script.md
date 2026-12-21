# UrbanSynq: Five-Minute Demo Script

**Group:** Group 4, CS-J, EDI Project 1, VIT Pune
**Presenter for this script:** Soham Rajesh Patil (Testing, report and demo)
**Length:** 5 minutes (4:45 to 5:15 is acceptable; over 5:30 is not)
**Rehearsal due:** Tue 22 Dec

Text in `[square brackets]` must be changed to match the real app: page names, numbers and the data source in use. Fill in the real numbers during your first rehearsal and write them in the "Numbers to note" box below.

---

## Before you start (10 minutes before the demo)

- [ ] Open the deployed app and **wake it up**. Community Cloud apps sleep after 12 hours without traffic, and waking takes a minute. Do this first.
- [ ] Confirm which data is loaded: **college data** or the **labelled fallback** (BDG2 with example layout and tariff). Use the matching opening line in Segment 1.
- [ ] Browser zoom at 110% to 125% so the back row can read it. Close other tabs. Turn off notifications.
- [ ] Download the latest generated PDF report and keep it open in a second tab, in case live generation fails.
- [ ] Open the backup video (`demo/demo_backup.mp4`) in a player, paused at the start.
- [ ] Charge the laptop and plug it in. Have a mobile hotspot ready in case the Wi-Fi fails.
- [ ] Know your scenario ahead of time: which load you will change and which scenario you will apply (see Segment 4).

**If anything fails:** say "Let me show the recorded version of this step", switch to the backup video, and carry on. Never debug in front of the audience.

---

## Timing plan

| # | Segment | Time | Running total |
|---|---|---|---|
| 1 | Problem and what UrbanSynq is | 0:30 | 0:30 |
| 2 | Baseline: where the money goes | 0:45 | 1:15 |
| 3 | Calibration: can we trust the model? | 0:45 | 2:00 |
| 4 | Circuit view | 0:45 | 2:45 |
| 5 | What-if: change a load, apply a scenario, watch the bill | 1:15 | 4:00 |
| 6 | The report | 0:40 | 4:40 |
| 7 | Close | 0:20 | 5:00 |

---

## Script

### Segment 1 (0:00 to 0:30): Problem and what UrbanSynq is

**Do:** Start on the app home page.

**Say:**
"An electricity bill gives one number. It does not tell you what is driving it. UrbanSynq turns a building's bills and its wiring diagram into a model you can explore, and it tests savings options before anyone spends money."

Then pick one:
- **If college data is loaded:** "Here we are looking at our own college building, which already has rooftop solar. So we ask two questions: is the solar doing its job, and how do we get more value from it?"
- **If the fallback is loaded:** "Today's demo uses public data and an example layout and tariff, so every number you see is labelled *assumed*. The same model takes the college data without any code change."

**Check:** The data source name on screen matches what you just said.

---

### Segment 2 (0:30 to 1:15): Baseline: where the money goes

**Do:** Open the baseline page `[adjust: page name]`. Point to the monthly kWh and bill chart, then the split into energy, demand and fixed charges.

**Say:**
"This is the baseline. These are **measured** monthly bills: [X] kWh a year and about Rs [Y]. The bill is not just energy. [Z]% is the demand charge, and [W]% is the fixed charge. That split is why changing energy use is not the only way to cut cost."

**Check:** The word *measured* is visible on the page or in a label. Say it aloud anyway.

---

### Segment 3 (1:15 to 2:00): Calibration: can we trust the model?

**Do:** Open the calibration view `[adjust]`. Show measured versus simulated monthly energy, then NMBE and CV(RMSE).

**Say:**
"The model is built from a list of equipment: lights, fans, air-conditioners. It is only useful if it reproduces the real bills. We use the ASHRAE Guideline 14 test for monthly data: bias within plus or minus 5% and error within 15%. Our model gets NMBE of [a] percent and CV(RMSE) of [b] percent, so it **passes / does not yet pass**. The blue line is **modelled** and the green line is **measured**; we never mix them."

**If it does not pass:** say so plainly. "It is outside the limit, so we treat the scenario numbers as rough."

**Check:** You read both numbers and said pass or fail.

---

### Segment 4 (2:00 to 2:45): Circuit view

**Do:** Open the circuit view `[adjust]`. Click one block panel (for example Block A) and show its load and loading percentage. Point out the transformer at the top.

**Say:**
"This is the building's wiring as a tree: transformer, main panel, block panels, then the loads. Each box adds up everything below it. Block [A] carries [x] kW, which is [y]% of its rating. This shows where the load is concentrated and which parts have little spare capacity."

**Check:** You clicked a panel and a number changed on screen.

---

### Segment 5 (2:45 to 4:00): What-if: change a load, apply a scenario

**Do part 1 (about 40 seconds):** Change one load, for example the daily hours of the lighting in Block [A] from [8] to [10] hours, or the number of units of a load. Show the monthly kWh and the bill update.

**Say:**
"Now I change one thing: lighting in Block [A] runs [2] hours longer. Watch the bill. Monthly energy goes from [a] to [b] kWh and the bill from Rs [c] to Rs [d]. That is the model answering a what-if immediately."

**Do part 2 (about 35 seconds):** Reset the change. Open the scenarios page `[adjust]` and apply or show **one** scenario: power-factor correction **or** solar expansion. Show the scenario table ranked by payback.

**Say:**
"Now savings options. These are ranked by payback: cost divided by yearly saving. For example, [scenario] costs Rs [e], saves Rs [f] a year, so payback is [g] years. These are **modelled projections based on assumed costs**, not guarantees."

**Check:** You said *modelled* and *assumed*. The table shows the ranked order.

---

### Segment 6 (4:00 to 4:40): The report

**Do:** Click the button that generates the PDF report `[adjust]`. Open the PDF. Scroll slowly past the measured baseline, the calibration table, then the scenario table.

**Say:**
"The app also generates a PDF report. It keeps **measured**, **modelled** and **assumed** results apart, with a colour tag on each section, and every page says that savings are projections, not guarantees. This is what you would hand to the person who approves the spend."

**Check:** The PDF has no "DUMMY DATA" banner. If it does, you have the wrong file: switch to the correct downloaded copy.

---

### Segment 7 (4:40 to 5:00): Close

**Say:**
"To make sure the numbers are right, every calculation is tested: hand-checked cases and property tests, run automatically on every code change. The model is calibrated to a recognised standard, and the data source can be swapped without changing the code. Thank you. We are happy to take questions."

**Do:** Stop talking and smile. Do not add a sentence after the thank you.

---

## Numbers to note during rehearsal

| Item | Value |
|---|---|
| Data source loaded | |
| Annual kWh (measured) | |
| Annual bill (measured) | |
| Demand charge share | |
| NMBE and CV(RMSE), pass or fail | |
| Block shown in circuit view, kW and loading % | |
| Load changed, before and after (kWh, bill) | |
| Scenario shown: cost, saving, payback | |

---

## Questions you may be asked (short answers)

**Why did you test the code?**
Because a wrong number in a bill model can lead to a wrong spending decision. Tests prove the calculations match answers we worked out by hand, and they re-check everything on every change.

**What does Hypothesis add over normal tests?**
A normal test checks one example we chose. Hypothesis generates hundreds of random valid inputs and checks rules that must always hold, such as "the bill total is never negative". When a rule fails it shrinks the input to the smallest failing example.

**How do you know the bill calculation is right?**
We checked it with round numbers by hand (for example 10,000 kWh, 100 kVA, with an example tariff gives Rs 121,000), and property tests check rules for any input.

**What is NMBE and CV(RMSE)?**
NMBE is overall bias, which can hide errors that cancel out. CV(RMSE) is the typical size of the error, so it catches those. Both are percentages of the measured average, with ASHRAE limits for monthly data of ±5% and 15%.

**Is the data real?**
`[Answer for the data actually loaded.]` Measured numbers come from the bills. Anything else is modelled or labelled assumed. Public data validates the method; college data is the final case.

**Are the savings guaranteed?**
No. They are projections from a model with assumed costs and inputs. We label them that way in the app and the report.

**What is in the final report?**
The measured baseline, the calibration result against the ASHRAE limits, scenarios ranked by payback, and a list of assumptions, with measured and modelled results kept separate.

**How was the app deployed?**
On Streamlit Community Cloud from the GitHub repository, with pinned package versions in `requirements.txt` and small data files only. Raw college files are not in the public repository. `[Confirm who deployed and the URL.]`

**What would you do next?**
Battery and peak-shaving optimisation, anomaly detection and forecasting, if interval data becomes available.

---

## Rehearsal log

Rehearse out loud with a timer. Aim for 5:00. Record each run.

| Run | Date | Total time | Segment that ran long | What to fix | Backup used? |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

**Ready when:** two runs in a row land between 4:45 and 5:15, you make no clicking mistakes, and you can do the fallback switch to the backup video without pausing to think.

## Tips

- Say the number, then what it means. "Bill goes from Rs [c] to Rs [d], so [d minus c] more each month."
- Slow down on the labels: *measured*, *modelled*, *assumed*. Evaluators listen for this.
- Do not read the screen aloud. Say what to notice.
- If you run over, cut Segment 4's explanation, not the what-if in Segment 5.
