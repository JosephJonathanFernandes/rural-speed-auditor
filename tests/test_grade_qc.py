"""Grade QC (median then clamp) and direction-aware approach grades."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import audit  # noqa: E402
from src.elevation import clean_grades  # noqa: E402
from src.geometry_physics import DEFAULT_MAX_GRADE, audit_corridor  # noqa: E402

R_EARTH = 6371000.0


def test_sustained_srtm_cliff_is_clamped():
    out = clean_grades([-0.6766] * 5)
    assert all(g == -DEFAULT_MAX_GRADE and c for g, c in out)


def test_median_runs_before_clamp_isolated_spike_removed():
    # a single cliff sample is removed by the median, so nothing is clamped
    out = clean_grades([0.0, 0.0, -0.6766, 0.0, 0.0])
    assert [g for g, _ in out] == [0.0] * 5
    assert not any(c for _, c in out)


def test_plausible_grade_untouched():
    out = clean_grades([-0.05, -0.05, -0.05])
    assert out == [(-0.05, False)] * 3


def test_grade_qc_off_returns_raw():
    raw = [0.0, -0.6766, 0.0]
    assert clean_grades(raw, max_grade=None) == [(g, False) for g in raw]


def test_cli_max_grade_parsing():
    assert audit.parse_max_grade("12") == 0.12
    assert audit.parse_max_grade("off") is None
    assert audit.build_parser().parse_args([]).max_grade == DEFAULT_MAX_GRADE


def _curve_way(oneway=None):
    """300 m straight -> R=60 m arc (240 m) -> 300 m straight, heading east."""
    lat0, lon0 = 20.8, 85.3
    kx = R_EARTH * math.cos(math.radians(lat0))

    def ll(x, y):
        return (lat0 + math.degrees(y / R_EARTH), lon0 + math.degrees(x / kx))

    pts = [ll(s, 0.0) for s in range(-300, 1, 20)]
    for arc in range(20, 241, 20):
        th = arc / 60.0
        pts.append(ll(60.0 * math.sin(th), 60.0 * (1 - math.cos(th))))
    th = 240 / 60.0
    xe, ye = 60.0 * math.sin(th), 60.0 * (1 - math.cos(th))
    for s in range(20, 301, 20):
        pts.append(ll(xe + math.cos(th) * s, ye + math.sin(th) * s))
    tags = {"highway": "trunk", "ref": "NH55"}
    if oneway:
        tags["oneway"] = oneway
    return {"id": 1, "tags": tags, "coords": pts}


def _rising_elevation(coords, grade=0.06):
    """Elevation rising at `grade` along the digitised direction (chainage)."""
    elev, e, prev = [], 100.0, None
    for c in coords:
        if prev is not None:
            e += grade * math.hypot((c[0] - prev[0]) * 110540.0,
                                    (c[1] - prev[1]) * 111320.0 * math.cos(math.radians(c[0])))
        elev.append((c[0], c[1], e))
        prev = c
    return elev


def test_two_way_road_flags_reverse_direction_downhill():
    way = _curve_way()
    _, hazards = audit_corridor([way], [], elev_points=_rising_elevation(way["coords"]))
    curve = [h for h in hazards if h["delta_v"] >= 20.0]
    assert curve
    rev = [h for h in curve if h["downhill_curve_flag"]]
    assert rev and all(h["approach_direction"] == "reverse" for h in rev)
    assert all(-0.09 < h["approach_grade"] <= -0.05 for h in rev)
    assert not any(h["grade_clamped"] for h in rev)


def test_oneway_carriageway_ignores_reverse_grade():
    way = _curve_way(oneway="yes")
    _, hazards = audit_corridor([way], [], elev_points=_rising_elevation(way["coords"]))
    assert hazards
    assert not any(h["downhill_curve_flag"] for h in hazards)
    assert all(h["approach_direction"] == "forward" for h in hazards)


def test_clamped_grade_marked_on_hazard():
    way = _curve_way()
    _, hazards = audit_corridor([way], [],
                                elev_points=_rising_elevation(way["coords"], grade=0.40))
    rev = [h for h in hazards if h["downhill_curve_flag"]]
    assert rev and all(h["grade_clamped"] and h["approach_grade"] == -DEFAULT_MAX_GRADE
                       for h in rev)
