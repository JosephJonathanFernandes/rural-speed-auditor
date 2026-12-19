# Road Safety Hackathon 2027 — Portal Submission Copy
**Project:** `rural-speed-auditor`  
**Repository:** `https://github.com/JosephJonathanFernandes/rural-speed-auditor`  
**Team:** Team WizCoders — Joseph Jonathan Fernandes & Johann Pereira

> **How to use (Team WizCoders):** Copy-paste sections 1–8 directly into the Road Safety Hackathon 2027 portal. All metrics below are copied verbatim from offline runs of `python audit.py --offline --corridor all --budget 500000` and `data/ground_truth_spotcheck.csv`; each run's `output/<corridor>/run_manifest.json` records the SHA-256 of every input cache so judges can reproduce them exactly. See `submission/README.md` for the full 3-step submission checklist.

---

## 1. Theme
**Theme 01: Safer Speeds on Rural Roads and Highways**

---

## 2. Problem Definition
Indian rural National and State Highways kill drivers and pedestrians not merely because vehicles travel fast, but because road geometry and land use abruptly violate driver speed expectations—unmarked sharp curves, steep downhill approaches, and high-speed entries directly into unbuffered villages and schools. Because public map data lacks speed-limit, surface, and traffic-calming tags on nearly 100% of audited rural highway segments, State PWDs and District Road Safety Committees (DRSCs) lack a fast, low-cost way to screen hundreds of kilometres and prioritise limited intervention budgets before crashes occur.

---

## 3. Road Users and Place
- **Who gets hurt:** Vulnerable road users (pedestrians, schoolchildren, cyclists, two-wheelers) at unbuffered village/school frontages, and occupants of buses, trucks, and passenger cars running off the road at sharp horizontal curves and ghat descents.
- **Where:** Undivided two-lane State Highways, upgraded divided National Highways passing through peri-urban ribbon development, and hilly ghat corridors across India—demonstrated on three real Odisha corridors:
  - **NH-55 (Dhenkanal–Angul):** 175.6 km* upgraded divided highway passing college/village edges (`20.60°N–20.77°N`).
  - **SH-65 (Nayagarh):** 63.0 km undivided 2-lane rural highway threading dense village and school frontages (e.g., Maniabandha, Beliapal, Siaria, Gopalpur, Kuranja).
  - **NH-26 (Koraput–Jeypore Ghat):** 53.1 km hilly 2-lane corridor spanning 594–935 m elevation with tight curves (`R = 41.5–56.6 m`) and descending approaches.
- **When:** Peak risk compounds during **monsoon wet conditions** (reduced lateral and braking friction), **night-time driving** (required stopping sight distance exceeding 65 m low-beam headlight range on unlit stretches), and **school arrival/departure hours**.
- **National context (Hackathon Brief, 2024 Indian rural road statistics):** Rural roads account for **70.8% of road deaths**, and **70% of fatalities** are linked to speeding—making geometric speed-transition management an urgent, high-leverage intervention.

---

## 4. Proposed Solution
`rural-speed-auditor` is a lightweight, **offline-first, zero-cost Python CLI triage tool** built for State PWDs, NHAI, and DRSCs. Given a highway corridor (or bounding box), it:
1. Ingests real highway centrelines and nearby settlements/schools from OpenStreetMap (Overpass API) plus elevation profiles from Open-Meteo/SRTM, caching all JSON locally for reproducible offline runs.
2. Resamples centrelines at 20 m, removes digitising jitter with centripetal Catmull-Rom interpolation + Gaussian smoothing (σ ≈ 30 m, 140 m window), and computes horizontal curve radii over an 80 m chord.
3. Applies **IRC:73-1980** horizontal-curve physics (`V_safe = √(127·R·(e+f))`) and **grade-adjusted Stopping Sight Distance (SSD)** (`SSD = 0.278·V·2.5 + V²/(254·(f_long + G))`), comparing **Dry** (`f = 0.15, f_long = 0.35`) vs. **Wet/Monsoon** (`f = 0.10, f_long = 0.25`) and flagging **night-visibility risk** (`SSD > 65 m` without `lit=yes`). Approach grades pass a **grade-QC step** (3-point longitudinal median, then clamp to ±12%) and, on two-way roads, are checked in **both travel directions**, keeping the more downhill approach.
4. Outputs an engineering-ready PWD package in `output/<corridor>/`:
   - `pwd_intervention_sheet.csv` / `.json` (ranked sites, GPS + Google Maps links, ΔV, radius, grade, `approach_direction`, `grade_clamped`, `crash_count_250m`, `crash_uplift`, CMF, IRC codes, INR cost, `within_budget`)
   - `corridor_audit_map.html` (interactive Folium speed-profile map, 0.15–0.20 MB)
   - `pwd_audit_brief.html` (printable DRSC/PWD dossier with itemized BoQ and field checkboxes)
   - `corridor_audit.kml` (zero-dependency XML for Google Earth / field apps)
   - `limitations_and_validation.md` (auto-generated tag-gap, geometry-quality, grade-QC, and spot-check precision report)
   - `run_manifest.json` (provenance: tool version, every parameter, SHA-256 of every input file, headline counts)
