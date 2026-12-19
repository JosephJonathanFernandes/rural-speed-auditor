## Context

See proposal.md (Why). Constraints: stdlib + `requests`/`folium` only, offline-first, Python ≥3.10, and the run must stay under ~1 s per corridor on a laptop. `audit_corridor` already computes per-point grades from `ElevationLookup`. `apply_budget` is a ratio-sorted greedy.

## Goals / Non-Goals

**Goals:** fix the direction blind spot and DEM spikes, make budget selection optimal, and let measured crash data inform ranking without replacing the physics.

**Non-Goals:** a measured 85th-percentile speed input (future change); any web UI; replacing SRTM with a higher-resolution DEM.

## Decisions

1. **Two-way grade = min(forward, reverse).** Compute `g_fwd` from i−5→i (current behaviour) and `g_rev` from i+5→i, both with the existing ElevationLookup. Keep the more negative value and record which direction it came from. *Alternative:* emit two hazards per point, one per direction. Rejected because clustering would merge them anyway and the sheet would double-count.
2. **3-point longitudinal median first, then clamp.** A clamp alone still lets a single spike sit at 12%. Applying the median first removes isolated SRTM cliff samples, and `grade_clamped` is set only when the post-median grade exceeds the clamp. 12% is above the IRC hill-road ruling gradient, so real ghat grades survive. *Alternative:* resample the DEM bilinearly. That needs the raster, which the project does not ship.
3. **Exact knapsack via DP on ₹1,000 cost units.** Costs are already rounded to ₹1,000, so a ₹10 lakh budget is a table of ~1,000 entries × ≤50 sites: trivial. Run it in two passes, open-road sites first and junction-review sites on the remainder, which keeps today's ordering guarantee. *Alternative:* branch-and-bound. More code for no gain at this scale.
4. **Crash uplift is additive and capped (≤20 pts).** It is a transparent, explainable bump, not an Empirical Bayes model. Judges and PWD engineers can audit it by hand. EB needs safety-performance functions calibrated for Indian roads, which don't exist yet.
5. **Manifest hashing via `hashlib.sha256` streamed over each cache file.** Golden values live in `tests/golden_results.json`.

## Risks / Trade-offs

- [NH-26 results change and README numbers go stale] → The golden test (which now also pins downhill points, clamped points and the selected site IDs) forces the README to be regenerated in the same PR.
- [The 12% clamp hides a real >12% hairpin approach] → The point is flagged `grade_clamped`, surfaced in the brief for field verification, and the clamp is configurable.
- [Crash data quality: iRAD geocodes can be off by several hundred metres] → The 250 m radius and capped uplift stop one mis-geocoded crash from dominating.

## Migration Plan

New columns only, so the change is additive. Roll back by reverting the commit; no data migration is needed.
