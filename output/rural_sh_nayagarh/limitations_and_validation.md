# Limitations & Validation — Rural Speed Auditor

Auto-generated data-quality report for this audit run. Read before acting on any site.

## Corridor coverage (this run)
- Highway ways audited: **1**  |  Settlements/schools captured: **162**
- Total mapped centreline length: **~63.0 km**  |  Resampled profile points: **3153**
- Audit sites flagged: **16**
- Elevation/grade data: **provided (167 samples)**

## Corridor filtering & junction exclusion (this run)
- input_ways: **52**
- kept_ways: **5**
- excluded_ref_mismatch: **38**
- excluded_link: **0**
- excluded_roundabout: **0**
- excluded_toll_or_bridge_approach: **9**
- stitched_segments: **1**
- ref_filter: **SH 65**
- junction_nodes_degree_ge3: **0**
- Excluded: `highway=*_link`, `junction=roundabout`, toll ways, and short (<300 m) bridge-approach spans; contiguous same-ref ways stitched (≤250 m endpoint gaps, heading-continuity <60° at joins) before resampling
- Isolated chains <500 m that never stitched into the mainline (junction connectors/ramps/median crossovers) are profiled but not hazard-flagged — too short to establish a sustained through-traffic curve. Centripetal Catmull-Rom + 80 m chord + >120° junction-cusp guard suppress vertex artefacts at 55 m OSM spacing

## Dry vs. Wet/Night summary
- corridor: **rural_sh_nayagarh — SH-65 Nayagarh (undivided 2-lane rural SH)**
- scenario_mode: **compare**
- dry_flagged_points: **438**
- wet_flagged_points: **442**
- dry_high_risk_sites: **0**
- wet_high_risk_sites: **0**
- additional_sites_in_wet: **+1 sites (+0 high-risk)**
- dry_total_audit_sites: **16**
- wet_total_audit_sites: **17**
- dry_estimated_budget_inr: **1,072,000**
- wet_estimated_budget_inr: **1,124,000**
- primary_sheet_night_visibility_risk_sites: **16**
- junction_review_sites: **0**
- downhill_curve_sites: **0**
- budget_inr: **500,000**
- sites_within_budget: **7 (INR 460,000)**
- elevation_source: **data/elevation_rural_sh.json (167 samples; offline cache)**
- grade_qc: **3-point median then clamp to ±12%**
- grade_clamped_profile_points: **65**
- crash_history: **not used (pass --crash-csv iRAD/eDAR export)**
- Wet mode: lateral friction f 0.15 → 0.10 and longitudinal SSD friction 0.35 → 0.25 (monsoon)
- `night_visibility_flag`: required SSD at V_upstream > 65 m low-beam range on a hazard segment without OSM `lit=yes`

## Spot-Check Precision & Failure Breakdown (ground truth)
- inspected_sites: 10 (confirmed_hazard=10, already_signed=0, osm_artifact=0)
- precision_all (confirmed/inspected): 100.0%
- precision_decisive (confirmed/(confirmed+osm_artifact)): 100.0%
- Note: signage cannot be verified from satellite imagery alone; already_signed requires Street View/field inspection (0 in current GT set).


## OSM tag completeness on highway ways
- Missing `maxspeed`: **100.0%** of ways
- Missing `surface`: **100.0%** of ways
- Missing `name`: **0.0%** of ways (common for NH segments in OSM)
- With `traffic_calming`: **0.0%** of ways

## Elevation grade QC (this run)
- Profile points whose approach grade was clamped after the 3-point median: **65** of 3153
- Audit sites carrying a clamped grade (`grade_clamped`): **0** — DEM artefact or genuinely steep; verify on site
- Sites whose worst approach is against the OSM digitised direction (`approach_direction = reverse`): **3**
- Two-way roads are checked in both travel directions and keep the more downhill approach; `oneway=yes` carriageways use the digitised direction only

