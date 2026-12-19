import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.geometry_physics import audit_corridor, stopping_sight_distance_m
from src.intervention_planner import apply_budget, build_sites, carriageways_affected
from src.map_renderer import write_kml


def _haz(lat, lon, way_id=1, oneway=None, radius=80.0, delta=30.0, **kw):
    tags = {}
    if oneway:
        tags["oneway"] = oneway
    h = {"lat": lat, "lon": lon, "way_id": way_id, "tags": tags,
         "radius_m": radius, "v_safe": 80 - delta, "v_upstream": 80,
         "delta_v": delta, "dist_settlement_m": 900.0,
         "nearest_settlement": "", "has_maxspeed": False,
         "has_traffic_calming": False, "hazard_type": "Speed-transition curve",
         "night_visibility_flag": False, "ssd_m": 127.6, "lit": False,
         "downhill_curve_flag": False, "approach_grade": 0.0, "grade_pct": 0.0}
    h.update(kw)
    return h


def test_grade_adjusted_ssd_downhill_longer_than_flat():
    flat = stopping_sight_distance_m(80, 0.35, 0.0)
    downhill = stopping_sight_distance_m(80, 0.35, -0.04)
    uphill = stopping_sight_distance_m(80, 0.35, 0.04)
    assert downhill > flat > uphill
    # exact IRC:73 grade-adjusted form
    expected = 0.278 * 80 * 2.5 + 80 ** 2 / (254 * (0.35 - 0.04))
    assert abs(downhill - expected) < 1e-9


def test_downhill_curve_flag_and_risk_boost():
    # synthetic descending approach into a curve (elevations falling along +lon)
    lat0, lon0 = 20.8, 85.3
    coords = []
    elev = []
    # 600 m curve sequence: straight descending then R=60 arc, elev drops 8 m per 100 m
    for s in range(-300, 1, 20):
        coords.append((lat0, lon0 + math.degrees(s / (6371000.0 * math.cos(math.radians(lat0))))))
    for arc_m in range(20, 241, 20):
        th = arc_m / 60.0
        x, y = 60.0 * math.sin(th), 60.0 * (1 - math.cos(th))
        coords.append((lat0 + math.degrees(y / 6371000.0),
                       lon0 + math.degrees(x / (6371000.0 * math.cos(math.radians(lat0))))))
    th_end = 240 / 60.0
    xe, ye = 60.0 * math.sin(th_end), 60.0 * (1 - math.cos(th_end))
    dx, dy = math.cos(th_end), math.sin(th_end)
    for s in range(20, 301, 20):
        x, y = xe + dx * s, ye + dy * s
        coords.append((lat0 + math.degrees(y / 6371000.0),
                       lon0 + math.degrees(x / (6371000.0 * math.cos(math.radians(lat0))))))
    # elevation falls steadily with chainage: -8% grade everywhere
    elev = []
    e = 200.0
    prev = None
    for c in coords:
        if prev is not None:
            d = math.hypot((c[0] - prev[0]) * 111320, (c[1] - prev[1]) * 104000)
            e -= 0.08 * d
        elev.append((c[0], c[1], e))
        prev = c
    ways = [{"id": 1, "tags": {"highway": "trunk", "ref": "NH55"}, "coords": coords}]
    _, hazards = audit_corridor(ways, [], elev_points=elev)
    assert hazards
    assert any(h["downhill_curve_flag"] for h in hazards)
    assert any(h["approach_grade"] <= -0.04 for h in hazards)
    sites = build_sites(hazards)
    assert sites and sites[0]["downhill_curve_flag"]


def test_dual_carriageway_dedup_single_bidirectional_site():
    # two one-way carriageways 40 m apart, both flagged
    a = [_haz(20.8000, 85.3000, way_id=10, oneway="yes"),
         _haz(20.8001, 85.3000, way_id=10, oneway="yes")]
    b = [_haz(20.8000 + 40 / 111320.0, 85.3000, way_id=20, oneway="yes", delta=28.0),
         _haz(20.8001 + 40 / 111320.0, 85.3000, way_id=20, oneway="yes", delta=27.0)]
    members = a + b
    assert carriageways_affected(members) == 2
    sites = build_sites(members)
    assert len(sites) == 1 and sites[0]["carriageways_affected"] == 2
    # same carriageway only -> 1
    assert carriageways_affected(a) == 1


