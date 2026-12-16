"""Outputs: CSV/JSON intervention sheet, Folium map, limitations & validation report."""
from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path

from .geometry_physics import haversine_m

CSV_FIELDS = ["site_id", "lat", "lon", "google_maps_link", "hazard_type", "severity",
              "risk_score", "v_upstream_kmh", "v_safe_kmh", "delta_v_kmh", "min_radius_m",
              "nearest_settlement", "dist_settlement_m", "night_visibility_flag", "ssd_m", "lit",
              "needs_junction_review", "carriageways_affected", "downhill_curve_flag",
              "approach_grade", "grade_pct", "within_budget",
              "cmf_reduction_pct_low", "cmf_reduction_pct_high", "cmf_reduction_pct_mid",
              "risk_reduction_per_lakh", "cmf_source",
              "recommended_countermeasures",
              "estimated_cost_inr_low", "estimated_cost_inr_high", "estimated_cost_inr",
              "way_id", "n_flagged_points"]


def douglas_peucker(coords, tolerance_m=5.0):
    """Simplify [(lat,lon),...] with Douglas-Peucker (~5 m). Coordinates rounded to 6 dp."""
    if len(coords) <= 2:
        return [(round(a, 6), round(b, 6)) for a, b in coords]
    lat0 = coords[0][0]
    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110540.0
    pts = [(lon * kx, lat * ky) for lat, lon in coords]

    def perp_dist(p, a, b):
        if a == b:
            return math.dist(p, a)
        (x1, y1), (x2, y2), (x3, y3) = a, p, b
        num = abs((y3 - y1) * x2 - (x3 - x1) * y2 + x3 * y1 - y3 * x1)
        return num / math.dist(a, b)

    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            continue
        dmax, idx = 0.0, -1
        for k in range(i + 1, j):
            d = perp_dist(pts[k], pts[i], pts[j])
            if d > dmax:
                dmax, idx = d, k
        if dmax > tolerance_m and idx > 0:
            keep[idx] = True
            stack.append((i, idx))
            stack.append((idx, j))
    return [(round(coords[i][0], 6), round(coords[i][1], 6)) for i in range(len(coords)) if keep[i]]