## Node-density / geometry quality
- Median OSM node spacing on highways: **97.2 m** (resampling assumes linear interpolation between nodes)
- Node gaps > 50 m: **265** — curvature inside a large gap is interpolated, not measured; verify flagged sites on site
- Ways with <7 resampled points (140 m) cannot be curve-assessed and are excluded from curvature flags

## Explicit real-world failure modes
1. **OSM geometry jitter / digitising error:** node placement errors of 5–15 m can create phantom curves or mask real ones. Mitigated by 20 m resampling + 140 m Gaussian smoothing + sustained-window rule, but tight (<60 m radius) hairpins may be smoothed away.
2. **Unmapped roadwork / diversions:** temporary chicanes, diversions and barricades are rarely in OSM. Every High site needs a physical verification visit before funds are sanctioned.
3. **Faded / missing markings & signage:** the audit assumes posted signage matches OSM statutory speed limits; faded chevrons or missing advance boards are invisible to this tool.
4. **Night glare & visibility:** headlight glare, fog line / lack of edge delineation, and unlit village crossings degrade real safety below the dry-daylight IRC model.
5. **Rain-reduced friction:** IRC:73 design f=0.15 drops in wet conditions (effective f can fall below 0.10 on polished rural surfaces); V_safe scales as sqrt(f), so wet-weather safe speeds are ~15–20% lower than tabulated here. Treat delta_V as a dry-weather lower bound.
6. **Superelevation assumed, not measured:** e=0.07 is the IRC design value; older rural curves may have adverse camber or worn cross-fall, lowering true V_safe.
7. **Speed = operating-speed proxy:** upstream speed is the corridor default (NH 80 / SH 70 km/h, or OSM `maxspeed` if tagged), not a measured 85th-percentile speed. Site speed surveys are recommended for High sites.
8. **Settlement proximity is centroid-based:** large village polygons are reduced to centroids; a curve 300 m from a centroid may still be inside the built-up frontage. School-zone timing (arrival/departure peaks) is not modelled.
9. **Crash history is optional:** unless `--crash-csv` is passed, sites are ranked by modelled physics only. With an iRAD/eDAR export, each fatal/grievous crash within 250 m adds +5 risk points (max +20); iRAD geocodes can be off by hundreds of metres, so check uplifted sites against the FIR location.
10. **Costs are indicative SoR estimates:** ±~30% depending on district schedule, embankment/visibility-clearing works, and GST/contingency treatment. Not a tender estimate.

## Speed-to-harm estimate (Power Model)
- Expected fatal/serious reductions use the Nilsson Power Model with exponents 4 (fatal) and 3 (serious); change them with --power-fatal / --power-serious. They are reported only and never change ranking or budget selection.
- The mean-speed reduction at each site is derived from its package CMF by reading the CMF as an all-injury crash reduction with Power Model exponent 2: v_after = v_before x sqrt(1 - CMF). The speed reduction is inferred, not measured, and the estimate is not independent of the CMF: it re-expresses it, assuming the treatment works through speed alone.
- Hence expected reduction = 1 - (1 - CMF)^(p/2): identical for every site with the same package; site speed (v_before = assumed upstream speed) only sets the predicted v_after_kmh.
- These are model estimates, not observed crashes. A pilot's before/after V85 measurements calibrate them (see Pilot KPIs).
- Plan-level figure: Selected ₹5,00,000 plan: mean expected fatal-crash reduction 32.5% at 7 open-road sites

## Pilot KPIs
- Primary KPI: 85th-percentile speed (V85) at each treated site, measured with a radar gun before treatment and 30 days after, compared with the site's predicted v_after_kmh.
- Long-term KPI: fatal + grievous iRAD/eDAR crashes within 250 m of each treated site over 3 years, re-assessed by re-running with --crash-csv.

## Recommended validation before PWD sanction
- Joint site visit (PWD + District Road Safety Committee) for every High site; photograph approach visibility and existing signage.
- Spot speed survey (85th percentile) on approaches to High/Medium sites.
- Confirm land/visibility issues (encroachment, parked trucks, market days) that signs alone will not fix.

*Data: OpenStreetMap contributors (ODbL). Physics: IRC:73-1980 geometric design (horizontal curves).*
