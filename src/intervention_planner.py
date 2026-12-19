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

# Nilsson Power Model (iRAP/WHO): crashes of a severity scale with (v_after/v_before)^p.
DEFAULT_POWER_FATAL = 4.0
DEFAULT_POWER_SERIOUS = 3.0
# Each package's CMF is read as an all-injury crash reduction (Power Model exponent 2),
# which implies the mean-speed reduction behind it: (v_after/v_before)^2 = 1 - CMF.
INJURY_POWER = 2.0


def power_model_reduction(v_before, dv, exponent):
    """Expected crash reduction (%, 0-100) when mean speed drops by dv km/h from v_before:
    1 - (v_after/v_before)^exponent, with v_after = max(0, v_before - dv)."""
    if not v_before or v_before <= 0:
        return 0.0
    v_after = max(0.0, v_before - dv)
    return 100.0 * (1.0 - (v_after / v_before) ** exponent)


def cmf_speed_reduction(v_before, cmf_pct, injury_power=INJURY_POWER):
    """Mean-speed reduction (km/h) implied by a CMF read as an all-injury reduction:
    v_before x (1 - (1 - CMF)^(1/injury_power))."""
    if not v_before or v_before <= 0:
        return 0.0
    return v_before * (1.0 - (1.0 - cmf_pct / 100.0) ** (1.0 / injury_power))


def speed_source_for(cmf_source):
    return (f"Derived from {cmf_source} via Nilsson Power Model (exponent 2 for all "
            "injury crashes); not an independent speed measurement.")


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


def _round_half_up(x, ndigits=1):
    """Round half away from zero, robust to float noise: 43.75 -> 43.8 whether the float
    arrived as 43.7499999 or 43.7500001 (otherwise equal-by-formula values can differ)."""
    q = 10 ** ndigits
    return math.floor(x * q + 0.5 + 1e-9) / q


def speed_harm_fields(v_before, pkg, power_fatal=DEFAULT_POWER_FATAL,
                      power_serious=DEFAULT_POWER_SERIOUS):
    """Reported-only speed-to-harm estimate for one site: CMF-derived mean-speed reduction
    (low/mid/high) and the Power Model fatal/serious reductions. Never used for ranking."""
    cmf = {"low": pkg["cmf_reduction_pct_low"], "high": pkg["cmf_reduction_pct_high"],
           "mid": (pkg["cmf_reduction_pct_low"] + pkg["cmf_reduction_pct_high"]) / 2.0}
    dv = {k: cmf_speed_reduction(v_before, c) for k, c in cmf.items()}
    out = {f"speed_reduction_kmh_{k}": _round_half_up(dv[k], 2) for k in ("low", "mid", "high")}
    out["v_after_kmh"] = _round_half_up(max(0.0, (v_before or 0.0) - dv["mid"]))
    for name, p in (("fatal", power_fatal), ("serious", power_serious)):
        for suffix, key in (("", "mid"), ("_low", "low"), ("_high", "high")):
            out[f"expected_{name}_reduction_pct{suffix}"] = _round_half_up(
                power_model_reduction(v_before, dv[key], p))
    out["speed_source"] = speed_source_for(pkg["cmf_source"])
    return out


def build_sites(hazards, junction_points=None, crashes=None,
                power_fatal=DEFAULT_POWER_FATAL, power_serious=DEFAULT_POWER_SERIOUS):
    """Cluster hazards into ranked Audit Sites. `crashes` (crash_history.CrashHistory,
    optional) adds a capped crash-history uplift to each site's modelled risk score.
    power_fatal/power_serious only change the reported speed-to-harm columns."""
    from .crash_history import crash_uplift  # local: keeps the planner import-light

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
        rscore_model = risk_score(rep)
        crash_count = crashes.count_near(rep["lat"], rep["lon"]) if crashes is not None else None
        uplift = crash_uplift(crash_count) if crash_count else 0.0
        rscore = round(min(rscore_model + uplift, 100.0), 1)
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
            "approach_direction": rep.get("approach_direction", "forward"),
            "grade_clamped": bool(rep.get("grade_clamped", False)),
            "risk_score": rscore,
            "risk_score_modelled": rscore_model,
            "crash_count_250m": crash_count,
            "crash_uplift": uplift,
            "recommended_countermeasures": pkg["countermeasures"],
            "estimated_cost_inr_low": pkg["cost_low"],
            "estimated_cost_inr_high": pkg["cost_high"],
            "estimated_cost_inr": cost_mid,
            "cmf_reduction_pct_low": pkg["cmf_reduction_pct_low"],
            "cmf_reduction_pct_high": pkg["cmf_reduction_pct_high"],
            "cmf_reduction_pct_mid": cmf_mid,
            "cmf_source": pkg["cmf_source"],
            **speed_harm_fields(rep.get("v_upstream"), pkg, power_fatal, power_serious),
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


