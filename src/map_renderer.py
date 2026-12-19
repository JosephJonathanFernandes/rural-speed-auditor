"""Outputs: CSV/JSON intervention sheet, Folium map, limitations & validation report."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

from .geometry_physics import haversine_m

CSV_FIELDS = ["site_id", "lat", "lon", "google_maps_link", "hazard_type", "severity",
              "risk_score", "risk_score_modelled", "crash_count_250m", "crash_uplift",
              "v_upstream_kmh", "v_safe_kmh", "delta_v_kmh", "min_radius_m",
              "nearest_settlement", "dist_settlement_m", "night_visibility_flag", "ssd_m", "lit",
              "needs_junction_review", "carriageways_affected", "downhill_curve_flag",
              "approach_grade", "grade_pct", "approach_direction", "grade_clamped",
              "within_budget",
              "cmf_reduction_pct_low", "cmf_reduction_pct_high", "cmf_reduction_pct_mid",
              "risk_reduction_per_lakh", "cmf_source",
              "speed_reduction_kmh_low", "speed_reduction_kmh_mid", "speed_reduction_kmh_high",
              "v_after_kmh",
              "expected_fatal_reduction_pct", "expected_fatal_reduction_pct_low",
              "expected_fatal_reduction_pct_high",
              "expected_serious_reduction_pct", "expected_serious_reduction_pct_low",
              "expected_serious_reduction_pct_high", "speed_source", "irc_codes",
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
    # thin dense settlement layers for map size (calculations use every settlement);
    # popups kept only for schools/colleges
    sett = settlements or []
    if len(sett) > 250:
        step = math.ceil(len(sett) / 250)
        sett = sett[::step]
    for s in sett:
        popup = (f"{s.get('kind','')} {s.get('name','')}"
                 if s.get("kind") in ("school", "college") else None)
        folium.CircleMarker([round(s["lat"], 6), round(s["lon"], 6)], radius=3, color="purple",
                            fill=True, fill_opacity=0.8, popup=popup).add_to(m)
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
            f"Risk score: {s['risk_score']}"
            f"{(' (modelled ' + str(s.get('risk_score_modelled')) + ' + crash uplift ' + str(s.get('crash_uplift')) + ' from ' + str(s.get('crash_count_250m')) + ' fatal/grievous crashes ≤250 m)') if s.get('crash_count_250m') else ''}<br>"
            f"Night visibility risk: {'YES' if s.get('night_visibility_flag') else 'no'} (SSD {s.get('ssd_m')} m, lit={s.get('lit')})<br>"
            f"Downhill curve: {'YES — grade-assisted braking risk' if s.get('downhill_curve_flag') else 'no'} (approach grade {s.get('approach_grade', 0)}, {s.get('approach_direction', 'forward')} direction{', clamped by grade QC' if s.get('grade_clamped') else ''})<br>"
            f"Junction review: {'YES (tight radius / near intersection)' if s.get('needs_junction_review') else 'no'} | Carriageways affected: {s.get('carriageways_affected', 1)}<br>"
            f"{CMF_LABEL}: {s.get('cmf_reduction_pct_low', '-')}-{s.get('cmf_reduction_pct_high', '-')}% ({s.get('cmf_source', '')})<br>"
            f"{SPEED_MODEL_LABEL}: fatal {s.get('expected_fatal_reduction_pct', '-')}% ({s.get('expected_fatal_reduction_pct_low', '-')}–{s.get('expected_fatal_reduction_pct_high', '-')}%), serious {s.get('expected_serious_reduction_pct', '-')}% · V {s.get('v_upstream_kmh')} → {s.get('v_after_kmh', '-')} km/h<br>"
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


CMF_LABEL = "CMF crash reduction (curve / speed-related crashes, FHWA/iRAP)"
SPEED_MODEL_LABEL = "Expected fatal/serious reduction (speed model)"

PILOT_KPI_PRIMARY = ("Primary KPI: 85th-percentile speed (V85) at each treated site, measured "
                     "with a radar gun before treatment and 30 days after, compared with the "
                     "site's predicted v_after_kmh.")
PILOT_KPI_LONG_TERM = ("Long-term KPI: fatal + grievous iRAD/eDAR crashes within 250 m of each "
                       "treated site over 3 years, re-assessed by re-running with --crash-csv.")


def speed_model_disclosure(power_fatal, power_serious):
    """Plain-language disclosure of the reported speed-to-harm estimate."""
    return [
        f"Expected fatal/serious reductions use the Nilsson Power Model with exponents "
        f"{power_fatal:g} (fatal) and {power_serious:g} (serious); change them with "
        f"--power-fatal / --power-serious. They are reported only and never change ranking "
        f"or budget selection.",
        "The mean-speed reduction at each site is derived from its package CMF by reading the "
        "CMF as an all-injury crash reduction with Power Model exponent 2: "
        "v_after = v_before x sqrt(1 - CMF). The speed reduction is inferred, not measured, "
        "and the estimate is not independent of the CMF: it re-expresses it, assuming the "
        "treatment works through speed alone.",
        "Hence expected reduction = 1 - (1 - CMF)^(p/2): identical for every site with the same "
        "package; site speed (v_before = assumed upstream speed) only sets the predicted "
        "v_after_kmh.",
        "These are model estimates, not observed crashes. A pilot's before/after V85 "
        "measurements calibrate them (see Pilot KPIs).",
    ]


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
            f"Risk score: {s.get('risk_score')} (modelled {s.get('risk_score_modelled')}, crash uplift {s.get('crash_uplift', 0)}) | needs_junction_review: {s.get('needs_junction_review')} | "
            f"carriageways_affected: {s.get('carriageways_affected', 1)}\n"
            f"Downhill curve: {s.get('downhill_curve_flag')} (approach grade {s.get('approach_grade', 0)}, "
            f"{s.get('approach_direction', 'forward')} direction, grade_clamped: {s.get('grade_clamped', False)}, "
            f"SSD {s.get('ssd_m')} m)\n"
            f"{CMF_LABEL}: {s.get('cmf_reduction_pct_low','-')}-{s.get('cmf_reduction_pct_high','-')}% "
            f"({s.get('cmf_source','')}) | Risk reduction/lakh: {s.get('risk_reduction_per_lakh','-')}\n"
            f"{SPEED_MODEL_LABEL}: fatal {s.get('expected_fatal_reduction_pct','-')}% "
            f"({s.get('expected_fatal_reduction_pct_low','-')}-{s.get('expected_fatal_reduction_pct_high','-')}%), "
            f"serious {s.get('expected_serious_reduction_pct','-')}% | V {s.get('v_upstream_kmh')} -> "
            f"{s.get('v_after_kmh','-')} km/h predicted\n"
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


def write_pwd_brief(sites, output_dir, corridor_name="corridor", summary=None, validation_lines=None):
    """Printable PWD field dossier: corridor summary, itemized BoQ, per-site inspection
    checklist with IRC codes + Google Maps links. Standalone HTML, print-to-PDF friendly."""
    import html as _html
    from collections import defaultdict

    summary = summary or {}
    esc = _html.escape
    boq_sites = [s for s in sites if s.get("within_budget")] if summary.get("budget_inr") else list(sites)
    if not boq_sites:
        boq_sites = list(sites)
    # aggregate BoQ by (package severity, item, unit, rate)
    agg = {}
    for s in boq_sites:
        for it in s.get("boq_items") or []:
            key = (s["severity"], it["item"], it["unit"], it["rate_inr"], s.get("irc_codes", ""))
            agg[key] = agg.get(key, 0) + it["qty"]
    boq_rows = "".join(
        f"<tr><td>{esc(sev)}</td><td>{esc(item)}</td><td>{esc(unit)}</td><td>{qty}</td>"
        f"<td>₹{rate:,}</td><td>₹{qty*rate:,}</td><td>{esc(irc)}</td></tr>"
        for (sev, item, unit, rate, irc), qty in sorted(agg.items()))
    boq_total = sum(qty * rate for (_, _, _, rate, _), qty in agg.items())
    site_rows = "".join(
        f"<tr><td>☐</td><td><b>{esc(s['site_id'])}</b> [{esc(s['severity'])}]"
        f"{'<br>JUNCTION REVIEW' if s.get('needs_junction_review') else ''}</td>"
        f"<td>{esc(s.get('hazard_type',''))}</td>"
        f"<td>{s['lat']:.6f}, {s['lon']:.6f}<br><a href='{s['google_maps_link']}'>Google Maps</a></td>"
        f"<td>Vup {s.get('v_upstream_kmh')} / Vsafe {s.get('v_safe_kmh')} km/h<br>ΔV {s.get('delta_v_kmh')} km/h, "
        f"R {s.get('min_radius_m')} m, risk {s.get('risk_score')}"
        f"{' (crashes ≤250 m: ' + str(s.get('crash_count_250m')) + ', +' + str(s.get('crash_uplift')) + ')' if s.get('crash_count_250m') else ''}"
        f"{'<br><b>Downhill curve</b> (grade ' + str(s.get('approach_grade', 0)) + ', ' + s.get('approach_direction', 'forward') + ')' if s.get('downhill_curve_flag') else ''}"
        f"{'<br><i>Grade clamped by QC — verify on site</i>' if s.get('grade_clamped') else ''}</td>"
        f"<td>{esc(s.get('irc_codes',''))}</td>"
        f"<td>₹{s.get('estimated_cost_inr',0):,}<br>{CMF_LABEL}: −{s.get('cmf_reduction_pct_low','-')}–{s.get('cmf_reduction_pct_high','-')}%"
        f"<br>{SPEED_MODEL_LABEL}: fatal −{s.get('expected_fatal_reduction_pct','-')}% "
        f"({s.get('expected_fatal_reduction_pct_low','-')}–{s.get('expected_fatal_reduction_pct_high','-')}%), "
        f"serious −{s.get('expected_serious_reduction_pct','-')}%; V {s.get('v_upstream_kmh')} → {s.get('v_after_kmh','-')} km/h</td>"
        f"<td>{'YES' if s.get('within_budget') else '—'}</td></tr>"
        for s in sites)
    kpi_sites = [s for s in sites if s.get("within_budget")] if summary.get("budget_inr") else list(sites)
    kpi_rows = "".join(
        f"<tr><td><b>{esc(s['site_id'])}</b></td><td>{esc(s['severity'])}</td>"
        f"<td>{s.get('v_upstream_kmh')}</td><td>{s.get('v_after_kmh')}</td><td></td><td></td></tr>"
        for s in kpi_sites)
    val_html = ""
    if validation_lines:
        val_html = "<h2>Ground-truth spot-check validation</h2><ul>" + "".join(
            f"<li>{esc(x)}</li>" for x in validation_lines) + "</ul>"
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>PWD Audit Brief — {esc(corridor_name)}</title>
<style>
body{{font-family:Arial,sans-serif;margin:24px;color:#111;font-size:13px}}
h1{{font-size:20px;margin-bottom:2px}} h2{{font-size:15px;margin-top:22px;border-bottom:2px solid #333;padding-bottom:3px}}
table{{border-collapse:collapse;width:100%;margin-top:8px}} th,td{{border:1px solid #888;padding:5px 7px;vertical-align:top;text-align:left}}
th{{background:#e8e8e8}} .sum td:first-child{{font-weight:bold;width:240px}}
@media print{{body{{margin:12mm}} a{{color:#111;text-decoration:none}}}}
</style></head><body>
<h1>Road Safety Audit Brief — {esc(corridor_name)}</h1>
<div>Rural Speed Auditor PoC · IRC:73-1980 physics · For District Road Safety Committee / Odisha PWD inspection &amp; sanction. Indicative SoR estimates only — verify on site before tender.</div>
<h2>Corridor summary</h2>
<table class="sum">
<tr><td>Audited length</td><td>{esc(str(summary.get('total_km','-')))} km ({esc(str(summary.get('segments','-')))} stitched segments)</td></tr>
<tr><td>Audit sites</td><td>{len(sites)} total · Dry high-risk {esc(str(summary.get('dry_high','-')))} · Wet high-risk {esc(str(summary.get('wet_high','-')))}</td></tr>
<tr><td>District budget cap</td><td>{('INR ' + format(summary['budget_inr'], ',')) if summary.get('budget_inr') else 'not set'}</td></tr>
<tr><td>Sites within budget</td><td>{esc(str(summary.get('within_budget_n','-')))} · selected cost INR {boq_total:,}</td></tr>
<tr><td>Crash history (iRAD/eDAR)</td><td>{esc(str(summary.get('crash_history', 'not used')))}</td></tr>
<tr><td>Expected harm reduction (speed model)</td><td>{esc(summary.get('plan_line') or 'n/a (no --budget set)')}</td></tr>
<tr><td>Full-plan indicative budget</td><td>INR {sum(s.get('estimated_cost_inr',0) for s in sites):,}</td></tr>
</table>
{val_html}
<h2>Itemized Bill of Quantities (BoQ) — {'within-budget sites' if summary.get('budget_inr') else 'all sites'}</h2>
<table><tr><th>Package</th><th>Item</th><th>Unit</th><th>Qty</th><th>Rate (INR)</th><th>Amount (INR)</th><th>IRC reference</th></tr>
{boq_rows}
<tr><td colspan="5"><b>Total (BoQ)</b></td><td><b>INR {boq_total:,}</b></td><td></td></tr></table>
<h2>Site inspection sheet (tick on site)</h2>
<table><tr><th>Done</th><th>Site</th><th>Hazard</th><th>Location</th><th>Physics (IRC:73)</th><th>IRC codes</th><th>Cost / crash reduction</th><th>In budget</th></tr>
{site_rows}</table>
<h2>Pilot KPIs</h2>
<p>{esc(PILOT_KPI_PRIMARY)}<br>{esc(PILOT_KPI_LONG_TERM)}<br>
<small>Predicted v_after is a model estimate derived from the package CMF (speed model), not a measurement.</small></p>
<table class="kpi"><tr><th>Site</th><th>Package</th><th>V_upstream (km/h)</th><th>Predicted v_after (km/h)</th><th>Measured V85 before (km/h)</th><th>Measured V85 after 30 days (km/h)</th></tr>
{kpi_rows}</table>
<h2>Field inspection checklist (per site)</h2>
<ul>
<li>☐ Approach visibility measured &amp; photographed both directions</li>
<li>☐ Existing warning/chevron boards, markings &amp; studs inventoried (photo)</li>
<li>☐ Encroachments / parked vehicles / market-day obstruction noted</li>
<li>☐ Spot speed survey (85th percentile) recorded: ______ km/h</li>
<li>☐ Drainage / cross-fall / superelevation condition noted</li>
<li>☐ Night visibility (street lighting / reflectors) verified after dark</li>
<li>☐ Land/visibility clearance constraint for sign placement confirmed</li>
</ul>
<p><small>Data: © OpenStreetMap contributors (ODbL); elevation: Open-Meteo/SRTM. Physics: IRC:73-1980.
Countermeasure codes: IRC:67-2022 (road signs), IRC:99-2018 (markings/rumble treatments).
CMF ranges: FHWA CMF Clearinghouse / iRAP guidance. Generated by rural-speed-auditor (offline).</small></p>
</body></html>"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "pwd_audit_brief.html"
    out.write_text(doc, encoding="utf-8")
    return out


def build_limitations(ways, settlements, sites, profiles, elevation_points=None,
                      filter_stats=None, scenario_summary=None, validation_lines=None,
                      power_fatal=4.0, power_serious=3.0, plan_line=None):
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
        "## Spot-Check Precision & Failure Breakdown (ground truth)",
        *[f"- {x}" for x in (validation_lines or ["not computed (--validate with data/ground_truth_spotcheck.csv)"])],
        "",
        "",
        "## OSM tag completeness on highway ways",
        f"- Missing `maxspeed`: **{pct(lambda t: 'maxspeed' not in t)}%** of ways",
        f"- Missing `surface`: **{pct(lambda t: 'surface' not in t)}%** of ways",
        f"- Missing `name`: **{pct(lambda t: 'name' not in t)}%** of ways (common for NH segments in OSM)",
        f"- With `traffic_calming`: **{pct(lambda t: 'traffic_calming' in t)}%** of ways",
        "",
        "## Elevation grade QC (this run)",
        f"- Profile points whose approach grade was clamped after the 3-point median: **{sum(1 for p in profiles if p.get('grade_clamped'))}** of {len(profiles)}",
        f"- Audit sites carrying a clamped grade (`grade_clamped`): **{sum(1 for s in sites if s.get('grade_clamped'))}** — DEM artefact or genuinely steep; verify on site",
        f"- Sites whose worst approach is against the OSM digitised direction (`approach_direction = reverse`): **{sum(1 for s in sites if s.get('approach_direction') == 'reverse')}**",
        "- Two-way roads are checked in both travel directions and keep the more downhill approach; `oneway=yes` carriageways use the digitised direction only",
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
        "9. **Crash history is optional:** unless `--crash-csv` is passed, sites are ranked by modelled physics only. With an iRAD/eDAR export, each fatal/grievous crash within 250 m adds +5 risk points (max +20); iRAD geocodes can be off by hundreds of metres, so check uplifted sites against the FIR location.",
        "10. **Costs are indicative SoR estimates:** ±~30% depending on district schedule, embankment/visibility-clearing works, and GST/contingency treatment. Not a tender estimate.",
        "",
        "## Speed-to-harm estimate (Power Model)",
        *[f"- {x}" for x in speed_model_disclosure(power_fatal, power_serious)],
        f"- Plan-level figure: {plan_line or 'n/a (no --budget set)'}",
        "",
        "## Pilot KPIs",
        f"- {PILOT_KPI_PRIMARY}",
        f"- {PILOT_KPI_LONG_TERM}",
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
                      filter_stats=None, scenario_summary=None, validation_lines=None,
                      power_fatal=4.0, power_serious=3.0, plan_line=None):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "limitations_and_validation.md"
    path.write_text(build_limitations(ways, settlements, sites, profiles, elevation_points,
                                      filter_stats=filter_stats, scenario_summary=scenario_summary,
                                      validation_lines=validation_lines,
                                      power_fatal=power_fatal, power_serious=power_serious,
                                      plan_line=plan_line),
                    encoding="utf-8")
    return path


def sha256_file(path, chunk=1 << 20):
    """Streamed SHA-256 of a file (hex)."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def write_run_manifest(output_dir, version, parameters, inputs, counts):
    """run_manifest.json: tool version, effective parameters, SHA-256 of every input file
    and headline counts, so any published number can be reproduced and checked.
    No timestamps: identical inputs produce a byte-identical manifest."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "tool": "rural-speed-auditor",
        "version": version,
        "parameters": parameters,
        "inputs": [{"role": role, "path": Path(path).as_posix(),
                    "sha256": sha256_file(path), "bytes": Path(path).stat().st_size}
                   for role, path in inputs if path and Path(path).exists()],
        "counts": counts,
    }
    out = output_dir / "run_manifest.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out
