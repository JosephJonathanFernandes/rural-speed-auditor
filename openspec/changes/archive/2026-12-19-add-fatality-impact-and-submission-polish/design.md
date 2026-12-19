## Context

See proposal.md (Why). Current state:
- `build_sites` already attaches per-package CMF ranges (`cmf_reduction_pct_*`, `cmf_source`) from `PACKAGES` in `src/intervention_planner.py`.
- `apply_budget` runs after `build_sites` and sets `within_budget`.
- `audit.compute_corridor` returns the selected IDs, and `write_run_manifest` takes free-form `parameters` and `counts` dicts.
- The golden file pins 21 fields per corridor.
- Constraints: offline-first, stdlib + `requests`/`folium`/`pytest`, Python ≥3.10, deterministic outputs.

## Goals / Non-Goals

**Goals:**
- A per-site and per-plan fatal/serious reduction that a judge can read as "lives".
- Zero drift in any existing output value.
- Provenance for every assumption behind the new figure.

**Non-Goals:**
- Changes to physics, grade QC, clustering, risk weights or the knapsack objective.
- Calibrating the speed reductions (the pilot does that).
- Combining CMF and Power Model figures into one number.
- Scrubbing `submission/` from git history.

## Decisions

1. **Power Model computed in `build_sites`, with the speed reduction derived from each package's CMF.**
   - Add a pure function `power_model_reduction(v_before, dv, exponent)` that returns 0–100, with `v_after = max(0, v_before − dv)`, and a guard returning 0 when `v_before <= 0`.
   - Add `cmf_speed_reduction(v_before, cmf_pct)` = `v_before × (1 − sqrt(1 − cmf/100))`, with `INJURY_POWER = 2.0` as a named module constant.
   - Per site, compute dv low/mid/high from `cmf_reduction_pct_low/mid/high`, then the reductions with the run's exponents.
   - `speed_source` is built from `cmf_source`: "Derived from <cmf_source> via Nilsson Power Model (exponent 2 for all injury crashes); not an independent speed measurement." No new constants are added to `PACKAGES`.
   - Pass `power_fatal`/`power_serious` into `build_sites(..., power_fatal=4.0, power_serious=3.0)`. Nothing in ranking reads the new fields; the sort key is untouched.
   - *Alternative:* compute in `map_renderer` at write time. Rejected: the CLI summary, manifest and golden test all need the values, and they must come from one source.
2. **Low/high come from the CMF range, not from the exponents.**
   - `_low` uses CMF low and `_high` uses CMF high, both with the run's exponents.
   - Exponent sensitivity is a separate CLI knob, so the two uncertainties are not conflated.
3. **Plan metric = unweighted arithmetic mean over funded open-road sites (`within_budget` and not `needs_junction_review`).**
   - Junction-review sites are excluded because their hazard may be a mapping artefact (NH-55 RSH-005 is the known case). Their count is reported separately as `plan_junction_review_sites_funded`, so the funded spend stays visible.
   - Including NH-55 RSH-005 would lift NH-55's figure from 31.7% to 32.7% on an artefact.
   - The line and brief format the budget with Indian digit grouping (₹5,00,000) via a small helper. When no open-road site is funded, the mean is `None` (printed "n/a", JSON `null`).
   - It is simple to verify by hand from the CSV, and the spec scenario checks exactly this.
   - *Alternative:* risk-weighted or exposure-weighted mean. Rejected: no traffic-volume (AADT) data exists, so a weighting would be an invented proxy.
