"""Cluster flagged points into Audit Sites, score risk, map to costed PWD countermeasures."""
from __future__ import annotations

import math

from .geometry_physics import haversine_m

# Rough PWD Schedule-of-Rates style unit estimates (INR, 2024-26 price level, indicative)
# CMF ranges: FHWA CMF Clearinghouse / iRAP guidance for the dominant treatment in each
# package (chevron/alignment signing on curves, rumble strips, gateway treatments).
PACKAGES = {
    "High": {
        "countermeasures": ("Advance warning boards + Chevron alignment signs + "
                            "Thermoplastic rumble strips + Solar road studs"),
        "cost_low": 75000, "cost_high": 120000,
        "cmf_reduction_pct_low": 16, "cmf_reduction_pct_high": 25,
        "cmf_source": "FHWA CMF Clearinghouse: chevron/alignment signing on horizontal curves (curve crash reduction ~16-25%)",
        "irc_codes": "IRC:67-2022 (warning/chevron boards & delineation); IRC:99-2018 (rumble strips, markings, road studs)",
        "boq_items": [
            {"item": "Advance warning sign boards", "unit": "no", "qty": 2, "rate_inr": 6500},
            {"item": "Chevron alignment sign boards", "unit": "no", "qty": 6, "rate_inr": 5500},
            {"item": "Thermoplastic rumble strips", "unit": "m", "qty": 120, "rate_inr": 250},
            {"item": "Solar road studs", "unit": "no", "qty": 44, "rate_inr": 500},
        ],
    },
    "Medium": {
        "countermeasures": "Advance curve warning signs + Chevron boards + Speed limit signage",
        "cost_low": 40000, "cost_high": 65000,
        "cmf_reduction_pct_low": 10, "cmf_reduction_pct_high": 18,
        "cmf_source": "FHWA CMF Clearinghouse: advance curve warning signs + delineation (crash reduction ~10-18%)",
        "irc_codes": "IRC:67-2022 (advance curve warning & speed-limit signs, chevron boards)",
        "boq_items": [
            {"item": "Advance curve warning sign boards", "unit": "no", "qty": 2, "rate_inr": 5000},
            {"item": "Chevron alignment sign boards", "unit": "no", "qty": 4, "rate_inr": 5000},
            {"item": "Speed limit sign boards", "unit": "no", "qty": 4, "rate_inr": 5500},
        ],
    },
    "Village Entry Transition": {
        "countermeasures": ("Rumble strips + Gateway speed signage + "
                            "Pedestrian zebra / school-zone markings"),
        "cost_low": 50000, "cost_high": 85000,
        "cmf_reduction_pct_low": 15, "cmf_reduction_pct_high": 22,
        "cmf_source": "FHWA CMF Clearinghouse / iRAP: rumble strips + village gateway speed treatments (speed-related crash reduction ~15-22%)",
        "irc_codes": "IRC:67-2022 (gateway/speed-limit signs); IRC:99-2018 (rumble strips, zebra/school-zone markings, speed tables)",
        "boq_items": [
            {"item": "Gateway speed sign boards", "unit": "no", "qty": 2, "rate_inr": 8000},
            {"item": "Thermoplastic rumble strips", "unit": "m", "qty": 80, "rate_inr": 250},
            {"item": "Zebra / school-zone thermoplastic markings", "unit": "m2", "qty": 32, "rate_inr": 1000},
        ],
    },
}
CLUSTER_RADIUS_M = 150.0


def risk_score(h):
    """Transparent 0-100 composite: delta_V (45) + tightness (25) + settlement (20) + missing tags (10)."""
    delta_pts = 45.0 * min((h.get("delta_v") or 0.0) / 50.0, 1.0)
    r = h.get("radius_m") or math.inf
    tight_pts = 25.0 * min(150.0 / r, 1.0) if math.isfinite(r) and r > 0 else 0.0
    d = h.get("dist_settlement_m")
    sett_pts = 0.0
    if d is not None and d <= 250.0:
        sett_pts = 10.0 + 10.0 * (1.0 - d / 250.0)
    tag_pts = (0.0 if h.get("has_maxspeed") else 5.0) + (0.0 if h.get("has_traffic_calming") else 5.0)
    downhill_pts = 10.0 if h.get("downhill_curve_flag") else 0.0  # grade-assisted braking risk
    return round(min(delta_pts + tight_pts + sett_pts + tag_pts + downhill_pts, 100.0), 1)


def classify_severity(members):
    """Return (severity_label, package_key)."""
    max_delta = max((m.get("delta_v") or 0.0) for m in members)
    min_r = min((m.get("radius_m") or math.inf) for m in members)
    near_village_tight = any(
        (m.get("radius_m") or math.inf) < 100.0
        and (m.get("dist_settlement_m") is not None and m["dist_settlement_m"] <= 250.0)
        for m in members)
    has_village = any("Village-entry" in (m.get("hazard_type") or "") for m in members)
    if max_delta >= 35.0 or near_village_tight:
        return "High", "High"
    if has_village and max_delta < 20.0:
        return "Village Entry", "Village Entry Transition"
    if has_village and max_delta < 35.0 and min_r >= 100.0:
        # village approach dominates when curve severity is only medium
        return "Village Entry", "Village Entry Transition"
    return "Medium", "Medium"


