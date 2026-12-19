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

You should see **27 passed** and generated maps/briefs inside `output/<corridor>/`.

---

## 2. How the Codebase Fits Together

Every file has one clear job:

| File | What it does |
|---|---|
| `audit.py` | CLI entry point (`--corridor`, `--budget`, `--scenario`, `--offline`, `--validate`). |
| `src/fetch_osm.py` | Corridor presets, Overpass API download/caching, road filtering, and junction detection. |
| `src/elevation.py` | Cached SRTM/Open-Meteo elevation lookup and approach-grade calculation. |
| `src/geometry_physics.py` | 20 m resampling, Catmull-Rom + Gaussian smoothing, 80 m chord radius `R`, IRC:73 `V_safe` and grade-adjusted `SSD`. |
| `src/intervention_planner.py` | Clustering flagged points into Audit Sites, risk scoring (0–100), CMF ranges, IRC:67/99 BoQ costing, and greedy `--budget` selection. |
| `src/map_renderer.py` | Exports `pwd_intervention_sheet.csv/.json`, `corridor_audit_map.html`, `corridor_audit.kml`, `pwd_audit_brief.html`, and `limitations_and_validation.md`. |
| `src/validation.py` | Scores flagged sites against `data/ground_truth_spotcheck.csv`. |
| `tests/` | 27 automated unit & integration tests (also run automatically on GitHub Actions). |
| `data/` | Committed offline Overpass + elevation caches + `ground_truth_spotcheck.csv`. |

> **Note:** `submission/` is gitignored on purpose so pitch decks, PDFs, and large screenshots stay local and never bloat the public repo or CI.

---

## 3. Recommended Next Steps (Pick Any Task)

### Task A — Spot-check NH-26 Koraput Ghat *(Easiest, ~10 mins, zero Python required)*
Right now `data/ground_truth_spotcheck.csv` has 15 verified sites (5 on NH-55, 10 on SH-65) and **0 rows for `ghat_nh26_koraput`**.
1. Open `output/ghat_nh26_koraput/pwd_intervention_sheet.csv` (or `submission/assets/nh26_satellite_check.html` if available locally).
2. Click the Google Maps link for `RSH-001` through `RSH-005` in satellite view.
3. Append one row per site to `data/ground_truth_spotcheck.csv` using labels:
   - `confirmed_hazard` — real tight curve / village-school frontage visible
   - `osm_artifact` — straight road or ramp/digitising error
   - `already_signed` — only if verified via Street View or physical visit
4. Run `python audit.py --offline --corridor ghat_nh26_koraput --validate` to see the updated precision score automatically!

### Task B — Guard Against Steep SRTM Cliff Spillover *(Small Python PR)*
On tight ghat switchbacks (e.g., NH-26 `RSH-003` at `-67.66%`), 30 m SRTM DEM cells can sample an adjacent valley cliff instead of the roadbed.
1. Inspect grade calculation in `src/elevation.py` / `src/geometry_physics.py`.
2. Add a clean, documented guard (e.g., clamp unrealistic road grades beyond IRC:73 exceptional mountain limits or flag DEM anomalies) + a unit test in `tests/test_ghat_brief.py`.
3. Run `python -m pytest tests/ -q` to confirm all existing tests still pass.

### Task C — Add Another Rural Corridor Preset *(Medium PR)*
1. Add a new corridor entry in `src/fetch_osm.py` with its bounding box and `ref`.
2. Run `python audit.py --corridor <new_key>` once online to populate `data/*.json` caches.
3. Re-run with `--offline` and verify `pytest` passes.

---

## 4. Simple Git Workflow

Keep `main` always green (all 27+ tests passing):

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