4. **Speed reductions derived from the cited CMFs, not free-picked.** Treating the CMF as an all-injury reduction with exponent 2 means `(v_after/v_before)^2 = 1 − CMF`. This reuses the FHWA/iRAP ranges already in the repo, so no new unsourced number enters the model. Consequences with default exponents (fatal = `1 − (1−CMF)^2`, serious = `1 − (1−CMF)^1.5`):

   | Package | CMF low/mid/high | Fatal % low/mid/high | Serious % mid | dv mid at 80 / 70 km/h |
   |---|---|---|---|---|
   | High | 16 / 20.5 / 25 | 29.4 / 36.8 / 43.8 | 29.1 | 8.67 / 7.59 |
   | Medium | 10 / 14 / 18 | — / 26.0 / — | 20.2 | 5.81 / 5.08 |
   | Village Entry | 15 / 18.5 / 22 | — / 33.6 / — | 26.4 | 7.78 / 6.81 |

   The percentages are a function of package and exponents only. Site speed sets `v_after_kmh` and the km/h reduction, which become the pilot's testable prediction.
   - *Alternative:* the free-picked placeholders from the first draft. Rejected in review: they would be unsourced numbers presented next to cited ones.
5. **Output surfaces.**
   - Sheet columns go after the CMF columns: `speed_reduction_kmh_mid`, `v_after_kmh`, `expected_fatal_reduction_pct`, `expected_fatal_reduction_pct_low`, `expected_fatal_reduction_pct_high`, `expected_serious_reduction_pct`, `expected_serious_reduction_pct_low`, `expected_serious_reduction_pct_high`, `speed_source`.
   - The popup, brief site row and KML description each get one short line.
   - The brief gains a "Pilot KPIs" table (one row per within-budget site) plus the plan-level line.
   - `build_limitations` gains a "Speed-to-harm estimate (Power Model)" disclosure and a "Pilot KPIs" section.
6. **Manifest and golden.**
   - `parameters` gains `power_fatal`, `power_serious` and `speed_reduction_kmh` (per package, with `speed_source`).
   - `counts` gains `plan_mean_expected_fatal_reduction_pct`, `plan_mean_expected_serious_reduction_pct` and `plan_junction_review_sites_funded`.
   - `corridor_metrics` in `tests/test_golden.py` gains the same three fields.
   - A new test compares the old-field subset of `golden_results.json` against a snapshot saved before regeneration (task 1.1) to prove nothing existing moved.
7. **Rounding.** Percentages are rounded to 1 dp and `v_after_kmh` to 1 dp, matching the existing `v_safe` style. The plan mean is computed from the rounded per-site values, so the CLI figure is reproducible from the CSV.

## Risks / Trade-offs

- **[Derived figure is not independent evidence]** → It re-expresses the CMF through the speed lens, so it adds no new empirical support. `speed_source` and the limitations disclosure say so explicitly.
- **[Exponent-2 assumption for CMF]** → The FHWA ranges are for curve or speed-related crashes, not strictly "all injury"; signs and markings may act partly through attention rather than speed. Disclosed. The pilot V85 KPI tests the implied km/h drop directly.
- **[Identical percentages across sites of the same package may look formulaic]** → Disclosed. The site-specific prediction is `v_after_kmh`, which is what the pilot measures.
- **[CMF % and Power Model % both shown and possibly confused]** → The brief and popup label them distinctly: "CMF crash reduction (curve / speed-related crashes, FHWA/iRAP)" vs "Expected fatal/serious reduction (speed model)".
- **[Untracking `submission/` hides it from teammates who pull]** → The local files are kept. `submission/README.md` explains the files stay local, and the deck/PDF are shared via the portal.
- **[Already-pushed submission files remain in history]** → Noted in the proposal. History rewriting is out of scope.
- **[Headline sites must be defensible]** → Section 6 leads with NH-55 RSH-001 and NH-26 RSH-001 (High, genuine −7.43% grade). The artefact site NH-55 RSH-005 and the `grade_clamped` site NH-26 RSH-003 are not used as leads.

## Migration Plan

The change is additive: columns, a report section and manifest keys are added, and no existing column changes value. Roll back by reverting the commit. The `.gitignore`/untrack step is reverted with `git add -f submission/`.

## Open Questions

- None blocking. The team only verifies the derivation wording (task 5.7).