def cluster_hazards(hazards, radius_m=CLUSTER_RADIUS_M):
    """Single-linkage greedy clustering within radius_m (haversine)."""
    clusters = []
    for h in hazards:
        placed = False
        for cl in clusters:
            if any(haversine_m(h["lat"], h["lon"], m["lat"], m["lon"]) <= radius_m for m in cl):
                cl.append(h)
                placed = True
                break
        if not placed:
            clusters.append([h])
    return clusters


def carriageways_affected(members):
    """2 if flagged points sit on two distinct one-way carriageways within 60 m of
    each other (opposite carriageways of a divided highway), else 1."""
    oneway_members = [m for m in members
                      if (m.get("tags") or {}).get("oneway") == "yes"]
    way_ids = {m.get("way_id") for m in oneway_members}
    if len(way_ids) < 2:
        return 1
    best = math.inf
    for i, a in enumerate(oneway_members):
        for b in oneway_members[i + 1:]:
            if a.get("way_id") != b.get("way_id"):
                best = min(best, haversine_m(a["lat"], a["lon"], b["lat"], b["lon"]))
    return 2 if best <= 60.0 else 1


def build_sites(hazards, junction_points=None):
    sites = []
    for members in cluster_hazards(hazards):
        # representative = worst point (largest delta_V, then smallest radius)
        rep = max(members, key=lambda m: ((m.get("delta_v") or 0.0),
                                          -(m.get("radius_m") or math.inf)))
        severity, pkg_key = classify_severity(members)
        pkg = PACKAGES[pkg_key]
        types = sorted({t.strip() for m in members
                        for t in (m.get("hazard_type") or "").split("+") if t.strip()})
        min_r = min((m.get("radius_m") or math.inf) for m in members)
        near_junction = False
        if junction_points:
            near_junction = any(
                haversine_m(m["lat"], m["lon"], jlat, jlon) <= 40.0
                for m in members for (jlat, jlon) in junction_points)
        needs_review = bool(min_r < 25.0 or near_junction)
        cost_mid = int(round((pkg["cost_low"] + pkg["cost_high"]) / 2, -3))
        cmf_mid = (pkg["cmf_reduction_pct_low"] + pkg["cmf_reduction_pct_high"]) / 2.0
        rscore = risk_score(rep)
        sites.append({
            "lat": rep["lat"], "lon": rep["lon"],
            "google_maps_link": f"https://www.google.com/maps?q={rep['lat']:.6f},{rep['lon']:.6f}",
            "hazard_type": "; ".join(types),
            "way_id": rep.get("way_id"),
            "v_upstream_kmh": rep.get("v_upstream"),
            "v_safe_kmh": rep.get("v_safe"),
            "delta_v_kmh": rep.get("delta_v"),
            "min_radius_m": (round(min((m.get("radius_m") or math.inf) for m in members), 1)
                             if math.isfinite(min((m.get("radius_m") or math.inf) for m in members)) else None),
            "nearest_settlement": rep.get("nearest_settlement", ""),
            "dist_settlement_m": rep.get("dist_settlement_m"),
            "severity": severity,
            "needs_junction_review": needs_review,
            "carriageways_affected": carriageways_affected(members),
            "downhill_curve_flag": any(m.get("downhill_curve_flag") for m in members),
            "approach_grade": rep.get("approach_grade", 0.0),
            "risk_score": rscore,
            "recommended_countermeasures": pkg["countermeasures"],
            "estimated_cost_inr_low": pkg["cost_low"],
            "estimated_cost_inr_high": pkg["cost_high"],
            "estimated_cost_inr": cost_mid,
            "cmf_reduction_pct_low": pkg["cmf_reduction_pct_low"],
            "cmf_reduction_pct_high": pkg["cmf_reduction_pct_high"],
            "cmf_reduction_pct_mid": cmf_mid,
            "cmf_source": pkg["cmf_source"],
            "irc_codes": pkg.get("irc_codes", ""),
            "boq_items": pkg.get("boq_items", []),
            # expected risk-score points removed per INR lakh spent (priority metric)
            "risk_reduction_per_lakh": round(rscore * (cmf_mid / 100.0) / (cost_mid / 100000.0), 2),
            "within_budget": False,
            "n_flagged_points": len(members),
            "night_visibility_flag": any(m.get("night_visibility_flag") for m in members),
            "ssd_m": rep.get("ssd_m"),
            "lit": rep.get("lit", False),
            "grade_pct": rep.get("grade_pct"),
        })
    # Open-highway curves rank ahead of junction-review sites (kept visible, demoted):
    # a bypass-junction artefact must not mask a genuine open-road blackspot.
    sites.sort(key=lambda s: (s["needs_junction_review"], -s["risk_score"],
                              -(s["delta_v_kmh"] or 0.0)))
    for i, s in enumerate(sites, 1):
        s["site_id"] = f"RSH-{i:03d}"
    return sites


def apply_budget(sites, budget_inr):
    """Greedy knapsack: highest risk-reduction-per-lakh first (open-road sites before
    junction-review sites), skipping any site that would bust the remaining budget.
    Tags `within_budget` on every site; returns the selected site_ids."""
    for s in sites:
        s["within_budget"] = False
    if budget_inr is None:
        return []
    ordered = sorted(sites, key=lambda s: (s.get("needs_junction_review", False),
                                           -s.get("risk_reduction_per_lakh", 0.0),
                                           -s.get("risk_score", 0.0)))
    remaining, selected = int(budget_inr), []
    for s in ordered:
        cost = int(s.get("estimated_cost_inr") or 0)
        if 0 < cost <= remaining:
            s["within_budget"] = True
            remaining -= cost
            selected.append(s["site_id"])
    return selected
