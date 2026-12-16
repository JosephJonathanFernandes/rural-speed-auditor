# Limitations & Validation — Rural Speed Auditor

Auto-generated data-quality report for this audit run. Read before acting on any site.

## Corridor coverage (this run)
- Highway ways audited: **4**  |  Settlements/schools captured: **1512**
- Total mapped centreline length: **~53.1 km**  |  Resampled profile points: **2658**
- Audit sites flagged: **7**
- Elevation/grade data: **provided (205 samples)**

## Corridor filtering & junction exclusion (this run)
- input_ways: **74**
- kept_ways: **10**
- excluded_ref_mismatch: **47**
- excluded_link: **3**
- excluded_roundabout: **1**
- excluded_toll_or_bridge_approach: **13**
- stitched_segments: **4**
- ref_filter: **NH 26**
- junction_nodes_degree_ge3: **0**
- Excluded: `highway=*_link`, `junction=roundabout`, toll ways, and short (<300 m) bridge-approach spans; contiguous same-ref ways stitched (≤250 m endpoint gaps, heading-continuity <60° at joins) before resampling
- Isolated chains <500 m that never stitched into the mainline (junction connectors/ramps/median crossovers) are profiled but not hazard-flagged — too short to establish a sustained through-traffic curve. Centripetal Catmull-Rom + 80 m chord + >120° junction-cusp guard suppress vertex artefacts at 55 m OSM spacing

## Dry vs. Wet/Night summary
- corridor: **ghat_nh26_koraput — NH-26 Koraput-Jeypore Ghat (hilly 2-lane)**
- scenario_mode: **compare**
- dry_flagged_points: **22**
- wet_flagged_points: **41**
- dry_high_risk_sites: **2**
- wet_high_risk_sites: **2**
- additional_sites_in_wet: **+3 sites (+0 high-risk)**
- dry_total_audit_sites: **7**
- wet_total_audit_sites: **10**
- dry_estimated_budget_inr: **456,000**
- wet_estimated_budget_inr: **612,000**
- primary_sheet_night_visibility_risk_sites: **7**
- junction_review_sites: **0**
- downhill_curve_sites: **3**
- budget_inr: **500,000**
- sites_within_budget: **7 (INR 456,000)**
- elevation_source: **data\elevation_ghat_nh26.json (205 samples; offline cache)**
- Wet mode: lateral friction f 0.15 → 0.10 and longitudinal SSD friction 0.35 → 0.25 (monsoon)
- `night_visibility_flag`: required SSD at V_upstream > 65 m low-beam range on a hazard segment without OSM `lit=yes`

## Spot-Check Precision & Failure Breakdown (ground truth)
- Spot-check: no ground-truth rows matched for ghat_nh26_koraput (see data/ground_truth_spotcheck.csv)


## OSM tag completeness on highway ways
- Missing `maxspeed`: **100.0%** of ways
- Missing `surface`: **75.0%** of ways
- Missing `name`: **100.0%** of ways (common for NH segments in OSM)
- With `traffic_calming`: **0.0%** of ways

## Node-density / geometry quality
- Median OSM node spacing on highways: **20.1 m** (resampling assumes linear interpolation between nodes)
- Node gaps > 50 m: **271** — curvature inside a large gap is interpolated, not measured; verify flagged sites on site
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
9. **No crash-history data:** sites are ranked by modelled physics, not by recorded crash severity. Cross-check with iRAD/eDAR (or state crash database) before prioritising capital works.
10. **Costs are indicative SoR estimates:** ±~30% depending on district schedule, embankment/visibility-clearing works, and GST/contingency treatment. Not a tender estimate.

## Recommended validation before PWD sanction
- Joint site visit (PWD + District Road Safety Committee) for every High site; photograph approach visibility and existing signage.
- Spot speed survey (85th percentile) on approaches to High/Medium sites.
- Confirm land/visibility issues (encroachment, parked trucks, market days) that signs alone will not fix.

*Data: OpenStreetMap contributors (ODbL). Physics: IRC:73-1980 geometric design (horizontal curves).*