def test_junction_review_flag_and_ranking_demotion():
    open_site = _haz(20.81, 85.31, way_id=1, radius=60.0, delta=38.0)
    junction_site = _haz(20.82, 85.32, way_id=2, radius=18.0, delta=45.0)  # R<25
    near_junction = _haz(20.83, 85.33, way_id=3, radius=90.0, delta=30.0)
    sites = build_sites([junction_site, open_site, near_junction],
                        junction_points=[(20.83 + 20 / 111320.0, 85.33)])
    by_r = {s["min_radius_m"]: s for s in sites}
    assert by_r[18.0]["needs_junction_review"] is True
    assert by_r[90.0]["needs_junction_review"] is True   # within 40 m of deg>=3 node
    assert by_r[60.0]["needs_junction_review"] is False
    # demoted: open-road site ranks first despite lower delta_V
    assert sites[0]["min_radius_m"] == 60.0


def _site(sid, cost, rrpl, risk=80.0, junction=False):
    return {"site_id": sid, "estimated_cost_inr": cost,
            "risk_reduction_per_lakh": rrpl, "risk_score": risk,
            "needs_junction_review": junction, "within_budget": False}


def test_budget_selection_basic():
    sites = [_site("A", 100000, 5.0), _site("B", 400000, 1.0), _site("C", 100000, 4.0)]
    selected = apply_budget(sites, 250000)
    # A (100k) + C (100k) fit; B (400k) cannot
    assert set(selected) == {"A", "C"}
    flags = {s["site_id"]: s["within_budget"] for s in sites}
    assert flags == {"A": True, "B": False, "C": True}
    # junction-review sites are considered only after open-road sites
    sites2 = [_site("J", 100000, 99.0, junction=True), _site("O", 100000, 1.0)]
    assert apply_budget(sites2, 100000) == ["O"]


def _valued(sid, cost, reduction, junction=False):
    # risk_score x cmf_mid / 100 == reduction
    return {"site_id": sid, "estimated_cost_inr": cost, "risk_score": reduction * 10.0,
            "cmf_reduction_pct_mid": 10.0,
            "risk_reduction_per_lakh": round(reduction / (cost / 100000.0), 2),
            "needs_junction_review": junction, "within_budget": False}


def test_budget_knapsack_avoids_greedy_trap():
    # greedy by reduction-per-lakh takes A (16.7/lakh) first and strands INR 40k;
    # the exact optimum is B + C (16 points vs 10)
    sites = [_valued("A", 60000, 10.0), _valued("B", 50000, 8.0), _valued("C", 50000, 8.0)]
    assert set(apply_budget(sites, 100000)) == {"B", "C"}
    assert sum(s["estimated_cost_inr"] for s in sites if s["within_budget"]) <= 100000


def test_budget_junction_sites_only_use_leftover():
    sites = [_valued("J", 50000, 50.0, junction=True),
             _valued("O1", 60000, 6.0), _valued("O2", 30000, 3.0)]
    # open-road optimum spends 90k; J (50k) does not fit in the 10k left
    assert set(apply_budget(sites, 100000)) == {"O1", "O2"}
    # with more headroom J is funded from the remainder
    assert set(apply_budget(sites, 140000)) == {"O1", "O2", "J"}


def test_budget_never_exceeds_cap_and_none_clears():
    sites = [_valued(f"S{i}", 52000 + 16000 * (i % 2), 5.0 + i) for i in range(12)]
    for cap in (0, 51000, 500000, 10_000_000):
        apply_budget(sites, cap)
        assert sum(s["estimated_cost_inr"] for s in sites if s["within_budget"]) <= cap
    assert apply_budget(sites, None) == [] and not any(s["within_budget"] for s in sites)


def test_kml_generation(tmp_path):
    sites = build_sites([_haz(20.8, 85.3, delta=40.0, radius=50.0)])
    apply_budget(sites, 500000)
    out = write_kml(sites, tmp_path, corridor_name="NH-55 test")
    assert out.exists() and out.stat().st_size > 0
    root = ET.parse(str(out)).getroot()
    ns = "{http://www.opengis.net/kml/2.2}"
    placemarks = root.findall(f".//{ns}Placemark")
    assert len(placemarks) == 1
    desc = placemarks[0].findtext(f"{ns}description")
    assert "CMF crash reduction" in desc and "Est. cost INR" in desc
    coords = placemarks[0].findtext(f".//{ns}coordinates")
    lon, lat, _ = coords.split(",")
    assert abs(float(lat) - 20.8) < 1e-6 and abs(float(lon) - 85.3) < 1e-6


def test_cmf_fields_present():
    sites = build_sites([_haz(20.8, 85.3, delta=40.0, radius=50.0)])
    s = sites[0]
    assert s["cmf_reduction_pct_low"] == 16 and s["cmf_reduction_pct_high"] == 25
    assert s["risk_reduction_per_lakh"] > 0
    assert "FHWA" in s["cmf_source"]
