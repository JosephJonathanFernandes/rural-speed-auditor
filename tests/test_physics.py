import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.fetch_osm import filter_ways, refs_match
from src.geometry_physics import (WET_F, audit_corridor, circumradius, gaussian_smooth,
                                  haversine_m, resample_polyline, safe_speed_kmh,
                                  stopping_sight_distance_m, stitch_ways)
from src.intervention_planner import build_sites, classify_severity, cluster_hazards, risk_score
from src.map_renderer import douglas_peucker


def test_circumradius_known_circle():
    # points on circle radius 100 centred origin
    pts = [(100.0, 0.0), (0.0, 100.0), (-100.0, 0.0)]
    assert circumradius(*pts) == pytest_approx(100.0)


def pytest_approx(v, tol=1.0):
    class A:
        def __eq__(self, other):
            return abs(other - v) <= tol
    return A()


def test_circumradius_collinear_is_inf():
    assert circumradius((0, 0), (10, 0), (20, 0)) == math.inf


def test_irc73_speed_formula():
    # V = sqrt(127 * R * (0.07+0.15)) ; R=100 -> sqrt(2794)=52.86
    assert abs(safe_speed_kmh(100.0) - math.sqrt(127 * 100 * 0.22)) < 1e-6
    assert abs(safe_speed_kmh(100.0) - 52.86) < 0.1


def test_safe_speed_capped():
    assert safe_speed_kmh(10_000.0, cap_kmh=80) == 80


def test_straight_line_no_false_curve_after_smoothing():
    # straight east line with +-3 m perpendicular jitter every other node
    raw = [(i * 20.0, (3.0 if i % 2 else -3.0)) for i in range(30)]
    smoothed = gaussian_smooth(raw)
    radii = [circumradius(smoothed[i - 3], smoothed[i], smoothed[i + 3])
             for i in range(3, len(smoothed) - 3)]
    assert min(radii) > 800  # effectively straight -> no phantom curve


def test_resample_uniform_spacing():
    pts = resample_polyline([(0.0, 0.0), (1000.0, 0.0)], step_m=20.0)
    gaps = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    assert all(abs(g - 20.0) < 1e-6 for g in gaps[:-1])


def test_tight_curve_still_detected():
    # arc of radius 60 m, 240 m long, sampled at 20 m in local coords -> lat/lon near equator-ish
    lat0, lon0 = 20.8, 85.3
    coords = []
    # straight approach (300 m) + R=60 m arc (240 m) + straight exit (300 m):
    # total chain >500 m (short-chain hazard suppression does not apply)
    for s in range(-300, 1, 20):
        coords.append((lat0, lon0 + math.degrees(s / (6371000.0 * math.cos(math.radians(lat0))))))
    for arc_m in range(20, 241, 20):
        th = arc_m / 60.0  # arc length / R (radians)
        x, y = 60.0 * math.sin(th), 60.0 * (1 - math.cos(th))
        lat = lat0 + math.degrees(y / 6371000.0)
        lon = lon0 + math.degrees(x / (6371000.0 * math.cos(math.radians(lat0))))
        coords.append((lat, lon))
    th_end = 240 / 60.0
    xe, ye = 60.0 * math.sin(th_end), 60.0 * (1 - math.cos(th_end))
    dx, dy = math.cos(th_end), math.sin(th_end)  # exit tangent direction
    for s in range(20, 301, 20):
        x, y = xe + dx * s, ye + dy * s
        coords.append((lat0 + math.degrees(y / 6371000.0),
                       lon0 + math.degrees(x / (6371000.0 * math.cos(math.radians(lat0))))))
    ways = [{"id": 1, "tags": {"highway": "trunk"}, "coords": coords}]
    _, hazards = audit_corridor(ways, [])
    assert hazards, "60 m radius curve at 80 km/h approach must flag"
    assert min(h["radius_m"] for h in hazards) < 150


