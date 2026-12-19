## Why

Road-safety impact is 25% of the hackathon score, judged on a "clear link to fewer deaths or injuries, measurable outcome". Every output today is in "risk-score points per lakh", which a judge cannot turn into lives. The Nilsson Power Model (the iRAP/WHO standard) converts a mean-speed reduction into an expected fatal and serious crash reduction. Adding it, together with a pilot KPI that can be measured, links each ₹5 lakh plan to harm avoided without touching the tested physics or ranking. The same pass fixes submission problems that cost credibility: a public `submission/` folder whose README says it is gitignored, and a headline ROI figure taken from a site our own validation calls an artefact.

## What Changes

- Derive each site's **expected mean-speed reduction** from its package's existing, cited CMF range rather than from new, unsourced numbers. The CMF is treated as an all-injury crash reduction under the Power Model (exponent 2): `v_after/v_before = sqrt(1 − CMF)`. This gives per-site `speed_reduction_kmh` low/mid/high (from CMF low/mid/high) and a `speed_source` that states the derivation.
- Compute a **Nilsson Power Model** estimate for every site: `v_after_kmh`, plus `expected_fatal_reduction_pct` and `expected_serious_reduction_pct`, each with `_low`/`_high`. The exponents are configurable (`--power-fatal`, default 4; `--power-serious`, default 3).
- Surface the estimate in the CSV/JSON sheet, the PWD brief, the Folium popup, the KML, and a corridor-level CLI line: "Selected ₹5L plan: mean expected fatal-crash reduction X% at treated sites".
- This is a **reported metric only**. `risk_score`, site ranking, the knapsack objective and every existing headline number (site counts, budgets, selected sites, precision) stay identical.
- Add a **Pilot KPIs** section to the brief and the limitations report:
  - Primary: before/after (30-day) 85th-percentile speed at each treated site versus the predicted `v_after_kmh`.
  - Long-term: fatal + grievous iRAD/eDAR crashes within 250 m over 3 years.
  The limitations report states that the reduction is a model estimate derived from the package CMF (speed reductions inferred, not measured), not observed crashes.
- Record the new parameters and plan-level outcome in `run_manifest.json`, and lock them in the golden test.
- Hygiene, with no spec impact:
  - Stop tracking `submission/` (`git rm -r --cached`, add it to `.gitignore`; local files kept).
  - Update the README test count and Key results.
  - Fix the submission text: lead with defensible sites, add the fatal/serious figures, add the pilot KPI, and add one narration sentence.
  - Regenerate every figure from `python audit.py --offline --corridor all --budget 500000 --validate`.

## Capabilities

### New Capabilities
- (none)

### Modified Capabilities
- `intervention-prioritisation`: adds the expected fatal/serious-crash reduction metric and the Pilot KPI reporting (new requirements; existing requirements unchanged).
- `audit-reproducibility`: the run manifest gains the power-model parameters and plan outcome, and the golden regression also pins the expected-reduction figures.

## Impact

- **Code:** `src/intervention_planner.py` (CMF-derived speed reduction, power model), `audit.py` (flags, CLI line, manifest fields), `src/map_renderer.py` (sheet columns, brief, popup, KML, limitations), `tests/test_golden.py` and `tests/golden_results.json`, plus a new `tests/test_power_model.py`.
- **Outputs:** new sheet columns, a new brief/report section, and new manifest keys. No existing column changes value. Because the speed reduction is derived from the CMF, the expected fatal/serious figures depend only on the package's CMF and the exponents (`1 − (1 − CMF)^(p/2)`), not on site speed; this is disclosed.
- **Repo:** `.gitignore` gains `submission/`, and `submission/` leaves the index. Files already pushed stay in git history: untracking does not scrub `main` or the feature branch.
- **Dependencies:** none (stdlib math only).