5. Optionally takes an **iRAD/eDAR crash export** (`--crash-csv`): each fatal/grievous crash within 250 m adds +5 risk points (max +20), shown next to the modelled score. It is off by default; the demo runs are pure physics.

---

## 5. Novelty
Unlike reactive **driver-facing alert apps** (which require smartphone adoption, network coverage, and per-driver compliance), `rural-speed-auditor` delivers **infrastructure-first engineering triage** that fixes the road environment itself for *every* road user—even at night or without a phone:
- **Anti-artefact geometry pipeline for sparse OSM data:** Combines centripetal Catmull-Rom smoothing, 80 m sliding-chord circumcircle radii, median-of-5 filtering, >120° cusp guarding, dual-carriageway deduplication (≤60 m), and automatic `needs_junction_review` demotion (R < 25 m or degree ≥ 3 intersection proximity).
- **Direction-aware, QC'd elevation-grade SSD + monsoon sensitivity:** Directly integrates downhill grade `G` into IRC:73 SSD and flags compounding downhill-curve hazards (approach grade ≤ −4% into ΔV ≥ 20 km/h curves) for **both directions of travel** on two-way roads, after a median-then-clamp grade QC that stops SRTM cliff artefacts inflating braking distances; plus side-by-side Dry vs. Wet/Monsoon escalation.
- **CMF-backed exact budget optimiser:** Instead of dumping an unranked map, `--budget 500000` solves an **exact 0/1 knapsack** that maximises total expected risk reduction (risk score × CMF) within the cap, mapped to **IRC:67-2022** (signs/chevrons) and **IRC:99-2018** (rumble strips/markings/studs) BoQ packages. Open-road sites are funded first; junction-review sites only compete for leftover budget.
- **Radical transparency by default:** Every run auto-generates an explicit failure-modes report, ground-truth precision score, and a SHA-256 `run_manifest.json`; the README headline numbers are locked by golden regression tests (52 automated tests).

---

## 6. Road Safety Impact
- **Measurable countermeasure effectiveness (FHWA CMF Clearinghouse & iRAP guidance):**
  - **High-severity curve package** (advance warning boards + chevrons + thermoplastic rumble strips + solar road studs, ₹75,000–₹1,20,000; indicative ₹98,000/site): **16–25% curve crash reduction** (midpoint 20.5%).
  - **Village-entry package** (gateway speed signage + rumble strips + zebra/school-zone markings, ₹50,000–₹85,000; indicative ₹68,000/site): **15–22% speed-related crash reduction** (midpoint 18.5%).
  - **Medium-severity curve package** (advance curve warning + chevrons + speed-limit signs, ₹40,000–₹65,000; indicative ₹52,000/site): **10–18% crash reduction** (midpoint 14.0%).
- **Budget ROI per lakh (`--budget 500000` offline demo):**
  - On **SH-65 Nayagarh** (full plan ₹10,72,000 across 16 sites), the exact knapsack optimiser selects the **optimal 7-site plan for ₹4,60,000** (`RSH-001` through `RSH-007`), delivering risk-reduction-per-lakh scores from **14.86 down to 8.11** (capturing the single curved transition plus 6 priority school/village gateways within a single ₹5 lakh district tranche).
  - On **NH-55** (5 sites, ₹3,54,000) and **NH-26 Ghat** (7 sites, ₹4,56,000), the entire dry-weather shortlist fits inside ₹5 lakh with **risk-reduction-per-lakh up to 18.83** (`NH-55 RSH-005`, pending junction review), **16.88** (`NH-55 RSH-001`), and **17.82** (`NH-26 RSH-003`).
- **Time-to-triage compression:** Screens **291.7 km** of real Odisha highways in **~1 minute offline** with 3 lightweight Python dependencies (`requests`, `folium`, `pytest`).

---

## 7. Evidence
### Three-Corridor Odisha Results (`python audit.py --offline --corridor all --budget 500000`)