def test_village_entry_flag():
    # straight trunk road passing a village node, no maxspeed/calming tags
    lat0, lon0 = 20.8, 85.3
    coords = [(lat0, lon0 + i * 0.0002) for i in range(-25, 26)]  # ~22 m spacing, >500 m chain
    ways = [{"id": 2, "tags": {"highway": "trunk"}, "coords": coords}]
    settlements = [{"id": 9, "kind": "village", "name": "Testpur",
                    "lat": lat0 + 0.0005, "lon": lon0, "tags": {}}]
    _, hazards = audit_corridor(ways, settlements)
    assert any("Village-entry" in h["hazard_type"] for h in hazards)


def test_severity_classification():
    high = [{"delta_v": 40.0, "radius_m": 50.0, "dist_settlement_m": 900.0, "hazard_type": "Speed-transition curve"}]
    assert classify_severity(high)[0] == "High"
    med = [{"delta_v": 25.0, "radius_m": 200.0, "dist_settlement_m": 900.0, "hazard_type": "Speed-transition curve"}]
    assert classify_severity(med)[0] == "Medium"
    vill = [{"delta_v": 5.0, "radius_m": math.inf, "dist_settlement_m": 50.0, "hazard_type": "Village-entry transition"}]
    assert classify_severity(vill)[0] == "Village Entry"


def test_clustering_and_risk_bounds():
    a = {"lat": 20.8, "lon": 85.3, "delta_v": 40.0, "radius_m": 60.0,
         "dist_settlement_m": 100.0, "hazard_type": "Speed-transition curve",
         "v_safe": 40.0, "v_upstream": 80, "has_maxspeed": False, "has_traffic_calming": False}
    b = dict(a, lat=20.8 + 50 / 111320.0)   # ~50 m away -> same cluster
    c = dict(a, lat=20.8 + 5000 / 111320.0) # 5 km away -> own cluster
    assert len(cluster_hazards([a, b, c])) == 2
    assert 0 <= risk_score(a) <= 100
    sites = build_sites([a, b, c])
    assert sites[0]["site_id"] == "RSH-001"
    assert sites[0]["estimated_cost_inr"] > 0


def _arc_coords(radius_m, total_arc_m, node_spacing_m, lat0=20.8, lon0=85.3):
    coords = []
    s = 0.0
    while s <= total_arc_m + 1e-9:
        th = s / radius_m
        x, y = radius_m * math.sin(th), radius_m * (1 - math.cos(th))
        coords.append((lat0 + math.degrees(y / 6371000.0),
                       lon0 + math.degrees(x / (6371000.0 * math.cos(math.radians(lat0))))))
        s += node_spacing_m
    return coords


