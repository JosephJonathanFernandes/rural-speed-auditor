# rural-speed-auditor

PoC for **Road Safety Hackathon 2027 (IIT Madras CoERS / PanIIT Odisha Summit), Theme 01:
"Safer Speeds on Rural Roads and Highways"**.

A lightweight CLI triage tool for State PWDs, NHAI and District Road Safety Committees. It
audits a rural National/State Highway corridor from OpenStreetMap geometry, finds
**speed-transition hazards** (unmarked sharp curves, steep downhill approaches, high-speed
entries into villages/schools), and outputs a **ranked, costed intervention plan** — not a
driver app.

## Problem
Rural highway deaths concentrate where the road geometry demands a speed far below the
approach speed, without warning signage: a sharp horizontal curve after a straight, or an
80 km/h trunk road running straight into a village. This tool screens a whole corridor from
free map data so engineers visit only the worst ~10 sites, each with a ready countermeasure
package and budget estimate.

## Physics (IRC:73-1980)
Horizontal curve equilibrium gives the safe operating speed:

```
V_safe = sqrt(127 * R * (e + f))      [V in km/h, R in m]
```

- `R` — horizontal curve radius (m), from a 3-point circumcircle across smoothed,
  20 m-resampled centreline points (±60 m chords): `R = abc / (4·Area)`
- `e = 0.07` — superelevation (plain/rolling terrain, IRC:73 design value)
- `f = 0.15` — coefficient of lateral friction (plain/rolling)
- `V_safe` capped at the assumed upstream operating speed (NH 80 / SH 70 km/h, or OSM
  `maxspeed` if tagged)

**Hazard flags:** ΔV = V_upstream − V_safe > 20 km/h (sustained over ≥2 windows), or
V_upstream > 65 km/h within 250 m of a village/school with no `maxspeed`/`traffic_calming`
tag. Flags within 150 m cluster into one **Audit Site**, ranked by a transparent Risk Score
(ΔV 45 pts + tightness 25 + settlement proximity 20 + missing safety tags 10).

**Smoothing:** OSM node jitter is filtered by dropping <5 m duplicate nodes, resampling at
20 m, then Gaussian smoothing (σ = 1.5 samples ≈ 30 m, window 7 ≈ 140 m) plus a median-of-3
filter on the radius series. Tight sustained curves survive; single-node spikes don't.

## Quick start (Windows/Linux, <1 minute)
```bash
pip install -r requirements.txt
python audit.py              # online: fetch corridor from Overpass, cache, audit
python audit.py --offline    # judging mode: reproduce from data/sample_corridor.json
python -m pytest tests/ -q   # unit tests
```

Options: `--bbox s,w,n,e` (default NH-55 Dhenkanal→Angul, Odisha:
`20.58,85.02,20.92,85.68`), `--ref "NH 55"` (normalises `NH55`/`NH-55`; `--all-roads`
audits the whole bbox), `--scenario dry|wet|compare` (default `compare`:
wet/monsoon drops lateral friction f 0.15→0.10 and SSD friction 0.35→0.25;
`night_visibility_flag` = SSD at V_upstream > 65 m headlight range without `lit=yes`),
`--upstream-nh 80 --upstream-sh 70`, `--superelevation 0.07 --friction 0.15`,
`--elevation-csv elev.csv` (optional `lat,lon,elev_m` grade module; skipped gracefully
if absent), `--output-dir output`.

Multi-corridor presets (`--corridor`): `nh55_dhenkanal_angul` (divided NH-55 baseline,
`data/sample_corridor.json`) and `rural_sh_nayagarh` (undivided 2-lane SH-65, Nayagarh,
`data/corridor_rural_sh.json`); `--corridor all` runs both with a side-by-side summary.
Elevation (`src/elevation.py`, Open-Meteo/Open-Elevation, cached in `data/elevation_*.json`)
gives grade-adjusted SSD `0.278·V·2.5 + V²/(254·(f+G))` and `downhill_curve_flag`
(approach grade ≤ −4% into a ΔV≥20 curve, +10 risk). Sites carry CMF crash-reduction
ranges (FHWA CMF Clearinghouse/iRAP) and `risk_reduction_per_lakh`; `--budget <INR>`
greedily selects the best-value subset (`within_budget` in CSV/map). Sites with R<25 m or
within 40 m of a degree≥3 intersection are `needs_junction_review` (demoted in ranking,
still visible); opposite-carriageway detections ≤60 m merge into one bi-directional site
(`carriageways_affected`). Field export: `output/corridor_audit.kml` (stdlib XML).

