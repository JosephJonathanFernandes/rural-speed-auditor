"""Optional crash-history weighting (iRAD/eDAR). Uses ONLY the synthetic fixture."""
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import audit  # noqa: E402
from src.crash_history import CrashHistory, crash_uplift, load_crash_csv  # noqa: E402
from src.fetch_osm import CORRIDORS  # noqa: E402
from src.intervention_planner import build_sites  # noqa: E402
from src.map_renderer import write_sheet  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "sample_irad_synthetic.csv"
M_PER_DEG_LAT = 110574.0


def _haz(lat, lon, **kw):
    h = {"lat": lat, "lon": lon, "way_id": 1, "tags": {}, "radius_m": 150.0,
         "v_safe": 50.0, "v_upstream": 80, "delta_v": 30.0, "dist_settlement_m": 900.0,
         "nearest_settlement": "", "has_maxspeed": False, "has_traffic_calming": False,
         "hazard_type": "Speed-transition curve", "night_visibility_flag": False,
         "ssd_m": 120.0, "lit": False, "downhill_curve_flag": False,
         "approach_grade": 0.0, "grade_pct": 0.0}
    h.update(kw)
    return h


def test_fixture_is_marked_synthetic():
    first = FIXTURE.read_text(encoding="utf-8").splitlines()[0]
    assert "SYNTHETIC" in first


def test_uplift_formula_and_cap():
    assert [crash_uplift(n) for n in (0, 1, 2, 4, 9)] == [0, 5, 10, 20, 20]


def test_site_with_recorded_fatalities():
    lat, lon = 20.8, 85.3
    base = build_sites([_haz(lat, lon)])[0]
    assert base["risk_score"] == 62.0  # modelled score used by the spec scenario
    crashes = CrashHistory([
        {"lat": lat + 120 / M_PER_DEG_LAT, "lon": lon, "year": 2024, "severity": "fatal"},
        {"lat": lat - 200 / M_PER_DEG_LAT, "lon": lon, "year": 2025, "severity": "fatal"},
        {"lat": lat + 400 / M_PER_DEG_LAT, "lon": lon, "year": 2025, "severity": "fatal"},
    ])
    s = build_sites([_haz(lat, lon)], crashes=crashes)[0]
    assert s["crash_count_250m"] == 2
    assert s["crash_uplift"] == 10
    assert s["risk_score_modelled"] == 62.0 and s["risk_score"] == 72.0


def test_risk_score_stays_capped_at_100():
    crashes = CrashHistory([{"lat": 20.8, "lon": 85.3, "year": 2024, "severity": "fatal"}] * 6)
    s = build_sites([_haz(20.8, 85.3, radius_m=40.0, delta_v=50.0, downhill_curve_flag=True)],
                    crashes=crashes)[0]
    assert s["crash_uplift"] == 20 and s["risk_score"] == 100.0


def test_no_crash_csv_leaves_scores_unchanged():
    s = build_sites([_haz(20.8, 85.3)])[0]
    assert s["crash_count_250m"] is None and s["crash_uplift"] == 0.0
    assert s["risk_score"] == s["risk_score_modelled"]


def test_malformed_rows_skipped_and_counted():
    ch = load_crash_csv(FIXTURE)
    assert ch.skipped_rows == 1          # non-numeric latitude
    assert ch.ignored_severity == 1      # minor injury is not counted
    assert len(ch.crashes) == 3          # 2 fatal + 1 grievous
    assert {c["severity"] for c in ch.crashes} == {"fatal", "grievous injury"}


def test_missing_columns_raise_clear_error(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("lat,lon\n18.8,82.6\n", encoding="utf-8")
    with pytest.raises(ValueError, match="lat, lon, year, severity"):
        load_crash_csv(bad)


def _ghat(extra):
    key = "ghat_nh26_koraput"
    args = audit.build_parser().parse_args(
        ["--offline", "--no-validate", "--corridor", key] + extra)
    return audit.compute_corridor(key, CORRIDORS[key], args)


def test_default_offline_audit_never_uses_crash_data():
    r = _ghat([])
    assert r["crashes"] is None
    assert all(s["crash_count_250m"] is None and s["crash_uplift"] == 0 for s in r["sites"])
    assert r["scenario_summary"]["crash_history"].startswith("not used")


def test_crash_csv_end_to_end_columns(tmp_path):
    r = _ghat(["--crash-csv", str(FIXTURE)])
    hit = [s for s in r["sites"] if s["crash_count_250m"]]
    assert hit, "synthetic crashes sit next to an NH-26 site"
    assert all(s["risk_score"] == min(100.0, round(s["risk_score_modelled"] + s["crash_uplift"], 1))
               for s in r["sites"])
    csv_path, _ = write_sheet(r["sites"], tmp_path)
    with csv_path.open(encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    for col in ("crash_count_250m", "crash_uplift", "approach_direction", "grade_clamped"):
        assert col in header
