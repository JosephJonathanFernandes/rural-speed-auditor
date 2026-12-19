"""Nilsson Power Model and the CMF-derived speed reduction."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.intervention_planner import (INJURY_POWER, cmf_speed_reduction,  # noqa: E402
                                      power_model_reduction)


def test_known_values_70_to_63():
    assert round(power_model_reduction(70, 7, 4), 1) == 34.4
    assert round(power_model_reduction(70, 7, 3), 1) == 27.1


def test_no_speed_change_gives_zero():
    assert power_model_reduction(70, 0, 4) == 0.0
    assert power_model_reduction(70, 0, 3) == 0.0


def test_speed_reduction_larger_than_speed_clamps_at_zero():
    assert power_model_reduction(70, 90, 4) == 100.0
    assert power_model_reduction(70, 90, 3) == 100.0


def test_cmf_derived_speed_reduction_high_package_at_80():
    assert INJURY_POWER == 2.0
    dv = cmf_speed_reduction(80, 20.5)
    assert round(dv, 2) == 8.67
    assert round(80 - dv, 1) == 71.3


@pytest.mark.parametrize("p, expected", [(4.0, 36.8), (4.6, 41.0)])
def test_derived_fatal_equals_closed_form(p, expected):
    cmf = 0.205
    via_speed = power_model_reduction(80, cmf_speed_reduction(80, 20.5), p)
    closed = 100.0 * (1.0 - (1.0 - cmf) ** (p / 2.0))
    assert abs(via_speed - closed) < 1e-9
    assert round(via_speed, 1) == expected


def test_percentages_independent_of_approach_speed():
    for p in (4.0, 3.0):
        at80 = power_model_reduction(80, cmf_speed_reduction(80, 20.5), p)
        at70 = power_model_reduction(70, cmf_speed_reduction(70, 20.5), p)
        assert abs(at80 - at70) < 1e-9
    assert cmf_speed_reduction(80, 20.5) != cmf_speed_reduction(70, 20.5)


def _haz(lat, lon, **kw):
    h = {"lat": lat, "lon": lon, "way_id": 1, "tags": {}, "radius_m": 60.0,
         "v_safe": 40.0, "v_upstream": 80, "delta_v": 40.0, "dist_settlement_m": 900.0,
         "nearest_settlement": "", "has_maxspeed": False, "has_traffic_calming": False,
         "hazard_type": "Speed-transition curve", "night_visibility_flag": False,
         "ssd_m": 120.0, "lit": False, "downhill_curve_flag": False,
         "approach_grade": 0.0, "grade_pct": 0.0}
    h.update(kw)
    return h


def _hazards():
    return [_haz(20.80, 85.30),  # High (dV 40)
            _haz(20.82, 85.32, delta_v=25.0, v_safe=55.0, radius_m=140.0),  # Medium
            _haz(20.84, 85.34, delta_v=0.0, v_safe=80.0, radius_m=600.0,
                 dist_settlement_m=120.0, hazard_type="Village-entry transition",
                 v_upstream=70)]


def test_build_sites_emits_speed_harm_fields():
    from src.intervention_planner import build_sites
    sites = build_sites(_hazards())
    high = next(s for s in sites if s["severity"] == "High")
    assert high["speed_reduction_kmh_mid"] == 8.67 and high["v_after_kmh"] == 71.3
    assert (high["expected_fatal_reduction_pct_low"], high["expected_fatal_reduction_pct"],
            high["expected_fatal_reduction_pct_high"]) == (29.4, 36.8, 43.8)
    assert high["expected_serious_reduction_pct"] == 29.1
    assert high["speed_source"].startswith("Derived from FHWA CMF Clearinghouse")
    assert high["speed_source"].endswith(
        "via Nilsson Power Model (exponent 2 for all injury crashes); "
        "not an independent speed measurement.")
    for s in sites:
        for k in ("expected_fatal_reduction_pct", "expected_serious_reduction_pct"):
            assert 0.0 <= s[k + "_low"] <= s[k] <= s[k + "_high"] <= 100.0


def test_power_exponents_never_change_ranking():
    from src.intervention_planner import build_sites
    base = build_sites(_hazards())
    alt = build_sites(_hazards(), power_fatal=4.6, power_serious=3.5)
    keys = ("site_id", "risk_score", "estimated_cost_inr", "risk_reduction_per_lakh",
            "severity", "lat", "lon", "v_after_kmh", "speed_reduction_kmh_mid")
    assert [[s[k] for k in keys] for s in base] == [[s[k] for k in keys] for s in alt]
    assert [s["expected_fatal_reduction_pct"] for s in base] != \
        [s["expected_fatal_reduction_pct"] for s in alt]


def test_rounding_ties_do_not_depend_on_speed():
    """CMF 25% gives exactly 43.75% fatal at any speed; float noise must not round it
    to 43.7 at one speed and 43.8 at another."""
    from src.intervention_planner import PACKAGES, speed_harm_fields
    at = {v: speed_harm_fields(v, PACKAGES["High"]) for v in (60, 70, 80, 90)}
    highs = {f["expected_fatal_reduction_pct_high"] for f in at.values()}
    assert highs == {43.8}
    for k in ("expected_fatal_reduction_pct", "expected_serious_reduction_pct",
              "expected_fatal_reduction_pct_low", "expected_serious_reduction_pct_high"):
        assert len({f[k] for f in at.values()}) == 1, k
