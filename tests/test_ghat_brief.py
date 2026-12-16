import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.fetch_osm import CORRIDORS
from src.intervention_planner import PACKAGES, apply_budget, build_sites
from src.map_renderer import write_pwd_brief
from src.validation import compute_validation, format_validation_lines


def _haz(lat, lon, **kw):
    h = {"lat": lat, "lon": lon, "way_id": 1, "tags": {}, "radius_m": 50.0,
         "v_safe": 40.0, "v_upstream": 80, "delta_v": 40.0,
         "dist_settlement_m": 900.0, "nearest_settlement": "",
         "has_maxspeed": False, "has_traffic_calming": False,
         "hazard_type": "Speed-transition curve", "night_visibility_flag": False,
         "ssd_m": 127.6, "lit": False, "downhill_curve_flag": False,
         "approach_grade": 0.0, "grade_pct": 0.0}
    h.update(kw)
    return h


def test_ghat_preset_registered_with_cache():
    assert "ghat_nh26_koraput" in CORRIDORS
    p = CORRIDORS["ghat_nh26_koraput"]
    assert p["ref"] == "NH 26" and p["upstream_kmh"] == 60
    assert Path(p["cache"]).exists()


def test_boq_items_sum_to_package_midpoint():
    mids = {"High": 98000, "Medium": 52000, "Village Entry Transition": 68000}
    for pkg_key, mid in mids.items():
        total = sum(it["qty"] * it["rate_inr"] for it in PACKAGES[pkg_key]["boq_items"])
        assert total == mid, (pkg_key, total)
        assert "IRC:" in PACKAGES[pkg_key]["irc_codes"]


def test_pwd_brief_contents(tmp_path):
    sites = build_sites([_haz(20.8, 85.3)])
    apply_budget(sites, 500000)
    out = write_pwd_brief(sites, tmp_path, corridor_name="NH-55 test",
                          summary={"total_km": 50.0, "dry_high": 1, "wet_high": 2,
                                   "budget_inr": 500000, "within_budget_n": 1, "segments": 3},
                          validation_lines=["inspected_sites: 1 (confirmed_hazard=1)"])
    text = out.read_text(encoding="utf-8")
    assert out.exists()
    assert "IRC:67-2022" in text and "IRC:99-2018" in text
    assert "Bill of Quantities" in text and "98,000" in text
    assert "Google Maps" in text and "checkbox" not in text.lower()
    assert "☐" in text  # inspection checkboxes
    assert "Spot-check" in text or "spot-check" in text


def test_validation_precision_math():
    sites = build_sites([_haz(20.8000, 85.3000), _haz(20.8100, 85.3100, way_id=2),
                         _haz(20.8200, 85.3200, way_id=3)])
    gt = [
        {"corridor": "test_corr", "site_id": sites[0]["site_id"], "lat": sites[0]["lat"],
         "lon": sites[0]["lon"], "label": "confirmed_hazard", "evidence": "esri_mosaic", "notes": ""},
        {"corridor": "test_corr", "site_id": sites[1]["site_id"], "lat": sites[1]["lat"],
         "lon": sites[1]["lon"], "label": "osm_artifact", "evidence": "esri_mosaic", "notes": "straight"},
        {"corridor": "test_corr", "site_id": sites[2]["site_id"], "lat": sites[2]["lat"],
         "lon": sites[2]["lon"], "label": "already_signed", "evidence": "streetview", "notes": "signed"},
        {"corridor": "other_corr", "site_id": "RSH-001", "lat": 0, "lon": 0,
         "label": "confirmed_hazard", "evidence": "", "notes": ""},
    ]
    v = compute_validation(sites, gt, "test_corr")
    assert v["inspected"] == 3 and v["confirmed_hazard"] == 1
    assert v["osm_artifact"] == 1 and v["already_signed"] == 1
    assert v["precision_all_pct"] == 33.3
    assert v["precision_decisive_pct"] == 50.0
    lines = format_validation_lines(v)
    assert any("precision_all" in x for x in lines)
