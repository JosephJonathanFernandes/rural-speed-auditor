## Why

The auditor's physics and ranking are sound for the three demo corridors, but a code review plus an offline probe found gaps that matter for safety. On undivided two-way roads, downhill approaches are only checked in the direction the road was drawn in OSM. On NH-26 Koraput ghat this misses 2 downhill-curve points for traffic going the other way. The same corridor has 123 profile points whose SRTM grade is over 15% (one reaches −67.66%), which bloats stopping sight distance (SSD) and risk scores. The budget optimiser is greedy and can leave money unspent that could fund a whole site. These gaps have to close before a PWD acts on the ranked sheet.

## What Changes

- Check approach grade, the downhill-curve flag, and grade-adjusted SSD in **both travel directions** on two-way (non-`oneway`) ways, and keep the worse direction.
- Run DEM-derived grades through a 3-point median and then clamp them (default ±12%; `--max-grade <pct|off>`), and record every clamped point in the limitations report.
- Replace the greedy `--budget` selection with an **exact 0/1 knapsack** that maximises total expected risk reduction. Junction-review sites are still selected after open-road sites.
- Add an optional **crash-history input** (`--crash-csv`, iRAD/eDAR export: lat, lon, year, severity). Sites within 250 m of recorded fatal or grievous crashes get a transparent, capped score uplift. The sheet shows the crash count next to the modelled score.
- Write a **run manifest** (`run_manifest.json`) for each corridor: tool version, CLI parameters, SHA-256 of input caches, and counts. Add golden regression tests that pin the README "Key results" table.
- Clean up internals (dead loops in `audit_way`, SSD computed three times per hazard, misplaced docstring, nearest-settlement search that compares every point with every settlement). Results stay identical.

## Capabilities

### New Capabilities
- `hazard-detection`: Turning corridor geometry and elevation into flagged speed-transition hazards, including direction-aware grade and grade quality control.
- `intervention-prioritisation`: Ranking audit sites and selecting them under a budget, including optional crash-history weighting.
- `audit-reproducibility`: Run manifests and regression guarantees that let a reviewer reproduce any published result.

### Modified Capabilities
<!-- none: openspec/specs/ is empty; existing behaviour is captured as ADDED requirements -->

## Impact

- Code: `src/geometry_physics.py`, `src/elevation.py`, `src/intervention_planner.py`, `src/map_renderer.py`, `audit.py`, new `src/crash_history.py`.
- Outputs: new CSV/JSON columns (`approach_direction`, `grade_clamped`, `crash_count_250m`, `crash_uplift`), new `run_manifest.json`. Existing columns are unchanged.
- Results: grade only changes site attributes (downhill flag, SSD, night-visibility flag) and the +10 downhill risk points; it never decides whether a point is flagged. So site counts and budgets stay the same on all three demo corridors. On NH-26, downhill-curve points rise from 5 to 7 (dry) and from 8 to 14 (wet), and the RSH-003 SSD falls from 325 m to 103 m. The README Key results table must be regenerated in the same PR.
- Dependencies: none added (stdlib only).
