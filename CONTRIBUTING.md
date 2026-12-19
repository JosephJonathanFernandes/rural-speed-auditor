# Contributing & Teammate Guide (`rural-speed-auditor`)

Welcome to **Team WizCoders**! This guide is written so you can go from zero to contributing cleanly in under 5 minutes—without needing GIS tools like GDAL or GeoPandas.

---

## 1. Local Setup (3 Commands)

Requires **Python 3.10+**.

```bash
git clone https://github.com/JosephJonathanFernandes/rural-speed-auditor.git
cd rural-speed-auditor
pip install -r requirements.txt
```

Verify your setup immediately:

```bash
python -m pytest tests/ -q
python audit.py --offline --corridor all --budget 500000
```

You should see **74 passed** and generated maps/briefs inside `output/<corridor>/`.

---

## 2. How the Codebase Fits Together

Every file has one clear job:

| File | What it does |
|---|---|
| `audit.py` | CLI entry point (`--corridor`, `--budget`, `--scenario`, `--offline`, `--validate`, `--max-grade`, `--crash-csv`). |
| `src/fetch_osm.py` | Corridor presets, Overpass API download/caching, road filtering, and junction detection. |
| `src/elevation.py` | Cached SRTM/Open-Meteo elevation lookup and grade QC (3-point median, then ±12% clamp). |
| `src/geometry_physics.py` | 20 m resampling, Catmull-Rom + Gaussian smoothing, 80 m chord radius `R`, IRC:73 `V_safe`, direction-aware approach grades and grade-adjusted `SSD`. |
| `src/intervention_planner.py` | Clustering flagged points into Audit Sites, risk scoring (0–100), CMF ranges, IRC:67/99 BoQ costing, and exact knapsack `--budget` selection. |
| `src/map_renderer.py` | Exports `pwd_intervention_sheet.csv/.json`, `corridor_audit_map.html`, `corridor_audit.kml`, `pwd_audit_brief.html`, `limitations_and_validation.md`, and `run_manifest.json`. |
| `src/crash_history.py` | Optional iRAD/eDAR crash CSV loader (`--crash-csv`) and the capped +5/crash risk uplift. |
| `src/validation.py` | Scores flagged sites against `data/ground_truth_spotcheck.csv`. |
| `tests/` | 74 automated unit, integration and golden-regression tests (GitHub Actions runs them on Python 3.10 and 3.12). `tests/fixtures/sample_irad_synthetic.csv` is synthetic test data only. |
| `data/` | Committed offline Overpass + elevation caches + `ground_truth_spotcheck.csv`. |

> **Note:** `submission/` is gitignored on purpose so pitch decks, PDFs, and large screenshots stay local and never bloat the public repo or CI.

---

## 3. Recommended Next Steps (Pick Any Task)

### Task A — Street View signage check *(Easiest, ~10 mins, zero Python required)*
NH-26 is now verified: `data/ground_truth_spotcheck.csv` has 20 sites (5 NH-55, 10 SH-65, 5 NH-26), 19 confirmed. The remaining gap is signage: `already_signed` is still 0 because boards cannot be seen from satellite imagery.
1. Open any corridor's `pwd_intervention_sheet.csv`.
2. Open each site's Google Maps link in Street View and look for existing advance warning boards, chevrons, barriers or mirrors.
3. Update the site's row in `data/ground_truth_spotcheck.csv` using labels:
   - `confirmed_hazard` — real tight curve / village-school frontage visible
   - `osm_artifact` — straight road or ramp/digitising error
   - `already_signed` — only if verified via Street View or physical visit
4. Run `python audit.py --offline --corridor all --validate` to see the updated precision scores automatically!

### Task B — Measured Operating Speeds *(Small Python PR)*
Upstream speeds are corridor defaults (NH 80 / SH 70 km/h), not measured 85th-percentile speeds. (The SRTM cliff-spill guard that used to be listed here is done: see `clean_grades` in `src/elevation.py`.)
1. Add an optional `--speed-csv` (lat, lon, v85_kmh) that overrides the default upstream speed for profile points within ~200 m of a survey point.
2. Add unit tests, and confirm the default offline run is unchanged (`tests/test_golden.py` passes untouched).
3. Run `python -m pytest tests/ -q` to confirm all tests still pass.

### Task C — Add Another Rural Corridor Preset *(Medium PR)*
1. Add a new corridor entry in `src/fetch_osm.py` with its bounding box and `ref`.
2. Run `python audit.py --corridor <new_key>` once online to populate `data/*.json` caches.
3. Re-run with `--offline`, then run `python tests/test_golden.py --update`, add the corridor to the README Key results table, and verify `pytest` passes.

---

## 4. Simple Git Workflow

Keep `main` always green (all 74+ tests passing):

```bash
git checkout -b feat/your-task-name
# make edits
python -m pytest tests/ -q
git status
git add <only-your-intended-files>
git commit -m "feat: short clear summary"
git push -u origin feat/your-task-name
```

Then open a Pull Request on GitHub (GitHub Actions will automatically run `pytest`).

### Quick Rules of Thumb
- **Do not** commit `submission/` or temporary screenshots (already in `.gitignore`).
- **Do not** add heavy GIS packages (`geopandas`, `gdal`, `shapely`) to `requirements.txt` — keeping setup under 1 minute on Windows is a core design feature.
- **Never** invent or inflate accuracy numbers; always let `audit.py --validate` compute them from `data/ground_truth_spotcheck.csv`.