| Corridor | Type | Length | Dry Sites | Wet Sites | Dry High | Wet High | Downhill Curves | Night-Risk Sites | Dry Budget (INR) | Wet Budget (INR) | ₹5L Selected |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **NH-55 Dhenkanal–Angul** | Divided NH | 175.6 km* | 5 | 5 (+0) | 1 | 2 (+1) | 1 | 5 | ₹3,54,000 | ₹4,00,000 | 5 (₹3,54,000) |
| **SH-65 Nayagarh** | Undivided 2-lane SH | 63.0 km | 16 | 17 (+1) | 0 | 0 (+0) | 0 | 16 | ₹10,72,000 | ₹11,24,000 | 7 (₹4,60,000) |
| **NH-26 Koraput–Jeypore Ghat** | Hilly 2-lane NH | 53.1 km | 7 | 10 (+3) | 2 | 2 (+0) | 3 | 7 | ₹4,56,000 | ₹6,12,000 | 7 (₹4,56,000) |

\*Dual-carriageway centreline sum (17 stitched segments).

### Key Empirical Findings
1. **OSM safety-tag blind spots (why automated physics is essential):**
   - Missing `maxspeed`: **100.0%** on NH-55, **100.0%** on SH-65, **100.0%** on NH-26.
   - Missing `surface`: **100.0%** on NH-55, **100.0%** on SH-65, **75.0%** on NH-26.
   - Ways with `traffic_calming`: **0.0%** across all three corridors.
2. **Undivided rural density burden:** SH-65 generates **16 sites in 63.0 km (~1 site every 3.9 km)**—over **3×** the total sites of the 175.6 km NH-55—dominated by unbuffered village and school entries (15/16 sites).
3. **Direction-aware grades on the ghat:** checking two-way NH-26 in both travel directions raises downhill-into-curve flagged points from **5 → 7 (dry)** and **8 → 14 (wet)**; **4 of 7** NH-26 sites have their worst approach against the OSM digitising direction, which a one-direction check would have missed.
4. **Monsoon (wet) escalation:** Dropping lateral/longitudinal friction (`f: 0.15→0.10`, `f_long: 0.35→0.25`) **doubles High-risk sites on NH-55 (1→2)**, adds **+1 site on SH-65 (16→17)**, and adds **+3 sites (+19 flagged points, 22→41) on NH-26 Ghat**.
5. **Honest ground-truth spot-check validation (`data/ground_truth_spotcheck.csv`):**
   - **SH-65 Nayagarh:** **10/10 confirmed (100.0% precision)** via Google satellite and Esri mosaics (e.g., Maniabandha High School + Police Station, Beliapal schools, Gopalpur bend, Kuranja, Siaria).
   - **NH-55 Dhenkanal–Angul:** **4/5 confirmed (80.0% precision)**; the 1 non-confirmed site (`RSH-005`, R = 14.6 m) was an interchange-ramp artefact—**correctly demoted** by the tool to `needs_junction_review` so the true open-road curve (`RSH-001`, R = 86.6 m) ranks first.
   - **NH-26 Koraput–Jeypore Ghat:** **0 ground-truth rows currently matched** (explicitly flagged as pending manual satellite/field verification). A raw `−67.66%` grade at `RSH-003` comes from **30 m SRTM DEM cell spillover onto adjacent valley cliffs at tight ghat switchbacks**; the built-in grade QC now holds it at −12% (`grade_clamped = true`), cutting its dry stopping sight distance from **325 m to 103 m**. **211 of 2,658** NH-26 profile points are clamped and flagged for field verification. Fusing PWD longitudinal survey / LiDAR profiles remains the field-deployment fix.
   - **Signage caveat:** `already_signed = 0` in the current set because existing boards cannot be verified from satellite imagery alone—field or Street View inspection is mandatory before sanction.

---

## 8. Feasibility
- **Target deploying agencies:** Odisha Works Department / State PWD divisions, National Highways Authority of India (NHAI) Project Implementation Units, and District Road Safety Committees (DRSCs).
- **Software & deployment cost:** **₹0 license cost.** Open-source MIT license, zero paid APIs, runs offline on a standard district-office laptop (`requests`, `folium`, `pytest` — no GDAL/GeoPandas stack).
- **Indicative unit implementation cost (PWD SoR magnitude, ±30%):**
  - Medium curve package: **₹40,000–₹65,000** (indicative ₹52,000)
  - Village/school entry package: **₹50,000–₹85,000** (indicative ₹68,000)
  - High-severity curve package: **₹75,000–₹1,20,000** (indicative ₹98,000)
- **Post-pilot workflow (no new procurement portal needed):**
  1. Engineer runs `audit.py` on a district corridor (~1 minute) and imports `corridor_audit.kml` into Google Earth/mobile field app.
  2. Joint PWD + DRSC site visit uses `pwd_audit_brief.html` checkboxes to photograph existing boards, verify 85th-percentile speeds and `grade_clamped` sites, and re-run with `--crash-csv` on the district's iRAD/eDAR export so recorded fatal/grievous crashes lift site priority.
  3. Committee sanctions the top-ranked within-budget BoQ tranche under IRC:67-2022 / IRC:99-2018.
