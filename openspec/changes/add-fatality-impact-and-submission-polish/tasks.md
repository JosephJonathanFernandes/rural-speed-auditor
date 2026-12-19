## 1. Baseline & safety net

- [x] 1.1 `git checkout main && git pull`, then create `feat/fatality-impact` from the updated `main` (it merges back into `main` when done); copy `tests/golden_results.json` to a scratch snapshot and confirm `python -m pytest tests -q` shows 52 passed
- [x] 1.2 Record the existing headline output (`python audit.py --offline --corridor all --budget 500000 --validate`) and the three `pwd_intervention_sheet.csv` files in scratch; verify by re-running and getting identical sheets

## 2. Power model (intervention-prioritisation)

- [x] 2.1 Add `power_model_reduction(v_before, dv, exponent)` (v_after clamped at 0, result in [0, 100]) and unit tests in `tests/test_power_model.py`: 70→63 km/h gives 34.4% fatal / 27.1% serious; dv=0 gives 0%; dv > v_before gives v_after 0 and 100%. Verify the tests pass
- [x] 2.2 Add `INJURY_POWER = 2.0` and `cmf_speed_reduction(v_before, cmf_pct)` = `v_before × (1 − sqrt(1 − cmf/100))`, with tests: High CMF 20.5% at 80 km/h gives dv 8.67 / v_after 71.3; derived fatal equals `1 − (1 − CMF)^(p/2)` for p = 4 and 4.6 (36.8%, 41.0%); same package at 70 vs 80 km/h gives equal percentages. Verify the tests pass
- [x] 2.3 Extend `build_sites(..., power_fatal=4.0, power_serious=3.0)` to emit `speed_reduction_kmh_{low,mid,high}`, `v_after_kmh`, `expected_{fatal,serious}_reduction_pct` and `_low`/`_high` (from CMF low/high), and `speed_source` ("Derived from <cmf_source> via Nilsson Power Model (exponent 2 for all injury crashes); not an independent speed measurement."); verify with a test that risk_score, order and site IDs match a call made without the new arguments
- [x] 2.4 Add `--power-fatal` / `--power-serious` CLI flags (float > 0, defaults 4 and 3) and thread them through `run_scenario`; verify with a test that `--power-fatal 4.6` changes only the fatal columns (sites, scores, `within_budget` identical)
- [x] 2.5 Compute `plan_mean_expected_{fatal,serious}_reduction_pct` over `within_budget` sites with `needs_junction_review = false`, plus `plan_junction_review_sites_funded`. Print "Selected ₹<budget, Indian grouping> plan: mean expected fatal-crash reduction X% at N open-road sites (+M junction-review site(s) funded from leftover budget, excluded from the mean)" (omit the parenthetical when M = 0; "n/a" when N = 0). Verify with tests:
  - NH-55 offline at ₹5,00,000 gives 31.7%, N = 4, M = 1, and the exact line text.
  - X equals the open-road within-budget mean of the written CSV.
  - An all-junction-review selection gives "n/a".

## 3. Reporting surfaces & pilot KPIs

- [x] 3.1 Add the new columns to `CSV_FIELDS`, and one line each to the Folium popup, KML description and brief site row. Relabel the existing CMF line "CMF crash reduction (curve / speed-related crashes, FHWA/iRAP)" and label the new one "Expected fatal/serious reduction (speed model)". Verify the columns appear in an offline run's CSV header and both labels appear in the brief
- [x] 3.2 Add the plan-level figure (with the junction-review count) and a "Pilot KPIs" table (site, V_upstream, predicted v_after, blank V85-before / V85-after-30-days cells, long-term iRAD/eDAR KPI note) to `pwd_audit_brief.html`; verify with a test that parses the brief for the section and one row per within-budget site
- [x] 3.3 Add "Speed-to-harm estimate (Power Model)" disclosure (exponents used; the exponent-2 CMF-to-speed derivation; speed reductions inferred, not measured; not independent of the CMF; not observed crashes; pilot V85 calibrates it) and "Pilot KPIs" sections to `limitations_and_validation.md`; verify with a test that asserts the disclosure text and exponents are present

## 4. Reproducibility (audit-reproducibility)

- [x] 4.1 Add `power_fatal`, `power_serious`, `cmf_to_speed_exponent` (2) and per-package CMF low/mid/high + `speed_source` to manifest `parameters`, and `plan_mean_expected_{fatal,serious}_reduction_pct` and `plan_junction_review_sites_funded` to `counts`; verify with an extension of `tests/test_manifest.py` (including a `--power-fatal 4.6` case)
- [x] 4.2 Add the two open-road plan means and `plan_junction_review_sites_funded` to `corridor_metrics`, regenerate `golden_results.json`, and add a test asserting every pre-existing golden field equals the task-1.1 snapshot (snapshot copied into `tests/golden_results_v1_fields.json` or compared via a frozen key list); verify the suite passes and report the new test total
- [x] 4.3 Diff the new CSVs against the task-1.2 copies with the new columns dropped; verify there are zero differences in every pre-existing column, and identical selected site IDs, budgets, counts and precision lines in the CLI output

## 5. Docs, outputs & submission

- [x] 5.1 Regenerate `output/` with `python audit.py --offline --corridor all --budget 500000 --validate` (plus the top-level `python audit.py --offline` run). Update the README test count, Key results (add one column headed "Exp. fatal reduction (model)" with each corridor's ₹5L-plan figure from the run, plus a footnote linking to the limitations section), and Physics section (Power Model + CMF-derivation caveat); verify README numbers equal the CLI output
- [ ] 5.2 Stop tracking `submission/`: add `submission/` to `.gitignore` and run `git rm -r --cached submission/`; verify `git ls-files submission | wc -l` is 0 and `ls submission/` still lists the local files
- [ ] 5.3 `submission/idea_submission.md` Section 6: drop the NH-55 RSH-005 (18.83) lead; lead with NH-55 RSH-001 (16.88/lakh) and NH-26 RSH-001 (High, genuine −7.43% grade, its risk-reduction-per-lakh copied from the run); add each corridor's selected-plan expected fatal/serious reduction copied from the run; verify every figure matches the CLI/CSV
- [ ] 5.4 `submission/idea_submission.md` Section 8: add the Pilot KPIs (V85 before/after 30 days vs predicted v_after; 3-year fatal+grievous crashes within 250 m via `--crash-csv`); verify the wording matches the brief
- [ ] 5.5 `submission/demo_script.md`: add one sentence with the fatal-reduction figure to the 0:40–1:05 block and update the test count; verify the programmatic spoken word count stays ≤ 275 (under 2:00 at 140 wpm) and the header counts are updated
- [ ] 5.6 Sync `submission/pitch_deck.html` (Slide 1 test count, Slide 7 plan-level fatal reduction) and re-export `pitch_deck.pdf` via headless Chrome; verify 9 pages at 960×540 pt with zero overflow from the slide probe
- [ ] 5.7 Team verifies the derivation wording (`speed_source`, limitations disclosure, brief label, README footnote); verify the agreed wording appears identically in the sheet and reports
- [ ] 5.8 After all tests pass, list every number that changed in `submission/idea_submission.md`, `submission/demo_script.md` and `submission/pitch_deck.html` (old → new, with file and section), and state whether any number spoken in the demo narration changed (so the team knows if the video must be re-recorded); verify the list against a diff of the three files