BUDGET_UNIT_INR = 1000  # site costs are rounded to INR 1,000, so the DP is exact at this grain


def expected_risk_reduction(site):
    """Risk-score points removed by the site's package: risk_score x CMF mid-point."""
    if site.get("cmf_reduction_pct_mid") is not None:
        return site.get("risk_score", 0.0) * site["cmf_reduction_pct_mid"] / 100.0
    return site.get("risk_reduction_per_lakh", 0.0) * site.get("estimated_cost_inr", 0) / 100000.0


def _knapsack(sites, budget_units):
    """Exact 0/1 knapsack over INR-1,000 cost units. Returns (chosen sites, units used).
    Sites are visited in priority order and only strictly better totals replace an
    entry, so ties resolve towards higher-priority sites."""
    if budget_units <= 0 or not sites:
        return [], 0
    weights = [math.ceil(int(s["estimated_cost_inr"]) / BUDGET_UNIT_INR) for s in sites]
    best = [0.0] * (budget_units + 1)
    keep = [bytearray(budget_units + 1) for _ in sites]
    for i, (s, w) in enumerate(zip(sites, weights)):
        v = expected_risk_reduction(s)
        for b in range(budget_units, w - 1, -1):
            cand = best[b - w] + v
            if cand > best[b] + 1e-9:
                best[b] = cand
                keep[i][b] = 1
    chosen, b = [], budget_units
    for i in range(len(sites) - 1, -1, -1):
        if keep[i][b]:
            chosen.append(sites[i])
            b -= weights[i]
    return chosen, budget_units - b


def apply_budget(sites, budget_inr):
    """Optimal budget selection: maximise summed expected risk reduction (risk score x
    CMF mid-point) without exceeding the budget (exact 0/1 knapsack). Two passes keep
    open-road sites first: junction-review sites only compete for budget left after the
    best open-road selection. Tags `within_budget` on every site; returns the selected
    site_ids in priority order (highest risk reduction per lakh first)."""
    for s in sites:
        s["within_budget"] = False
    if budget_inr is None:
        return []
    ordered = sorted((s for s in sites if int(s.get("estimated_cost_inr") or 0) > 0),
                     key=lambda s: (s.get("needs_junction_review", False),
                                    -s.get("risk_reduction_per_lakh", 0.0),
                                    -s.get("risk_score", 0.0)))
    units = int(budget_inr) // BUDGET_UNIT_INR
    open_road = [s for s in ordered if not s.get("needs_junction_review")]
    junction = [s for s in ordered if s.get("needs_junction_review")]
    chosen, used = _knapsack(open_road, units)
    chosen_j, _ = _knapsack(junction, units - used)
    picked = {id(s) for s in chosen + chosen_j}
    selected = []
    for s in ordered:
        if id(s) in picked:
            s["within_budget"] = True
            selected.append(s["site_id"])
    return selected


def format_inr(amount):
    """Indian digit grouping: 500000 -> '5,00,000', 12345678 -> '1,23,45,678'."""
    s = str(int(amount))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def _mean_1dp(values):
    return _round_half_up(sum(values) / len(values)) if values else None


def plan_harm_summary(sites):
    """Plan-level expected harm reduction: means over funded OPEN-ROAD sites only.
    Junction-review sites funded from leftover budget are counted separately and kept
    out of the mean (their hazard may be a mapping artefact)."""
    funded = [s for s in sites if s.get("within_budget")]
    open_road = [s for s in funded if not s.get("needs_junction_review")]
    return {
        "plan_mean_expected_fatal_reduction_pct":
            _mean_1dp([s["expected_fatal_reduction_pct"] for s in open_road]),
        "plan_mean_expected_serious_reduction_pct":
            _mean_1dp([s["expected_serious_reduction_pct"] for s in open_road]),
        "plan_open_road_sites_funded": len(open_road),
        "plan_junction_review_sites_funded": len(funded) - len(open_road),
    }


def plan_harm_line(budget_inr, plan):
    """'Selected ₹5,00,000 plan: mean expected fatal-crash reduction 31.7% at 4 open-road
    sites (+1 junction-review site funded from leftover budget, excluded from the mean)'."""
    n, m = plan["plan_open_road_sites_funded"], plan["plan_junction_review_sites_funded"]
    mean = plan["plan_mean_expected_fatal_reduction_pct"]
    figure = f"{mean}%" if mean is not None else "n/a"
    line = (f"Selected ₹{format_inr(budget_inr)} plan: mean expected fatal-crash reduction "
            f"{figure} at {n} open-road site{'s' if n != 1 else ''}")
    if m:
        line += (f" (+{m} junction-review site{'s' if m != 1 else ''} funded from leftover "
                 "budget, excluded from the mean)")
    return line
