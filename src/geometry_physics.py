"""Geometric & physics engine aligned to IRC:73-1980.

Resampling at 20 m, Gaussian jitter smoothing, 3-point circumcircle radius,
V_safe = sqrt(127 * R * (e + f)).
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

EARTH_R = 6371000.0
RESAMPLE_STEP_M = 20.0
SMOOTH_SIGMA = 1.5          # samples (~30 m)
SMOOTH_WINDOW = 7           # samples (140 m)
CHORD_K = 2                 # samples each side at 20 m -> 80 m sliding chord window
DEFAULT_E = 0.07
DEFAULT_F = 0.15
WET_F = 0.10
DRY_F_LONGITUDINAL = 0.35    # for Stopping Sight Distance, dry
WET_F_LONGITUDINAL = 0.25    # monsoon reduction for SSD
HEADLIGHT_RANGE_M = 65.0
REACTION_TIME_S = 2.5


# ---------- projection (local equirectangular) ----------
def project(lat, lon, lat0, lon0):
    x = EARTH_R * math.cos(math.radians(lat0)) * (math.radians(lon) - math.radians(lon0))
    y = EARTH_R * (math.radians(lat) - math.radians(lat0))
    return (x, y)


def unproject(x, y, lat0, lon0):
    lat = lat0 + math.degrees(y / EARTH_R)
    lon = lon0 + math.degrees(x / (EARTH_R * math.cos(math.radians(lat0))))
    return (lat, lon)


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


# ---------- resampling & smoothing ----------
def dedupe_nearby(points_xy, min_dist_m=5.0):
    out = []
    for p in points_xy:
        if not out or math.dist(p, out[-1]) >= min_dist_m:
            out.append(p)
    return out


def resample_polyline(points_xy, step_m=RESAMPLE_STEP_M):
    if len(points_xy) < 2:
        return list(points_xy)
    pts = dedupe_nearby(points_xy)
    if len(pts) < 2:
        return pts
    out = [pts[0]]
    target = step_m
    travelled = 0.0
    for a, b in zip(pts, pts[1:]):
        seg = math.dist(a, b)
        while travelled + seg >= target:
            t = (target - travelled) / seg if seg else 0.0
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            target += step_m
        travelled += seg
    if math.dist(out[-1], pts[-1]) >= step_m * 0.5:
        out.append(pts[-1])
    return out


def gaussian_kernel(sigma=SMOOTH_SIGMA, window=SMOOTH_WINDOW):
    half = window // 2
    raw = [math.exp(-(i * i) / (2 * sigma * sigma)) for i in range(-half, half + 1)]
    total = sum(raw)
    return [v / total for v in raw]


def catmull_rom_point(p0, p1, p2, p3, t, alpha=0.5):
    """Centripetal Catmull-Rom (Barry-Goldman). Uniform CR loops/cusps at sharp
    polyline corners (junction turns) — centripetal (alpha=0.5) cannot."""
    def knot(a, b):
        return math.dist(a, b) ** alpha or 1e-9
    t0 = 0.0
    t1 = t0 + knot(p0, p1)
    t2 = t1 + knot(p1, p2)
    t3 = t2 + knot(p2, p3)
    tt = t1 + t * (t2 - t1)
    def lerp(a, b, ta, tb):
        if tb == ta:
            return a
        w = (tt - ta) / (tb - ta)
        return tuple(a[i] + w * (b[i] - a[i]) for i in (0, 1))
    a1 = lerp(p0, p1, t0, t1)
    a2 = lerp(p1, p2, t1, t2)
    a3 = lerp(p2, p3, t2, t3)
    b1 = lerp(a1, a2, t0, t2)
    b2 = lerp(a2, a3, t1, t3)
    return lerp(b1, b2, t1, t2)


def catmull_rom_resample(points_xy, step_m=RESAMPLE_STEP_M):
    """Catmull-Rom spline through original OSM nodes, then uniform resample.

    Sparse nodes (median ~55 m in OSM) otherwise create corners at every vertex
    under linear interpolation — artificial sharp radii exactly at vertices.
    """
    pts = dedupe_nearby(points_xy)
    if len(pts) < 3:
        return resample_polyline(pts, step_m)
    ext = [pts[0]] + pts + [pts[-1]]
    dense = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        seg = math.dist(p1, p2)
        nsub = max(2, int(seg / step_m * 5))
        for j in range(nsub):
            dense.append(catmull_rom_point(p0, p1, p2, p3, j / nsub))
    dense.append(pts[-1])
    return resample_polyline(dense, step_m)


def smooth_polyline(points_xy):
    """Catmull-Rom upsampling (at 20 m) followed by Gaussian moving-average smoothing."""
    return gaussian_smooth(catmull_rom_resample(points_xy))


def stitch_ways(ways, tolerance_m=250.0):
    """Greedily join same-highway ways whose endpoints meet (within tolerance),
    reversing segments as needed, so curve maths sees one continuous centreline."""
    def same_group(a, b):
        ta, tb = a.get("tags", {}), b.get("tags", {})
        ra = "".join(ch for ch in (ta.get("ref") or "") if ch.isalnum()).upper()
        rb = "".join(ch for ch in (tb.get("ref") or "") if ch.isalnum()).upper()
        if ra and rb:
            return ra == rb
        return ta.get("highway") == tb.get("highway") and ta.get("name", "") == tb.get("name", "")

    chains = [{"id": w.get("id"), "way_ids": [w.get("id")], "tags": dict(w.get("tags", {})),
               "coords": list(w["coords"])} for w in ways if len(w.get("coords", [])) >= 2]
    merged = True
    while merged:
        merged = False
        for i in range(len(chains)):
            if merged:
                break
            for j in range(i + 1, len(chains)):
                a, b = chains[i], chains[j]
                if not same_group(a, b):
                    continue
                def _vec(p, q):
                    return ((q[1] - p[1]) * 111320.0 * math.cos(math.radians(p[0])),
                            (q[0] - p[0]) * 110540.0)
                best = None  # (dist, a_reversed, b_reversed)
                for ar in (False, True):
                    ac = list(reversed(a["coords"])) if ar else a["coords"]
                    for br in (False, True):
                        bc = list(reversed(b["coords"])) if br else b["coords"]
                        d = haversine_m(ac[-1][0], ac[-1][1], bc[0][0], bc[0][1])
                        # heading-continuity guard: a genuine continuation is near-collinear
                        # at the join; junction turns / carriageway crossovers are not, and
                        # Catmull-Rom overshoot there would fake a tiny radius.
                        vin = _vec(ac[-2], ac[-1]) if len(ac) >= 2 else (0, 0)
                        vout = _vec(bc[0], bc[1]) if len(bc) >= 2 else (0, 0)
                        na, nb = math.hypot(*vin), math.hypot(*vout)
                        if na > 0 and nb > 0:
                            cosang = max(-1.0, min(1.0, (vin[0] * vout[0] + vin[1] * vout[1]) / (na * nb)))
                            if math.degrees(math.acos(cosang)) > 60.0:
                                continue
                        if best is None or d < best[0]:
                            best = (d, ar, br)
                if best and best[0] <= tolerance_m:
                    _, ar, br = best
                    ac = list(reversed(a["coords"])) if ar else a["coords"]
                    bc = list(reversed(b["coords"])) if br else b["coords"]
                    a["coords"] = ac + bc[1:]
                    a["way_ids"] = a.get("way_ids", [a.get("id")]) + b.get("way_ids", [b.get("id")])
                    del chains[j]
                    merged = True
                    break
    return chains


def stopping_sight_distance_m(v_kmh, f_longitudinal, grade=0.0):
    """IRC:73 grade-adjusted SSD: 0.278*V*t + V^2 / (254*(f + G)).

    G is grade as a fraction (downhill negative, e.g. -0.04 for -4%).
    Denominator floored at 0.05 to avoid blow-up on implausible DEM grades.
    """
    if v_kmh is None:
        return None
    denom = max(f_longitudinal + grade, 0.05)
    return 0.278 * v_kmh * REACTION_TIME_S + (v_kmh ** 2) / (254.0 * denom)


def gaussian_smooth(points_xy, sigma=SMOOTH_SIGMA, window=SMOOTH_WINDOW):
    """Centred Gaussian smoothing with edge reflection. Straight-line jitter is suppressed;
    sustained curvature (>= ~100 m arc) is preserved."""
    n = len(points_xy)
    if n < 3:
        return list(points_xy)
    kernel = gaussian_kernel(sigma, window)
    half = window // 2
    out = []
    for i in range(n):
        sx = sy = 0.0
        for j, wgt in enumerate(kernel):
            idx = i + j - half
            if idx < 0:
                idx = -idx
            elif idx >= n:
                idx = 2 * (n - 1) - idx
            idx = min(max(idx, 0), n - 1)
            sx += wgt * points_xy[idx][0]
            sy += wgt * points_xy[idx][1]
        out.append((sx, sy))
    return out


# ---------- curve physics ----------
def circumradius(p1, p2, p3):
    """Radius of circle through 3 points; inf if collinear."""
    a = math.dist(p2, p3)
    b = math.dist(p1, p3)
    c = math.dist(p1, p2)
    area2 = abs((p2[0] - p1[0]) * (p3[1] - p1[1]) - (p3[0] - p1[0]) * (p2[1] - p1[1]))
    if area2 < 1e-9 or a == 0 or b == 0 or c == 0:
        return math.inf
    return (a * b * c) / (2.0 * area2)  # abc / (4*Area), Area = area2/2


def safe_speed_kmh(radius_m, e=DEFAULT_E, f=DEFAULT_F, cap_kmh=None):
    """IRC:73-1980: V = sqrt(127 * R * (e + f))."""
    if not math.isfinite(radius_m) or radius_m <= 0:
        v = cap_kmh if cap_kmh is not None else math.inf
        return v
    v = math.sqrt(127.0 * radius_m * (e + f))
    if cap_kmh is not None:
        v = min(v, cap_kmh)
    return v


def upstream_speed(tags, nh_kmh=80, sh_kmh=70):
    hw = tags.get("highway", "")
    if hw in ("trunk", "motorway"):
        return nh_kmh
    if hw == "primary":
        # primary in Odisha is mostly NH/SH; ambiguous -> treat as NH corridor default
        return nh_kmh
    return sh_kmh  # secondary etc.


def parse_maxspeed(tags):
    raw = tags.get("maxspeed")
    if not raw:
        return None
    try:
        digits = "".join(ch for ch in raw if ch.isdigit())
        return int(digits) if digits else None
    except ValueError:
        return None


def load_elevation_csv(path):
    """Optional CSV with lat,lon,elev_m (aliases: elevation). Returns [(lat,lon,elev)] or []."""
    if not path:
        return []
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    with p.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = {f.lower(): f for f in (reader.fieldnames or [])}
        lat_f = fields.get("lat") or fields.get("latitude")
        lon_f = fields.get("lon") or fields.get("longitude") or fields.get("lng")
        elev_f = fields.get("elev_m") or fields.get("elevation") or fields.get("elev")
        if not (lat_f and lon_f and elev_f):
            return []
        for r in reader:
            try:
                rows.append((float(r[lat_f]), float(r[lon_f]), float(r[elev_f])))
            except (TypeError, ValueError):
                continue
    return rows


def _grade_at(smoothed, idx, elev_at, k=CHORD_K):
    if elev_at is None:
        return None
    i1, i2 = max(0, idx - k), min(len(smoothed) - 1, idx + k)
    e1, e2 = elev_at(i1), elev_at(i2)
    dist = math.dist(smoothed[i1], smoothed[i2])
    if e1 is None or e2 is None or dist == 0:
        return None
    return 100.0 * (e2 - e1) / dist


def audit_way(way, settlements_xy, elev_points=None, e=DEFAULT_E, f=DEFAULT_F,
              nh_kmh=80, sh_kmh=70, chord_k=CHORD_K):
    """Return (profile, hazards) for one OSM way.

    profile: [{lat,lon,x,y,v_safe,radius_m,dist_settlement_m}] at each resampled point
    hazards: flagged points (delta_V>20 or village-entry rule)
    """
    coords = way["coords"]
    if len(coords) < 2:
        return [], []
    lat0 = sum(c[0] for c in coords) / len(coords)
    lon0 = sum(c[1] for c in coords) / len(coords)
    tags = way.get("tags", {})
    v_up = upstream_speed(tags, nh_kmh, sh_kmh)
    ms = parse_maxspeed(tags)
    capped_up = min(v_up, ms) if ms else v_up
    has_maxspeed = "maxspeed" in tags
    has_calming = "traffic_calming" in tags

    xy = [project(lat, lon, lat0, lon0) for lat, lon in coords]
    smoothed = smooth_polyline(xy)  # Catmull-Rom through sparse nodes + moving-average
    n = len(smoothed)
    if n < 2 * chord_k + 1:
        return [], []

    # elevation lookup by nearest sample (only if data supplied)
    elev_lookup = None
    if elev_points:
        proj_elev = [(project(lat, lon, lat0, lon0), elev)
                     for lat, lon, elev in elev_points]
        def elev_at_idx(idx, _s=smoothed, _e=proj_elev):
            best, bd = None, 1e18
            for (exy, ev) in _e:
                d = math.dist(_s[idx], exy)
                if d < bd:
                    bd, best = d, ev
            return best if bd <= 500 else None
        elev_lookup = elev_at_idx

    # radii series (median-of-5 to kill single spikes)
    raw_r = []
    cusp = []
    for i in range(n):
        i1, i3 = i - chord_k, i + chord_k
        if i1 < 0 or i3 >= n:
            raw_r.append(math.inf)
            cusp.append(False)
        else:
            # Junction-cusp guard: deflection >120 deg across the 80 m chord is a
            # carriageway crossover / interchange turn in the centreline data, not a
            # through-traffic horizontal curve (a real R<35 m hairpin over this chord
            # would need >130 deg and is outside plain/rolling NH design anyway).
            v1 = (smoothed[i][0] - smoothed[i1][0], smoothed[i][1] - smoothed[i1][1])
            v2 = (smoothed[i3][0] - smoothed[i][0], smoothed[i3][1] - smoothed[i][1])
            n1, n2 = math.hypot(*v1), math.hypot(*v2)
            if n1 > 0 and n2 > 0:
                cosang = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
                if math.degrees(math.acos(cosang)) > 120.0:
                    raw_r.append(math.inf)
                    cusp.append(True)
                    continue
            cusp.append(False)
            raw_r.append(circumradius(smoothed[i1], smoothed[i], smoothed[i3]))
    radii = []
    for i in range(n):
        # median-of-5: a 1-2 sample radius spike (e.g. at a vertex/join) cannot survive
        win = sorted(raw_r[j] for j in range(max(0, i - 2), min(n, i + 3))
                     if math.isfinite(raw_r[j]))
        radii.append(win[len(win) // 2] if win else math.inf)

    profile, hazards = [], []
    for i in range(n):
        lat, lon = unproject(smoothed[i][0], smoothed[i][1], lat0, lon0)
        r = radii[i]
        v_safe = safe_speed_kmh(r, e, f, cap_kmh=capped_up)
        # nearest settlement (projected into this way's local frame)
        best_d, best_s = math.inf, None
        for (sx, sy, s) in settlements_xy:
            # settlements_xy precomputed in global frame of corridor centroid; handled by caller via lat/lon reproject below
            pass
        profile.append({"lat": lat, "lon": lon, "x": smoothed[i][0], "y": smoothed[i][1],
                        "way_id": way.get("id"), "highway": tags.get("highway", ""),
                        "tags": tags, "radius_m": r, "v_safe": v_safe,
                        "v_upstream": capped_up, "lat0": lat0, "lon0": lon0,
                        "index": i})
    return profile, hazards  # hazards filled by audit_corridor (needs global settlement frame)


def audit_corridor(ways, settlements, elev_points=None, e=DEFAULT_E, f=DEFAULT_F,
                   nh_kmh=80, sh_kmh=70, f_longitudinal=None):
    if f_longitudinal is None:
        f_longitudinal = DRY_F_LONGITUDINAL if f >= 0.14 else WET_F_LONGITUDINAL
    """Full corridor audit. Returns (all_profiles, hazard_points)."""
    if not ways:
        return [], []
    # global centroid for settlement distances
    all_coords = [c for w in ways for c in w["coords"]]
    glat0 = sum(c[0] for c in all_coords) / len(all_coords)
    glon0 = sum(c[1] for c in all_coords) / len(all_coords)
    sett_xy = []
    for s in settlements:
        x, y = project(s["lat"], s["lon"], glat0, glon0)
        sett_xy.append((x, y, s))

    # Elevation lookup for approach grades (empty -> flat G=0 graceful degradation)
    try:
        from .elevation import ElevationLookup
        elev_lookup = ElevationLookup(elev_points)
    except Exception:
        elev_lookup = None

    all_profiles, hazards = [], []
    for way in ways:
        profile, _ = audit_way(way, sett_xy, elev_points=elev_points, e=e, f=f,
                               nh_kmh=nh_kmh, sh_kmh=sh_kmh)
        if not profile:
            continue
        # Isolated short chains (<500 m, never stitched into the mainline) are
        # junction connectors/ramps/crossovers: profiled for the map, but too short
        # to establish a sustained through-traffic curve, so they are not flagged.
        chain_len_m = sum(haversine_m(a[0], a[1], b[0], b[1])
                          for a, b in zip(way["coords"], way["coords"][1:]))
        allow_hazards = chain_len_m >= 500.0
        tags = way.get("tags", {})
        has_maxspeed = "maxspeed" in tags
        has_calming = "traffic_calming" in tags
        # sustained-curve check: delta>20 for >=2 consecutive points
        delta_flags = []
        for p in profile:
            delta_flags.append((p["v_upstream"] - p["v_safe"]) > 20.0)
        # approach grade over the 100 m preceding each point (5 samples x 20 m)
        elevs = [elev_lookup.nearest(p["lat"], p["lon"]) if elev_lookup else None
                 for p in profile]
        for i, p in enumerate(profile):
            g = 0.0
            j = max(0, i - 5)
            if elevs[i] is not None and elevs[j] is not None and i > j:
                d = haversine_m(profile[j]["lat"], profile[j]["lon"], p["lat"], p["lon"])
                if d > 0:
                    g = (elevs[i] - elevs[j]) / d
            p["approach_grade"] = round(g, 4)
            p["grade_pct"] = round(100.0 * g, 2)
        for i, p in enumerate(profile):
            gx, gy = project(p["lat"], p["lon"], glat0, glon0)
            best_d, best_s = math.inf, None
            for (sx, sy, s) in sett_xy:
                d = math.dist((gx, gy), (sx, sy))
                if d < best_d:
                    best_d, best_s = d, s
            p["dist_settlement_m"] = best_d if best_s else math.inf
            p["nearest_settlement"] = best_s
            delta = p["v_upstream"] - p["v_safe"]
            sustained = delta_flags[i] and ((i > 0 and delta_flags[i - 1]) or
                                            (i + 1 < len(profile) and delta_flags[i + 1]))
            village_risk = (p["v_upstream"] > 65 and best_d <= 250.0
                            and not has_maxspeed and not has_calming)
            curve_risk = sustained and delta > 20.0
            all_profiles.append(p)
            if allow_hazards and (curve_risk or village_risk):
                types = []
                if curve_risk:
                    types.append("Speed-transition curve")
                if village_risk:
                    types.append("Village-entry transition")
                hazards.append({
                    "lat": p["lat"], "lon": p["lon"], "way_id": way.get("id"),
                    "highway": tags.get("highway", ""), "tags": dict(tags),
                    "radius_m": p["radius_m"], "v_safe": round(p["v_safe"], 1),
                    "v_upstream": p["v_upstream"], "delta_v": round(max(delta, 0.0), 1),
                    "dist_settlement_m": round(best_d, 1) if math.isfinite(best_d) else None,
                    "nearest_settlement": (best_s.get("name") or best_s.get("kind", "")) if best_s else "",
                    "nearest_settlement_kind": best_s.get("kind", "") if best_s else "",
                    "has_maxspeed": has_maxspeed, "has_traffic_calming": has_calming,
                    "lit": tags.get("lit") == "yes",
                    "ssd_m": (round(stopping_sight_distance_m(
                        p["v_upstream"], f_longitudinal, p.get("approach_grade", 0.0)), 1)
                        if stopping_sight_distance_m(p["v_upstream"], f_longitudinal,
                                                     p.get("approach_grade", 0.0)) else None),
                    "night_visibility_flag": bool(
                        (stopping_sight_distance_m(p["v_upstream"], f_longitudinal,
                                                   p.get("approach_grade", 0.0)) or 0) > HEADLIGHT_RANGE_M
                        and tags.get("lit") != "yes"),
                    "downhill_curve_flag": bool(p.get("approach_grade", 0.0) <= -0.04 and delta >= 20.0),
                    "hazard_type": " + ".join(types),
                    "approach_grade": p.get("approach_grade", 0.0),
                    "grade_pct": p.get("grade_pct", 0.0),
                })
    return all_profiles, hazards
