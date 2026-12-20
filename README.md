# Rural Speed Auditor

[![Tests](https://github.com/JosephJonathanFernandes/rural-speed-auditor/actions/workflows/tests.yml/badge.svg)](https://github.com/JosephJonathanFernandes/rural-speed-auditor/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Offline-first](https://img.shields.io/badge/offline-first-brightgreen)](#quick-start)

**A lightweight CLI triage tool that audits rural National/State Highway corridors for
dangerous speed inconsistencies — unmarked sharp curves, steep downhill approaches, and
high-speed entries into villages/schools — and outputs a ranked, costed PWD intervention
plan.**

> Proof of Concept for the **Road Safety Hackathon 2027** (IIT Madras CoERS / PanIIT Odisha
> Summit), Theme 01: *Safer Speeds on Rural Roads and Highways.*  
> **Team WizCoders** (2-person team) — Joseph Jonathan Fernandes (Full-Stack, AI & Algorithm Engineer) & Johann Kayne Pereira (Systems, GIS & Frontend Engineer)
>
> Built for State PWDs, NHAI, and District Road Safety Committees — an engineering triage
> tool, not a driver app.
>
> **Demo video, pitch deck and idea submission:** see [Demo, pitch and idea submission](#demo-pitch-and-idea-submission).

---

## Problem

On India's rural National and State Highways, people are killed where road geometry suddenly
demands a lower speed than drivers expect: unmarked sharp curves, steep downhill approaches, and
high-speed entries into villages and schools. Open map data carries no speed-limit tags on any of
the 149 audited road segments across our three Odisha corridors, so these hazards are invisible
on paper. On National Highways a stretch is treated only after repeated deaths make it a black
spot, and PWDs and District Road Safety Committees have no fast, low-cost way to find dangerous
sites first and target limited budgets at them.

Theme 01 brief (2024 statistics): rural areas had **70.8% of road deaths**, and over-speeding
was linked to **about 70% of crashes**.

## Key results (real runs, offline data)

| Corridor | Type | Length | Dry High-risk | Wet High-risk | Sites | Indicative budget | Grade-QC clamped pts | Exp. fatal reduction (model)† |
|---|---|---|---|---|---|---|---|---|
| NH-55 Dhenkanal–Angul | Upgraded, divided NH | 175.6 km* | 1 | 2 | 5 | ₹3,54,000 | 63 | 31.7% (4 open-road sites; +1 junction-review excluded) |
| SH-65 Nayagarh | Undivided 2-lane rural SH | 63.0 km | 0 | 0 | 16 | ₹10,72,000 | 65 | 32.5% (7 sites) |
| NH-26 Koraput–Jeypore | Hilly ghat NH (594–935 m) | 53.1 km | 2 | 2 (+3 sites wet) | 7 | ₹4,56,000 | 211 | 29.1% (7 sites) |

\* dual-carriageway centreline sum. Monsoon (wet) mode drops friction f 0.15 → 0.10.
Grade-QC clamped pts = resampled profile points whose SRTM approach grade still exceeded ±12%
after a 3-point median (DEM cliff spill, flagged for field verification). These numbers are
pinned by `tests/golden_results.json`, and every run writes a `run_manifest.json` with the
SHA-256 of each input cache.
† Mean expected fatal-crash reduction at the funded open-road sites of each corridor's
₹5,00,000 plan, from the Nilsson Power Model with the speed reduction derived from each
package's CMF. A model estimate, not observed crashes: see
[Limitations & failure modes](#limitations--failure-modes) and the "Speed-to-harm estimate"
section of each `limitations_and_validation.md`.

**Headline findings**

- Undivided rural roads carry the density burden: **16 sites on 63 km of SH-65** (one per
  ~3.9 km), led by unbuffered village/school entries — 3× the count on the far longer NH-55.
- On NH-55, wet friction **doubles High-severity sites (1 → 2)**; elevation profiling also
  catches a compounding downhill-curve braking hazard.
- `--budget 500000` selects the **optimal 7-site SH-65 plan for ₹4.60 lakh** of the
  ₹10.72 lakh full plan, using an exact 0/1 knapsack that maximises expected risk reduction
  rather than a greedy pick — district-committee ready.
- On the NH-26 ghat, **direction-aware grades** (two-way roads checked in both travel
  directions) raise downhill-into-curve points from **5 → 7 dry and 8 → 14 wet**, and
  **grade QC** stops an SRTM cliff artefact (−67.66% at RSH-003) inflating stopping sight
  distance: **325 m → 103 m**.
- False-positive discipline: the Dhenkanal junction curve (R = 14.6 m) is demoted to
  `needs_junction_review` so the true open-road curve (R = 86.6 m) ranks first.

## Quick start (5-minute setup)

```bash
# 1. Clone and enter the repo
git clone https://github.com/JosephJonathanFernandes/rural-speed-auditor.git
cd rural-speed-auditor

# 2. Install the 3 lightweight dependencies (no GDAL/GeoPandas needed)
pip install -r requirements.txt

# 3. Verify everything passes locally (74 tests, incl. golden regression)
python -m pytest tests/ -q

# 4. Run the full offline 3-corridor demo (no internet / API keys required)
python audit.py --offline --corridor all --budget 500000
```

Works fully offline from committed caches (`data/*.json`) — no API keys, no network.
Online mode (default fetch) refreshes the Overpass/elevation caches automatically.

> **Teammate onboarding:** See [CONTRIBUTING.md](CONTRIBUTING.md) for a plain-English walkthrough of the codebase, git workflow, and step-by-step next tasks.

## What it does

1. **Ingests** real highway geometry (`highway=trunk|primary|secondary`) and nearby
   settlements/schools from the OpenStreetMap Overpass API, always caching raw JSON
   locally for offline reproducibility.
2. **Resamples** centrelines at 20 m, applies centripetal Catmull-Rom + moving-average
   smoothing (false-positive control for ~55 m OSM node spacing), and computes horizontal
   curve radii from an 80 m sliding chord.
3. **Applies IRC:73-1980 physics** — safe curve speed `V_safe = √(127·R·(e+f))`, capped at
   the corridor's upstream operating speed — plus grade-adjusted stopping sight distance
   from cached elevation (downhill grade `G` enters SSD directly). Grades pass a QC step
   (3-point median, then clamp to ±12%) and two-way roads are checked in **both travel
   directions**, keeping the more downhill approach.
4. **Flags hazards**: ΔV > 20 km/h speed drops, high-speed village/school entries without
   signage tags, steep downhill curve approaches, and night-visibility risk
   (SSD > 65 m headlight range).
5. **Plans interventions**: clusters flags into Audit Sites, ranks by a transparent risk
   score, maps each site to IRC-tagged countermeasure packages (IRC:67-2022 signs,
   IRC:99-2018 markings/rumble treatments) with itemized BoQ costs, FHWA/iRAP CMF
   crash-reduction ranges, and an exact `--budget` knapsack optimiser. An optional
   `--crash-csv` (iRAD/eDAR export) adds a transparent, capped crash-history uplift.

## Outputs (`output/<corridor>/`)

| File | Contents |
|---|---|
| `pwd_intervention_sheet.csv` / `.json` | Ranked sites: GPS + Google Maps link, hazard, V_upstream/V_safe/ΔV, min radius, grade, `approach_direction`, `grade_clamped`, `risk_score_modelled`, `crash_count_250m`, `crash_uplift`, CMF, `v_after_kmh`, `expected_fatal_reduction_pct` / `expected_serious_reduction_pct` (+ low/high), `speed_source`, IRC codes, cost (INR), `within_budget` |
| `corridor_audit_map.html` | Interactive Folium map (< 0.3 MB): colour-coded speed profile, clickable site markers, legend + summary |
| `pwd_audit_brief.html` | Printable PWD field dossier: summary, IRC-tagged BoQ, per-site inspection checkboxes |
| `corridor_audit.kml` | Google Earth / field-app export (stdlib XML, zero dependencies) |
| `limitations_and_validation.md` | Auto-generated data-quality + ground-truth precision report (incl. grade-QC clamp counts, crash-history status) |
| `run_manifest.json` | Provenance: tool version, effective parameters, SHA-256 + size of every input file, headline counts (no timestamps, so identical inputs give an identical manifest) |

**Countermeasure packages (indicative PWD SoR, ±30%):** High — advance warning + chevrons +
rumble strips + solar studs, ₹75,000–₹1,20,000 · Medium — advance curve warning + chevrons +
speed-limit signs, ₹40,000–₹65,000 · Village entry — rumble strips + gateway signage +
zebra/school markings, ₹50,000–₹85,000.

## Corridors (`--corridor`)

| Preset | Description | Cache |
|---|---|---|
| `nh55_dhenkanal_angul` | Divided NH-55, Dhenkanal→Angul (baseline, default) | `data/sample_corridor.json` |
| `rural_sh_nayagarh` | Undivided 2-lane SH-65, Nayagarh | `data/corridor_rural_sh.json` |
| `ghat_nh26_koraput` | Hilly NH-26 Koraput–Jeypore ghat | `data/corridor_ghat_koraput.json` |
| `all` | Run all three + side-by-side summary | — |

## Physics (IRC:73-1980)

```
V_safe = sqrt(127 * R * (e + f))        [V in km/h, R in m]
SSD    = 0.278 * V * 2.5 + V^2 / (254 * (f_long + G))
```

- `R` from a 3-point circumcircle on smoothed 20 m points (80 m chord): `R = abc / (4·Area)`
- `e = 0.07` superelevation, `f = 0.15` lateral friction (plain/rolling; wet mode: 0.10)
- SSD uses grade-adjusted friction (downhill `G < 0` lengthens braking distance)
- **Grade QC:** approach grade over the preceding 100 m → 3-point longitudinal median →
  clamp to ±`--max-grade` (default 12%); `grade_clamped = true` only if the post-median
  grade exceeded the clamp. Two-way ways (no `oneway=yes`) compute forward and reverse
  approaches and keep the more downhill one (`approach_direction`)
- **Hazard flags:** ΔV > 20 km/h (sustained), or V_upstream > 65 km/h within 250 m of a
  village/school without `maxspeed`/`traffic_calming`; downhill-curve flag at approach
  grade ≤ −4% into a ΔV ≥ 20 curve (+10 risk points)
- **Risk score (0–100):** ΔV 45 + tightness 25 + settlement proximity 20 + missing tags 10
  (+10 downhill compounding); with `--crash-csv`, +5 per fatal/grievous crash within
  250 m (max +20), shown next to `risk_score_modelled`
- **Budget:** exact 0/1 knapsack in ₹1,000 units maximising Σ risk × CMF mid-point; open-road
  sites are optimised first, junction-review sites only compete for the remaining budget
- **Expected fatal/serious reduction (reported only, never ranked):** Nilsson Power Model
  `1 − (v_after/v_before)^p`, p = 4 fatal / 3 serious (`--power-fatal`, `--power-serious`).
  The mean-speed reduction is *derived from the package CMF* by reading it as an all-injury
  reduction with exponent 2 (`v_after = v_before·√(1 − CMF)`), so it is inferred, not
  measured, and not independent of the CMF; the percentage is `1 − (1 − CMF)^(p/2)` per
  package. The plan figure averages funded open-road sites only. Pilot KPI: measured V85
  before/after 30 days vs predicted `v_after_kmh`.

**Smoothing/false-positive controls:** <5 m dedupe → centripetal Catmull-Rom (loop-free at
sharp vertices) → Gaussian moving average (σ ≈ 30 m, window 140 m) → median-of-5 radius
filter → >120° junction-cusp guard → dual-carriageway dedup (≤60 m) → junction-review
demotion (R < 25 m or within 40 m of a degree ≥ 3 intersection).

## CLI options

```bash
python audit.py --offline --corridor all --budget 500000 --validate   # full demo
python audit.py --offline --corridor rural_sh_nayagarh --scenario wet # monsoon mode
python audit.py --offline --ref "NH 55" --all-roads                   # whole bbox, any road
python audit.py --offline --corridor ghat_nh26_koraput --max-grade off   # raw DEM grades
python audit.py --offline --crash-csv path/to/irad_export.csv         # crash-history uplift
```

Key flags: `--corridor`, `--budget <INR>`, `--scenario dry|wet|compare`,
`--ref`/`--all-roads`, `--bbox s,w,n,e`, `--upstream-nh/sh`, `--superelevation`,
`--friction`, `--max-grade <pct|off>`, `--crash-csv`, `--power-fatal`, `--power-serious`,
`--elevation-csv`,
`--validate/--no-validate`, `--output-dir`.

Crash history is **never** applied unless `--crash-csv` is passed. The only crash file in
the repo is `tests/fixtures/sample_irad_synthetic.csv`: synthetic unit-test data, not real
records.

## Architecture

```
audit.py                    CLI (argparse): corridors, scenarios, budget, validation
src/fetch_osm.py            Overpass query, corridor presets, caches, junction detection
src/geometry_physics.py     resample/smooth/radius, IRC:73 speed, SSD, hazard flags
src/elevation.py            cached elevation fetch (Open-Meteo/Open-Elevation) + lookup
src/intervention_planner.py clustering, risk/CMF scoring, IRC BoQ costing, knapsack optimiser
src/crash_history.py        optional iRAD/eDAR crash CSV loader + capped risk uplift
src/map_renderer.py         CSV/JSON, Folium map, KML, PWD brief, limitations report, run manifest
src/validation.py           ground-truth spot-check precision scoring
tests/                      physics, grade QC, two-way grade, knapsack, crash history,
                            manifest, golden regression, power model, plan metric,
                            KML, brief (74 tests)
data/                       committed Overpass + elevation caches (offline reproducibility)
docs/spotcheck/             annotated satellite mosaics for ground-truth verification
output/                     generated sheets, maps, KML, briefs (per corridor)
```

Dependencies are intentionally minimal — `requests`, `folium`, `pytest` only.
No GDAL/GeoPandas; setup runs in under a minute on Windows/Linux.

## Validation (honest accuracy)

`--validate` scores flagged sites against `data/ground_truth_spotcheck.csv` — 20 sites
manually inspected: 18 on satellite imagery (Google satellite + annotated Esri mosaics in
`docs/spotcheck/`) and 2 on Google Street View (Sep 2025 capture), where satellite was
inconclusive.
**Overall: 19/20 confirmed (95.0% precision).**

- **NH-55: 80% precision** (4/5 confirmed; the 1 miss is the Dhenkanal junction artefact,
  correctly demoted to `needs_junction_review`)
- **SH-65: 100% precision** (10/10 confirmed)
- **NH-26: 100% precision** (5/5 confirmed: 3 on satellite, 2 on Street View where canopy
  or town density made satellite inconclusive)
- `already_signed` is 0 in the current set — signage cannot be verified from satellite
  alone and requires Street View/field inspection (stated explicitly in every report)

Top-site spot-checks (abridged; full table in git history / limitations reports):
SH-65 through Maniabandha (High School + Police Station frontage), Beliapal (two schools +
Panchayat Office on-road), Gopalpur bend, Kuranja frontage, Siaria bend — all confirmed;
NH-55 open-road curve at (20.600579, 85.642314) confirmed on a visibly bending divided
carriageway.

## Limitations & failure modes

- **OSM geometry jitter** (5–15 m) can create/hide curves; node gaps >50 m are interpolated,
  not measured. Very tight hairpins (<60 m R) may be smoothed away.
- **Unmapped roadwork, faded markings, missing boards** are invisible to this tool —
  High sites need a physical verification visit before sanction.
- **Wet friction** can fall below f = 0.10 on polished surfaces, so dry ΔV is a lower bound;
  **night glare/fog** further degrades the dry-daylight model.
- Superelevation and upstream speeds are **design defaults, not surveyed values**
  (no measured 85th-percentile speeds or cross-fall).
- Settlement proximity is **centroid-based**; school-zone peak timings are not modelled.
- **Expected fatal/serious reductions are model estimates**, not observed crashes: the
  speed drop is inferred from the package CMF (Power Model exponent 2), assumes the treatment
  works through speed alone, and uses design upstream speeds. The pilot's measured V85
  before/after calibrates it.
- Ranking is by **modelled physics** unless an iRAD/eDAR export is passed via `--crash-csv`;
  iRAD geocodes can be off by hundreds of metres, so check uplifted sites against the FIR
  location. Costs are indicative SoR magnitudes, not tender estimates.
- **Town sections:** Inside towns (e.g. NH-26 RSH-002, Koraput), the corridor-default approach speed overstates ΔV; the real hazard there is two-wheeler/pedestrian conflict at a junction-bend. Settlement-aware approach speeds are a planned fix.
- **Grade QC clamps, it does not measure:** a genuinely >12% hairpin approach is held at 12%
  and flagged `grade_clamped`, so verify those sites on site (or use `--max-grade off`).
- **Traffic-calming points not fetched:** the Overpass query downloads road ways only, so speed humps and rumble strips mapped as separate OSM points are not seen. A village entry with mapped humps can still be flagged, and '0% traffic_calming' refers to way tags only.

## Next steps & how to contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) for full instructions. High-impact next tasks ready to pick up right now:

1. **Measured operating speeds:** upstream speeds are still corridor defaults (NH 80 / SH 70 km/h). Add an optional per-segment 85th-percentile speed CSV (spot-speed survey or telematics) that overrides `--upstream-nh/sh` where available, with unit tests.
2. **Add a new corridor preset:** Add a bounding box + cache in `src/fetch_osm.py` (e.g., another Odisha district SH/NH) and verify with `pytest`.
3. **Field / Street View signage check:** Update `already_signed` in `data/ground_truth_spotcheck.csv` for any site where existing advance boards or chevrons are confirmed.
4. **Fetch traffic-calming points:** add `node["traffic_calming"]` to the Overpass query and use it in the village-entry flag, with unit tests.

## Data and components

Everything needed to reproduce the results is committed; no API keys or paid services.

| Data | Files | Source |
|---|---|---|
| Highway centrelines, villages, schools, junctions | `data/sample_corridor.json` (NH-55), `data/corridor_rural_sh.json` (SH-65), `data/corridor_ghat_koraput.json` (NH-26) | OpenStreetMap via the Overpass API (cached raw JSON) |
| Elevation profiles | `data/elevation_nh55.json`, `data/elevation_rural_sh.json`, `data/elevation_ghat_nh26.json` | Open-Meteo Elevation API (SRTM-based DEM) |
| Ground-truth spot-check labels (20 sites) | `data/ground_truth_spotcheck.csv` | Manual review: Google satellite, Esri World Imagery, Google Street View (Sep 2025) |
| Annotated spot-check imagery | `docs/spotcheck/*.png` | Esri World Imagery mosaics |
| Golden regression results | `tests/golden_results.json` | Pinned outputs of the offline runs |
| Crash-history test fixture | `tests/fixtures/sample_irad_synthetic.csv` | **Synthetic** unit-test data, not real crash records |

Real crash records (iRAD/eDAR exports) are not included; the tool accepts them via
`--crash-csv` when a district provides them.

**Cost:** the software is **₹0** (MIT licence, open data, 3 Python dependencies) and runs on
a standard district-office laptop. The countermeasures it recommends carry indicative PWD
SoR costs (±30%): Medium curve package ₹40,000–₹65,000, village/school entry package
₹50,000–₹85,000, High-severity curve package ₹75,000–₹1,20,000 (see
[Outputs](#outputs-outputcorridor)).

## Data credits

- Highway/settlement geometry: © OpenStreetMap contributors, ODbL
  (https://www.openstreetmap.org/copyright), via the Overpass API.
- Elevation: Open-Meteo Elevation API (SRTM-based DEM); Open-Elevation (SRTM) fallback.
- Design physics: IRC:73-1980, *Geometric Design of Rural (Non-Urban) Roads*, Indian Roads Congress.
- Countermeasure codes: IRC:67-2022 (road signs), IRC:99-2018 (markings/rumble treatments).
- Crash Modification Factors: FHWA CMF Clearinghouse and iRAP guidance.
- Spot-check imagery: Google Maps satellite; Esri World Imagery (`docs/spotcheck/`).

## Demo, pitch and idea submission

- **Demo video (2 min):** https://drive.google.com/drive/folders/1c7eMXaAj4qWAjERb0FwMbpfOvtlCbbVd
- **Pitch deck:** https://drive.google.com/drive/folders/16q4huvzS2Vf8jhUvDpDK18GFfhIs2Y07
- **Idea submission (PDF):** https://drive.google.com/drive/folders/1Q1r9PxJ7OgXcojaduOmPt7gKG_NJZKl4

## Team

**Team WizCoders**

| Member | Role | Built |
|---|---|---|
| Joseph Jonathan Fernandes | Full-Stack, AI & Algorithm Engineer | Original PoC and CLI (`audit.py`); IRC:73 curve physics and the geometry smoothing pipeline (`src/geometry_physics.py`); hazard detection, risk scoring, CMF budget optimiser and IRC-tagged BoQ (`src/intervention_planner.py`); NH-26 ghat corridor; ground-truth validation (`src/validation.py`, `docs/spotcheck/`); CI workflow |
| Johann Kayne Pereira | Systems, GIS & Frontend Engineer | OSM and elevation data pipeline and caches (`src/fetch_osm.py`, `src/elevation.py`); direction-aware grades and grade QC; crash-history input (`src/crash_history.py`); outputs: Folium map, KML, PWD brief and run manifest (`src/map_renderer.py`); Power Model impact estimates; test suite and golden regression; demo video and pitch deck |

## License

MIT — see [LICENSE](LICENSE). Data remains under its respective licenses above (OSM ODbL).