def write_sheet(sites, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "pwd_intervention_sheet.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for s in sites:
            w.writerow(s)
    json_path = output_dir / "pwd_intervention_sheet.json"
    with json_path.open("w", encoding="utf-8") as fh:
        json.dump(sites, fh, indent=2)
    return csv_path, json_path


def _speed_colour(v_safe, v_up):
    if v_safe is None or v_up is None:
        return "gray"
    delta = v_up - v_safe
    if delta >= 35:
        return "red"
    if delta >= 20:
        return "orange"
    return "green"


def _grouped_speed_runs(profiles, max_gap_m=120.0):
    """Group consecutive same-colour profile points into polylines (per way, gap-safe)."""
    runs, cur, cur_colour, prev = [], [], None, None
    for p in profiles:
        colour = _speed_colour(p.get("v_safe"), p.get("v_upstream"))
        gap_break = (prev is not None and p.get("way_id") != prev.get("way_id"))
        if not gap_break and prev is not None:
            gap_break = haversine_m(prev["lat"], prev["lon"], p["lat"], p["lon"]) > max_gap_m
        if cur and (colour != cur_colour or gap_break):
            if len(cur) >= 2:
                runs.append((cur_colour, cur))
            cur = []
        cur.append((p["lat"], p["lon"]))
        cur_colour = colour
        prev = p
    if len(cur) >= 2:
        runs.append((cur_colour, cur))
    return runs


def write_map(ways, profiles, sites, output_dir, settlements=None, summary=None, corridor_name="NH-55"):
    summary = summary or {}
    import folium  # deferred so core physics/tests don't require it

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if sites:
        clat = statistics.fmean(s["lat"] for s in sites)
        clon = statistics.fmean(s["lon"] for s in sites)
    elif ways:
        coords = [c for w in ways for c in w["coords"]]
        clat = statistics.fmean(c[0] for c in coords)
        clon = statistics.fmean(c[1] for c in coords)
    else:
        clat, clon = 20.75, 85.35

    m = folium.Map(location=[clat, clon], zoom_start=11, tiles="OpenStreetMap")
    # simplified grey underlay (Douglas-Peucker ~5 m; full 20 m resolution kept for maths)
    for w in ways:
        folium.PolyLine(douglas_peucker(w["coords"][::5] + [w["coords"][-1]] if len(w["coords"]) > 5 else w["coords"], 5.0),
                        color="#555555", weight=4, opacity=0.45).add_to(m)
    for s in (settlements or []):
        folium.CircleMarker([round(s["lat"], 6), round(s["lon"], 6)], radius=3, color="purple",
                            fill=True, fill_opacity=0.8,
                            popup=f"{s.get('kind','')} {s.get('name','')}").add_to(m)
    # colour-coded speed profile as grouped polylines (not per-point markers)
    for colour, coords in _grouped_speed_runs(profiles):
        folium.PolyLine(douglas_peucker(coords, 5.0), color=colour, weight=3, opacity=0.9).add_to(m)
    for s in sites:
        colour = {"High": "red", "Medium": "orange"}.get(s["severity"], "purple")
        popup = (
            f"<b>{s['site_id']} — {s['severity']}</b><br>"
            f"Hazard: {s['hazard_type']}<br>"
            f"V_upstream: {s['v_upstream_kmh']} km/h<br>"
            f"V_safe (IRC:73): {s['v_safe_kmh']} km/h<br>"
            f"ΔV: {s['delta_v_kmh']} km/h<br>"
            f"Min radius: {s['min_radius_m']} m<br>"
            f"Risk score: {s['risk_score']}<br>"
            f"Night visibility risk: {'YES' if s.get('night_visibility_flag') else 'no'} (SSD {s.get('ssd_m')} m, lit={s.get('lit')})<br>"
            f"Downhill curve: {'YES — grade-assisted braking risk' if s.get('downhill_curve_flag') else 'no'} (approach grade {s.get('approach_grade', 0)})<br>"
            f"Junction review: {'YES (tight radius / near intersection)' if s.get('needs_junction_review') else 'no'} | Carriageways affected: {s.get('carriageways_affected', 1)}<br>"
            f"CMF crash reduction: {s.get('cmf_reduction_pct_low', '-')}-{s.get('cmf_reduction_pct_high', '-')}% ({s.get('cmf_source', '')})<br>"
            f"Risk reduction / lakh: {s.get('risk_reduction_per_lakh', '-')} | Within budget: {s.get('within_budget', False)}<br>"
            f"Fix: {s['recommended_countermeasures']}<br>"
            f"Est. cost: ₹{s['estimated_cost_inr_low']:,}–₹{s['estimated_cost_inr_high']:,}<br>"
            f"<a href='{s['google_maps_link']}' target='_blank'>Open in Google Maps</a>")
        icon_name = "info-sign" if s.get("needs_junction_review") else "exclamation-sign"
        folium.Marker([s["lat"], s["lon"]], popup=folium.Popup(popup, max_width=320),
                      icon=folium.Icon(color=colour, icon=icon_name)).add_to(m)
    # floating legend + summary box (presentation-ready)
    total_km = summary.get("total_km", 0.0)
    budget = summary.get("total_cost_inr", sum(s.get("estimated_cost_inr", 0) for s in sites))
    legend_html = f"""
    <div style="position: fixed; bottom: 20px; left: 20px; z-index: 9999; background: white;
                border: 2px solid #444; border-radius: 8px; padding: 10px 14px; font-family: sans-serif;
                font-size: 12px; line-height: 1.5; max-width: 320px; box-shadow: 2px 2px 6px rgba(0,0,0,.3);">
      <b style="font-size:14px;">Rural Speed Auditor — {corridor_name}</b><br>
      Audited: <b>{total_km} km</b> &nbsp;|&nbsp; Sites: <b>{len(sites)}</b><br>
      Dry high-risk: <b>{summary.get('dry_high', '-')}</b> &nbsp;|&nbsp; Wet high-risk: <b>{summary.get('wet_high', '-')}</b><br>
      Est. PWD budget: <b>INR {budget:,}</b><br>
      District budget cap: <b>{('INR ' + format(summary.get('budget_inr'), ',')) if summary.get('budget_inr') else 'not set'}</b> &nbsp;|&nbsp; Sites within budget: <b>{summary.get('within_budget_n', '-')}</b><br>
      <span style="color:blue;">&#9432;</span> = junction-review site (demoted in ranking, still inspect) &nbsp;|&nbsp; KML export: corridor_audit.kml<br>
      <span style="color:green;">&#9608;</span> OK &nbsp;
      <span style="color:orange;">&#9608;</span> ΔV 20–34 &nbsp;
      <span style="color:red;">&#9608;</span> ΔV ≥35 (red marker = High site)<br>
      <span style="color:purple;">&#9679;</span> Village / school &nbsp;|&nbsp; IRC:73 V=√(127·R·(e+f))
    </div>"""
    m.get_root().html.add_child(folium.Element(legend_html))
    out = output_dir / "corridor_audit_map.html"
    m.save(str(out))
    return out


KML_COLOURS = {"High": "ff0000ff", "Medium": "ff00a5ff", "Village Entry": "ffff00ff"}  # aabbggrr


def write_kml(sites, output_dir, corridor_name="corridor"):
    """Google Earth / field-app KML via stdlib only. Colour-coded placemarks."""
    import xml.etree.ElementTree as ET

    ns = "http://www.opengis.net/kml/2.2"
    ET.register_namespace("", ns)
    kml = ET.Element(f"{{{ns}}}kml")
    doc = ET.SubElement(kml, f"{{{ns}}}Document")
    name = ET.SubElement(doc, f"{{{ns}}}name")
    name.text = f"Rural Speed Auditor — {corridor_name}"
    for sev, colour in KML_COLOURS.items():
        style = ET.SubElement(doc, f"{{{ns}}}Style", {"id": f"style-{sev.split()[0].lower()}"})
        icon_style = ET.SubElement(style, f"{{{ns}}}IconStyle")
        c = ET.SubElement(icon_style, f"{{{ns}}}color"); c.text = colour
        ls = ET.SubElement(style, f"{{{ns}}}LineStyle")
        lc = ET.SubElement(ls, f"{{{ns}}}color"); lc.text = colour
    for s in sites:
        pm = ET.SubElement(doc, f"{{{ns}}}Placemark")
        nm = ET.SubElement(pm, f"{{{ns}}}name")
        nm.text = f"{s['site_id']} [{s['severity']}]"
        st = ET.SubElement(pm, f"{{{ns}}}styleUrl")
        st.text = f"#style-{s['severity'].split()[0].lower()}"
        desc = ET.SubElement(pm, f"{{{ns}}}description")
        desc.text = (
            f"Hazard: {s.get('hazard_type','')}\n"
            f"V_upstream: {s.get('v_upstream_kmh')} km/h | V_safe: {s.get('v_safe_kmh')} km/h | "
            f"delta_V: {s.get('delta_v_kmh')} km/h | Min radius: {s.get('min_radius_m')} m\n"
            f"Risk score: {s.get('risk_score')} | needs_junction_review: {s.get('needs_junction_review')} | "
            f"carriageways_affected: {s.get('carriageways_affected', 1)}\n"
            f"Downhill curve: {s.get('downhill_curve_flag')} (approach grade {s.get('approach_grade', 0)}, "
            f"SSD {s.get('ssd_m')} m)\n"
            f"CMF crash reduction: {s.get('cmf_reduction_pct_low','-')}-{s.get('cmf_reduction_pct_high','-')}% "
            f"({s.get('cmf_source','')}) | Risk reduction/lakh: {s.get('risk_reduction_per_lakh','-')}\n"
            f"Fix: {s.get('recommended_countermeasures','')}\n"
            f"Est. cost INR: {s.get('estimated_cost_inr_low','-')} - {s.get('estimated_cost_inr_high','-')} "
            f"(mid {s.get('estimated_cost_inr','-')}) | within_budget: {s.get('within_budget', False)}\n"
            f"{s.get('google_maps_link','')}")
        pt = ET.SubElement(pm, f"{{{ns}}}Point")
        co = ET.SubElement(pt, f"{{{ns}}}coordinates")
        co.text = f"{s['lon']:.6f},{s['lat']:.6f},0"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "corridor_audit.kml"
    ET.ElementTree(kml).write(str(out), encoding="utf-8", xml_declaration=True)
    return out


def build_limitations(ways, settlements, sites, profiles, elevation_points=None,
                      filter_stats=None, scenario_summary=None):
    n_ways = len(ways)
    def pct(pred):
        return round(100.0 * sum(1 for w in ways if pred(w.get("tags", {}))) / n_ways, 1) if n_ways else 0.0
    seg_lengths = []
    for w in ways:
        for a, b in zip(w["coords"], w["coords"][1:]):
            seg_lengths.append(haversine_m(a[0], a[1], b[0], b[1]))
    med_seg = round(statistics.median(seg_lengths), 1) if seg_lengths else None
    gaps = sum(1 for d in seg_lengths if d > 50)
    total_km = round(sum(seg_lengths) / 1000.0, 1) if seg_lengths else 0.0
    lines = [
        "# Limitations & Validation — Rural Speed Auditor",
        "",
        "Auto-generated data-quality report for this audit run. Read before acting on any site.",
        "",
        "## Corridor coverage (this run)",
        f"- Highway ways audited: **{n_ways}**  |  Settlements/schools captured: **{len(settlements)}**",
        f"- Total mapped centreline length: **~{total_km} km**  |  Resampled profile points: **{len(profiles)}**",
        f"- Audit sites flagged: **{len(sites)}**",
        f"- Elevation/grade data: **{'provided (%d samples)' % len(elevation_points) if elevation_points else 'NOT provided — grade module skipped (graceful degradation)' }**",
        "",
        "## Corridor filtering & junction exclusion (this run)",
        *[f"- {k}: **{v}**" for k, v in (filter_stats or {}).items()],
        "- Excluded: `highway=*_link`, `junction=roundabout`, toll ways, and short (<300 m) bridge-approach spans; contiguous same-ref ways stitched (≤250 m endpoint gaps, heading-continuity <60° at joins) before resampling",
        "- Isolated chains <500 m that never stitched into the mainline (junction connectors/ramps/median crossovers) are profiled but not hazard-flagged — too short to establish a sustained through-traffic curve. Centripetal Catmull-Rom + 80 m chord + >120° junction-cusp guard suppress vertex artefacts at 55 m OSM spacing",
        "",
        "## Dry vs. Wet/Night summary",
        *[f"- {k}: **{v}**" for k, v in (scenario_summary or {}).items()],
        "- Wet mode: lateral friction f 0.15 → 0.10 and longitudinal SSD friction 0.35 → 0.25 (monsoon)",
        "- `night_visibility_flag`: required SSD at V_upstream > 65 m low-beam range on a hazard segment without OSM `lit=yes`",
        "",
        "",
        "## OSM tag completeness on highway ways",
        f"- Missing `maxspeed`: **{pct(lambda t: 'maxspeed' not in t)}%** of ways",
        f"- Missing `surface`: **{pct(lambda t: 'surface' not in t)}%** of ways",
        f"- Missing `name`: **{pct(lambda t: 'name' not in t)}%** of ways (common for NH segments in OSM)",
        f"- With `traffic_calming`: **{pct(lambda t: 'traffic_calming' in t)}%** of ways",
        "",
        "## Node-density / geometry quality",
        f"- Median OSM node spacing on highways: **{med_seg} m** (resampling assumes linear interpolation between nodes)",
        f"- Node gaps > 50 m: **{gaps}** — curvature inside a large gap is interpolated, not measured; verify flagged sites on site",
        "- Ways with <7 resampled points (140 m) cannot be curve-assessed and are excluded from curvature flags",
        "",
        "## Explicit real-world failure modes",
        "1. **OSM geometry jitter / digitising error:** node placement errors of 5–15 m can create phantom curves or mask real ones. Mitigated by 20 m resampling + 140 m Gaussian smoothing + sustained-window rule, but tight (<60 m radius) hairpins may be smoothed away.",
        "2. **Unmapped roadwork / diversions:** temporary chicanes, diversions and barricades are rarely in OSM. Every High site needs a physical verification visit before funds are sanctioned.",
        "3. **Faded / missing markings & signage:** the audit assumes posted signage matches OSM statutory speed limits; faded chevrons or missing advance boards are invisible to this tool.",
        "4. **Night glare & visibility:** headlight glare, fog line / lack of edge delineation, and unlit village crossings degrade real safety below the dry-daylight IRC model.",
        "5. **Rain-reduced friction:** IRC:73 design f=0.15 drops in wet conditions (effective f can fall below 0.10 on polished rural surfaces); V_safe scales as sqrt(f), so wet-weather safe speeds are ~15–20% lower than tabulated here. Treat delta_V as a dry-weather lower bound.",
        "6. **Superelevation assumed, not measured:** e=0.07 is the IRC design value; older rural curves may have adverse camber or worn cross-fall, lowering true V_safe.",
        "7. **Speed = operating-speed proxy:** upstream speed is the corridor default (NH 80 / SH 70 km/h, or OSM `maxspeed` if tagged), not a measured 85th-percentile speed. Site speed surveys are recommended for High sites.",
        "8. **Settlement proximity is centroid-based:** large village polygons are reduced to centroids; a curve 300 m from a centroid may still be inside the built-up frontage. School-zone timing (arrival/departure peaks) is not modelled.",
        "9. **No crash-history data:** sites are ranked by modelled physics, not by recorded crash severity. Cross-check with iRAD/eDAR (or state crash database) before prioritising capital works.",
        "10. **Costs are indicative SoR estimates:** ±~30% depending on district schedule, embankment/visibility-clearing works, and GST/contingency treatment. Not a tender estimate.",
        "",
        "## Recommended validation before PWD sanction",
        "- Joint site visit (PWD + District Road Safety Committee) for every High site; photograph approach visibility and existing signage.",
        "- Spot speed survey (85th percentile) on approaches to High/Medium sites.",
        "- Confirm land/visibility issues (encroachment, parked trucks, market days) that signs alone will not fix.",
        "",
        "*Data: OpenStreetMap contributors (ODbL). Physics: IRC:73-1980 geometric design (horizontal curves).*",
    ]
    return "\n".join(lines) + "\n"


def write_limitations(ways, settlements, sites, profiles, output_dir, elevation_points=None,
                      filter_stats=None, scenario_summary=None):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "limitations_and_validation.md"
    path.write_text(build_limitations(ways, settlements, sites, profiles, elevation_points,
                                      filter_stats=filter_stats, scenario_summary=scenario_summary),
                    encoding="utf-8")
    return path
