"""Plan-level expected harm reduction and power-model CLI exponents (reported only)."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import audit  # noqa: E402
from src.fetch_osm import CORRIDORS  # noqa: E402
from src.intervention_planner import format_inr, plan_harm_line, plan_harm_summary  # noqa: E402

NH55 = "nh55_dhenkanal_angul"
NH55_LINE = ("Selected ₹5,00,000 plan: mean expected fatal-crash reduction 31.7% at 4 open-road "
             "sites (+1 junction-review site funded from leftover budget, excluded from the mean)")


def _compute(key, extra=()):
    args = audit.build_parser().parse_args(
        ["--offline", "--no-validate", "--budget", "500000", "--corridor", key, *extra])
    return audit.compute_corridor(key, CORRIDORS[key], args)


def test_indian_digit_grouping():
    assert [format_inr(v) for v in (999, 500000, 1072000, 12345678)] == \
        ["999", "5,00,000", "10,72,000", "1,23,45,678"]


def test_nh55_junction_review_site_excluded_from_mean():
    r = _compute(NH55)
    plan = r["plan"]
    assert plan["plan_mean_expected_fatal_reduction_pct"] == 31.7
    assert plan["plan_open_road_sites_funded"] == 4
    assert plan["plan_junction_review_sites_funded"] == 1
    assert r["plan_line"] == NH55_LINE
    # including the junction-review RSH-005 would have given 32.7
    funded = [s["expected_fatal_reduction_pct"] for s in r["sites"] if s["within_budget"]]
    assert round(sum(funded) / len(funded), 1) == 32.7


def test_cli_prints_plan_line_matching_written_csv(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    assert audit.main(["--offline", "--no-validate", "--corridor", "rural_sh_nayagarh",
                       "--budget", "500000", "--output-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    with (tmp_path / "pwd_intervention_sheet.csv").open(encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh)
                if r["within_budget"] == "True" and r["needs_junction_review"] == "False"]
    mean = round(sum(float(r["expected_fatal_reduction_pct"]) for r in rows) / len(rows), 1)
    assert (f"Selected ₹5,00,000 plan: mean expected fatal-crash reduction {mean}% "
            f"at {len(rows)} open-road sites") in out


def test_only_junction_review_funded_gives_na():
    sites = [{"within_budget": True, "needs_junction_review": True,
              "expected_fatal_reduction_pct": 36.8, "expected_serious_reduction_pct": 29.1}] * 2
    plan = plan_harm_summary(sites)
    assert plan["plan_mean_expected_fatal_reduction_pct"] is None
    assert plan["plan_mean_expected_serious_reduction_pct"] is None
    assert plan["plan_junction_review_sites_funded"] == 2
    assert plan_harm_line(500000, plan) == (
        "Selected ₹5,00,000 plan: mean expected fatal-crash reduction n/a at 0 open-road "
        "sites (+2 junction-review sites funded from leftover budget, excluded from the mean)")


def test_no_junction_review_omits_parenthetical():
    sites = [{"within_budget": True, "needs_junction_review": False,
              "expected_fatal_reduction_pct": 33.6, "expected_serious_reduction_pct": 26.4}]
    assert plan_harm_line(100000, plan_harm_summary(sites)) == (
        "Selected ₹1,00,000 plan: mean expected fatal-crash reduction 33.6% at 1 open-road site")


def test_power_fatal_flag_changes_only_fatal_columns():
    base, alt = _compute(NH55), _compute(NH55, ["--power-fatal", "4.6"])
    assert audit.build_parser().parse_args([]).power_fatal == 4.0
    assert audit.build_parser().parse_args([]).power_serious == 3.0
    fatal_cols = {"expected_fatal_reduction_pct", "expected_fatal_reduction_pct_low",
                  "expected_fatal_reduction_pct_high"}
    for a, b in zip(base["sites"], alt["sites"]):
        assert {k: v for k, v in a.items() if k not in fatal_cols} == \
            {k: v for k, v in b.items() if k not in fatal_cols}
    assert [s["expected_fatal_reduction_pct"] for s in base["sites"]] != \
        [s["expected_fatal_reduction_pct"] for s in alt["sites"]]
    assert base["selected"] == alt["selected"]


def test_sheet_columns_and_brief_labels(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    audit.main(["--offline", "--no-validate", "--corridor", NH55, "--budget", "500000",
                "--output-dir", str(tmp_path)])
    with (tmp_path / "pwd_intervention_sheet.csv").open(encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    for col in ("speed_reduction_kmh_low", "speed_reduction_kmh_mid", "speed_reduction_kmh_high",
                "v_after_kmh", "expected_fatal_reduction_pct", "expected_fatal_reduction_pct_low",
                "expected_fatal_reduction_pct_high", "expected_serious_reduction_pct",
                "expected_serious_reduction_pct_low", "expected_serious_reduction_pct_high",
                "speed_source"):
        assert col in header, col
    brief = (tmp_path / "pwd_audit_brief.html").read_text(encoding="utf-8")
    assert "CMF crash reduction (curve / speed-related crashes, FHWA/iRAP)" in brief
    assert "Expected fatal/serious reduction (speed model)" in brief
    kml = (tmp_path / "corridor_audit.kml").read_text(encoding="utf-8")
    assert "Expected fatal/serious reduction (speed model)" in kml


def test_brief_pilot_kpis_one_row_per_funded_site(tmp_path, monkeypatch):
    import re
    monkeypatch.chdir(ROOT)
    audit.main(["--offline", "--no-validate", "--corridor", NH55, "--budget", "500000",
                "--output-dir", str(tmp_path)])
    brief = (tmp_path / "pwd_audit_brief.html").read_text(encoding="utf-8")
    assert "<h2>Pilot KPIs</h2>" in brief
    assert NH55_LINE in brief
    kpi = brief.split("<h2>Pilot KPIs</h2>", 1)[1].split("</table>", 1)[0]
    assert "Measured V85 before" in kpi and "Measured V85 after 30 days" in kpi
    rows = re.findall(r"<tr><td><b>(RSH-\d+)</b></td><td>[^<]*</td><td>([\d.]+)</td>"
                      r"<td>([\d.]+)</td><td></td><td></td></tr>", kpi)
    with (tmp_path / "pwd_intervention_sheet.csv").open(encoding="utf-8") as fh:
        funded = {r["site_id"]: r["v_after_kmh"] for r in csv.DictReader(fh)
                  if r["within_budget"] == "True"}
    assert {sid: v_after for sid, _, v_after in rows} == funded
    assert "fatal + grievous iRAD/eDAR crashes within 250 m" in brief


def test_limitations_disclose_power_model(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    audit.main(["--offline", "--no-validate", "--corridor", NH55, "--budget", "500000",
                "--power-fatal", "4.6", "--output-dir", str(tmp_path)])
    lim = (tmp_path / "limitations_and_validation.md").read_text(encoding="utf-8")
    sec = lim.split("## Speed-to-harm estimate (Power Model)", 1)[1].split("## Pilot KPIs", 1)[0]
    assert "exponents 4.6 (fatal) and 3 (serious)" in sec
    assert "Power Model exponent 2" in sec and "v_after = v_before x sqrt(1 - CMF)" in sec
    assert "inferred, not measured" in sec
    assert "not independent of the CMF" in sec
    assert "not observed crashes" in sec
    assert "before/after V85" in sec
    assert "## Pilot KPIs" in lim and "radar gun before treatment and 30 days after" in lim