Corridor hygiene: `*_link`, roundabout, toll and short bridge-approach ways are excluded
(counts logged in `limitations_and_validation.md`); same-ref ways are stitched before
resampling (≤250 m gaps, <60° heading change at joins). Geometry uses centripetal
Catmull-Rom through sparse OSM nodes + moving-average smoothing and an 80 m sliding
chord (p[i−2],p[i],p[i+2]) for radius — a >120° deflection across the chord is treated
as a junction cusp, not a curve. The Folium map simplifies geometry (Douglas–Peucker
~5 m, grouped colour runs) to stay well under 2 MB while calculations keep 20 m resolution.

## Outputs (`output/`)
| File | Contents |
|---|---|
| `pwd_intervention_sheet.csv` / `.json` | Ranked sites: GPS, Google Maps link, hazard, V_upstream/V_safe/ΔV, min radius, countermeasures, cost in ₹ |
| `corridor_audit_map.html` | Interactive Folium map: highway, colour-coded speed profile (green/orange/red), clickable site markers with physics + cost |
| `limitations_and_validation.md` | Auto-generated data-quality report for the run |

**Countermeasure packages (indicative PWD SoR, ±30%):** High (ΔV ≥ 35 or tight curve near
village) — advance warning + chevrons + rumble strips + solar studs, ₹75,000–₹1,20,000;
Medium (ΔV 20–34) — advance curve warning + chevrons + speed-limit signs, ₹40,000–₹65,000;
Village entry — rumble strips + gateway signage + zebra/school markings, ₹50,000–₹85,000.

## Architecture
```
audit.py                  CLI (argparse)
src/fetch_osm.py          Overpass query + local cache + offline fallback
src/geometry_physics.py   resample / smooth / radius / IRC:73 speed / hazard flags
src/intervention_planner.py  150 m clustering, risk score, severity, costing
src/map_renderer.py       CSV/JSON, Folium map, limitations report
tests/test_physics.py     radius math, IRC formula, jitter, village flag, severity
data/sample_corridor.json committed Overpass cache (offline reproducibility)
```
Dependencies are intentionally minimal (`requests`, `folium`, `pytest`) — no GDAL/GeoPandas.

## Data credits
Highway/settlement geometry: © OpenStreetMap contributors, ODbL
(https://www.openstreetmap.org/copyright). Design physics: IRC:73-1980, *Geometric Design
of Rural (Non-Urban) Roads*, Indian Roads Congress. Costs are indicative schedule-of-rates
magnitudes for PoC triage, not tender estimates.

## Failure Modes & Limitations (honest list)
- **OSM jitter/missing geometry:** 5–15 m node errors can create or hide curves; very tight
  hairpins (<60 m R) may be smoothed away. Node gaps >50 m are interpolation, not measurement.
- **Unmapped roadwork/diversions, faded markings, missing boards:** invisible to this tool —
  High sites require a physical verification visit before sanction.
- **Night glare/fog, unlit crossings:** real safety is worse than the dry-daylight model.
- **Wet-weather friction:** effective f falls below 0.15 (can be <0.10); V_safe ∝ √f, so
  wet safe speeds are ~15–20% lower — ΔV here is a dry-weather lower bound.
- **Assumed, not measured:** e=0.07 superelevation and upstream operating speeds are design
  defaults, not surveyed cross-fall or 85th-percentile speeds.
- **Settlement centroids:** large villages collapse to a centroid; school-zone peak timings
  are not modelled.
- **No crash history:** ranking is by modelled physics; cross-check iRAD/eDAR before
  prioritising capital works.
