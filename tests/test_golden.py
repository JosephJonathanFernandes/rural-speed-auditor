"""Golden regression: pins the offline headline numbers quoted in README "Key results".

If a change is *meant* to move these numbers, regenerate the golden file with
    python tests/test_golden.py --update
and update the README Key results table in the same change.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import audit  # noqa: E402
from src.fetch_osm import CORRIDORS  # noqa: E402

GOLDEN = Path(__file__).with_name("golden_results.json")
GOLDEN_ARGS = ["--offline", "--budget", "500000", "--no-validate"]


def corridor_metrics(key):
    args = audit.build_parser().parse_args(GOLDEN_ARGS + ["--corridor", key])
    r = audit.compute_corridor(key, CORRIDORS[key], args)
    d, w = r["dry_sites"], r["wet_sites"]
    return {
        "total_km": r["total_km"],
        "dry_flagged_points": len(r["dry_hazards"]),
        "wet_flagged_points": len(r["wet_hazards"]),
        "dry_sites": len(d),
        "wet_sites": len(w),
        "dry_high": audit.n_high(d),
        "wet_high": audit.n_high(w),
        "dry_cost_inr": sum(s["estimated_cost_inr"] for s in d),
        "wet_cost_inr": sum(s["estimated_cost_inr"] for s in w),
        "downhill_curve_sites": sum(1 for s in d if s.get("downhill_curve_flag")),
        "dry_downhill_points": sum(1 for h in r["dry_hazards"] if h.get("downhill_curve_flag")),
        "wet_downhill_points": sum(1 for h in r["wet_hazards"] if h.get("downhill_curve_flag")),
        "night_visibility_sites": sum(1 for s in d if s.get("night_visibility_flag")),
        "grade_clamped_profile_points": sum(1 for p in r["profiles"] if p.get("grade_clamped")),
        "grade_clamped_sites": sum(1 for s in d if s.get("grade_clamped")),
        "reverse_direction_sites": sum(1 for s in d if s.get("approach_direction") == "reverse"),
        "max_site_ssd_m": max((s.get("ssd_m") or 0.0 for s in d), default=0.0),
        "budget_selected_sites": len(r["selected"]),
        "budget_selected_cost_inr": r["selected_cost"],
        "budget_selected_ids": r["selected"],
        "plan_mean_expected_fatal_reduction_pct": r["plan"]["plan_mean_expected_fatal_reduction_pct"],
        "plan_mean_expected_serious_reduction_pct":
            r["plan"]["plan_mean_expected_serious_reduction_pct"],
        "plan_junction_review_sites_funded": r["plan"]["plan_junction_review_sites_funded"],
    }


@pytest.mark.parametrize("key", list(CORRIDORS))
def test_golden_corridor_results(key):
    all_golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    if key not in all_golden:
        pytest.fail(f"{key}: no golden entry; run `python tests/test_golden.py --update` "
                    "and add the corridor to the README Key results table")
    golden = all_golden[key]
    actual = corridor_metrics(key)
    diffs = {f: (golden[f], actual[f]) for f in golden if golden[f] != actual.get(f)}
    assert not diffs, f"{key}: golden drift (field: (golden, actual)) {diffs}"


FROZEN_V1 = Path(__file__).with_name("golden_results_v1_fields.json")


def test_golden_regeneration_kept_v1_fields():
    """Adding golden fields must never move a value that was already pinned (snapshot of
    the golden file before the expected-harm fields were added)."""
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    frozen = json.loads(FROZEN_V1.read_text(encoding="utf-8"))
    for key, fields in frozen.items():
        moved = {f: (v, golden[key].get(f)) for f, v in fields.items() if golden[key].get(f) != v}
        assert not moved, f"{key}: pre-existing golden fields changed {moved}"


if __name__ == "__main__" and "--update" in sys.argv:
    GOLDEN.write_text(json.dumps({k: corridor_metrics(k) for k in CORRIDORS}, indent=2) + "\n",
                      encoding="utf-8")
    print(f"wrote {GOLDEN}")