def test_sparse_arc_recovers_true_radius():
    # Nodes every 60 m on a R=180 m arc: Catmull-Rom + 80 m chord must recover R within 15%
    coords = _arc_coords(180.0, 720.0, 60.0)
    ways = [{"id": 1, "tags": {"highway": "trunk", "ref": "NH55"}, "coords": coords}]
    profiles, _ = audit_corridor(ways, [])
    radii = sorted(p["radius_m"] for p in profiles if math.isfinite(p["radius_m"]))
    mid = radii[len(radii) // 4: 3 * len(radii) // 4]  # interior, away from spline ends
    median_r = mid[len(mid) // 2]
    assert abs(median_r - 180.0) / 180.0 < 0.15, f"recovered R={median_r}"


def test_ref_normalization_and_exclusions():
    assert refs_match({"ref": "NH 55"}, "NH 55")
    assert refs_match({"ref": "NH55"}, "NH 55")
    assert refs_match({"ref": "NH-55"}, "NH55")
    assert not refs_match({"ref": "NH 53"}, "NH 55")
    lat0, lon0 = 20.8, 85.3
    def straight(dlat=0.01):
        return [(lat0, lon0), (lat0 + dlat, lon0 + 0.01)]
    ways = [
        {"id": 1, "tags": {"highway": "trunk", "ref": "NH55"}, "coords": straight()},
        {"id": 2, "tags": {"highway": "trunk_link", "ref": "NH55"}, "coords": straight()},
        {"id": 3, "tags": {"highway": "trunk", "ref": "NH55", "junction": "roundabout"}, "coords": straight()},
        {"id": 4, "tags": {"highway": "secondary", "ref": "SH63"}, "coords": straight()},
        {"id": 5, "tags": {"highway": "trunk", "ref": "NH 55", "toll": "yes"}, "coords": straight()},
    ]
    kept, stats = filter_ways(ways, ref="NH 55", haversine_fn=haversine_m)
    assert [w["id"] for w in kept] == [1]
    assert stats["excluded_link"] == 1 and stats["excluded_roundabout"] == 1
    assert stats["excluded_toll_or_bridge_approach"] == 1 and stats["excluded_ref_mismatch"] == 1
    kept_all, _ = filter_ways(ways, ref="NH 55", all_roads=True, haversine_fn=haversine_m)
    assert 4 in [w["id"] for w in kept_all]


def test_stitching_joins_contiguous_ways():
    lat0, lon0 = 20.8, 85.3
    step = 0.001
    a = {"id": 1, "tags": {"highway": "trunk", "ref": "NH55"},
         "coords": [(lat0, lon0 + i * step) for i in range(6)]}
    b = {"id": 2, "tags": {"highway": "trunk", "ref": "NH55"},
         "coords": [(lat0, lon0 + i * step) for i in range(5, 11)]}
    other = {"id": 3, "tags": {"highway": "trunk", "ref": "NH53"},
             "coords": [(lat0 + 0.05, lon0), (lat0 + 0.06, lon0)]}
    stitched = stitch_ways([a, b, other])
    assert len(stitched) == 2
    big = max(stitched, key=lambda w: len(w["coords"]))
    assert len(big["coords"]) == 11 and set(big["way_ids"]) == {1, 2}


def test_wet_scenario_increases_delta_and_night_flag():
    coords = _arc_coords(60.0, 360.0, 20.0)
    # extend with tangent straights so the chain exceeds 500 m
    lat0, lon0 = 20.8, 85.3
    pre = [(lat0, lon0 + math.degrees(s / (6371000.0 * math.cos(math.radians(lat0)))))
           for s in range(-300, 0, 20)]
    th_end = 360 / 60.0
    xe, ye = 60.0 * math.sin(th_end), 60.0 * (1 - math.cos(th_end))
    dx, dy = math.cos(th_end), math.sin(th_end)
    post = [(lat0 + math.degrees((ye + dy * s) / 6371000.0),
             lon0 + math.degrees((xe + dx * s) / (6371000.0 * math.cos(math.radians(lat0)))))
            for s in range(20, 301, 20)]
    coords = pre + coords + post
    ways = [{"id": 1, "tags": {"highway": "trunk", "ref": "NH55"}, "coords": coords}]
    _, dry = audit_corridor(ways, [], f=0.15)
    _, wet = audit_corridor(ways, [], f=WET_F)
    assert dry and wet
    assert max(h["delta_v"] for h in wet) > max(h["delta_v"] for h in dry)
    # 80 km/h SSD (dry, f_long=0.35) exceeds 65 m headlight range; no lit=yes tags
    assert stopping_sight_distance_m(80, 0.35) > 65
    assert any(h["night_visibility_flag"] for h in dry)
    lit_ways = [{"id": 1, "tags": {"highway": "trunk", "ref": "NH55", "lit": "yes"}, "coords": coords}]
    _, lit_haz = audit_corridor(lit_ways, [], f=0.15)
    assert lit_haz and all(not h["night_visibility_flag"] for h in lit_haz)


def test_douglas_peucker_simplifies():
    coords = [(20.8, 85.3 + i * 0.0001) for i in range(50)]  # straight line in lon
    coords[25] = (coords[25][0] + 0.001, coords[25][1])      # one spike kept
    simplified = douglas_peucker(coords, 5.0)
    assert 3 <= len(simplified) < len(coords)


def test_haversine_sanity():
    # 1 degree latitude ~ 111 km
    assert abs(haversine_m(20.0, 85.0, 21.0, 85.0) - 111195) < 500
