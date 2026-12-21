# P10 Checklist: Final Savings Report PDF and Backup Video

**Due:** Thu 24 Dec
**Files to submit:**
- `reports/UrbanSynq_Savings_Report.pdf`
- `demo/demo_backup.mp4`

**Done looks like:** the final PDF is generated from the college results, and the backup video is recorded.

---

## Part A: Final savings report PDF

### Before you start
- [ ] The model is frozen (tag v0.2) and the college data has been loaded through the adapter (from Mon 21 Dec).
- [ ] Final calibration and scenarios on college data are done (target Wed 23 Dec).
- [ ] You have the results from the group leader or module owners: baseline bills, calibration result (NMBE, CV(RMSE), simulated monthly energy) and the scenario list with cost, annual saving, CO2 saved and assumptions.

**Fallback.** If college data has not arrived, build the report from BDG2 with the representative layout and public tariff, and run the script with `--allow-assumed`. The report then carries an ASSUMED tag on its first page. Do not hide this.

### Steps
1. **Get the results file.** Run `python scripts/make_final_report.py --write-example results/results.example.json` to see the format, then create `results/final_results.json` with the real numbers. Set `data_source` to the real source name and `"is_real": true`, remove the `"dummy"` line, and give `building_name` a real name (or an anonymised one if the college prefers).
2. **Do not commit raw college data.** `results/final_results.json` should contain only the numbers that appear in the report. If it holds anything sensitive, keep it out of Git (add it to `.gitignore`) and send only the finished PDF.
3. **Generate the PDF:** `python scripts/make_final_report.py --results results/final_results.json`. The script refuses to build if the results are dummy, if the source is not real (unless `--allow-assumed`), or if required fields are missing.
4. **Read the warnings.** A calibration outside the ASHRAE limits shows FAIL in the report. Do not change the numbers to hide it; explain it in the project report.
5. **Check the PDF** against the list below.
6. **Commit** `reports/UrbanSynq_Savings_Report.pdf` on a branch such as `p10-final-report`, open a pull request, and merge it after review and a green CI check.

### PDF check (open the file and tick each item)
- [ ] There is **no "DUMMY DATA" banner**.
- [ ] The building name is the real or agreed (anonymised) one, not "Example building".
- [ ] The data source line is correct, and shows **ASSUMED** only if you used the fallback.
- [ ] The baseline section is tagged **MEASURED**; the calibration and scenario sections are tagged **MODELLED**; assumed items carry an **ASSUMED** tag.
- [ ] Annual kWh and bill match the college bills (check two months by hand).
- [ ] NMBE and CV(RMSE) match the calibration output, and PASS or FAIL is correct against the limits.
- [ ] Scenarios are ordered by payback, shortest first, and each payback equals cost divided by annual saving (check one with a calculator).
- [ ] Every page has the footer "Savings are projections, not guarantees."
- [ ] The charts are readable and the axes are labelled.
- [ ] No names, account numbers or other sensitive details appear that the college did not approve.
- [ ] The file opens on a different computer.

---

## Part B: Backup demo video (`demo/demo_backup.mp4`)

The video is the safety net if the live app fails. It follows `docs/demo_script.md`.

### Before recording
- [ ] Rehearse the script twice (aim for 5:00).
- [ ] Wake the deployed app, or run it locally, and load the same data you will present.
- [ ] Close other windows. Turn off notifications. Zoom the browser to 110% to 125%.
- [ ] Use a quiet room. Test the microphone with a 10-second recording and listen back.
- [ ] Make sure no sensitive college data is visible on screen, such as file names, folder paths or email.

### Recording
1. Use **OBS Studio** (free), or the built-in screen recorder (on Windows, Win+G opens Game Bar). Set the screen to 1920 × 1080 and 30 frames per second.
2. Record the screen **and** your voice. Follow the script segment by segment.
3. Record at least two takes. Keep the better one.
4. Export as **MP4** (H.264 video, AAC audio). Name it exactly `demo_backup.mp4`.

### Check the video
- [ ] Watch it from start to end on another device.
- [ ] Length is about 5 minutes; the voice is clear.
- [ ] The text on screen is readable at normal size.
- [ ] You said *measured*, *modelled* and *assumed* in the right places.
- [ ] Nothing sensitive appears.

### File size and where to put it
GitHub has size limits: files uploaded through the website are limited to about 25 MB, and files above about 100 MB are rejected when pushed with Git (check GitHub's current documentation, as limits can change). A 5-minute screen recording can exceed these.

- If it is **under 25 MB**: upload it to `demo/demo_backup.mp4` in the repo.
- If it is **larger**: reduce it with HandBrake (MP4, 720p, around 1 to 2 Mbps; screen recordings compress well), and check the quality. If it is still too large, keep the video in the submission pack and in shared storage (Drive or OneDrive), and put a link in `demo/README.md`. Agree this with the group leader and say so in the submission pack.
- Do not commit videos by accident into the repository history repeatedly; each version stays in Git forever.

---

## Final steps for P10

- [ ] `reports/UrbanSynq_Savings_Report.pdf` merged to `main` (or sent to the leader if the group keeps it out of Git)
- [ ] `demo/demo_backup.mp4` stored where agreed, and the link or path recorded
- [ ] The same PDF is the one shown in the live demo (Segment 6 of the script)
- [ ] You told the group leader the files are ready, so they can go into the submission pack for P11

## If something goes wrong

| Problem | What to do |
|---|---|
| Script says the data source is not real | Check `is_real` in your results file; use `--allow-assumed` only for the labelled fallback |
| Script says the results are dummy | Remove the `"dummy"` line after replacing every number |
| Calibration shows FAIL | Keep it, explain it, and ask the calibration owner if they can improve it before the freeze |
| Fonts show black squares for a symbol | Use plain text such as "Rs" for rupees; the built-in PDF font has no rupee sign |
| PDF is too large | Charts are PNG images; lower `dpi=150` to `dpi=110` in `urbansynq/report.py` and regenerate |
