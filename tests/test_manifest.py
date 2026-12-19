"""run_manifest.json provenance: parameters, input SHA-256s, counts match the sheet."""
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import audit  # noqa: E402


def test_manifest_reflects_inputs(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)  # preset cache paths are repo-relative
    rc = audit.main(["--offline", "--corridor", "rural_sh_nayagarh", "--budget", "500000",
                     "--output-dir", str(tmp_path)])
    assert rc == 0
    m = json.loads((tmp_path / "run_manifest.json").read_text(encoding="utf-8"))
    assert m["parameters"]["budget_inr"] == 500000
    assert m["parameters"]["max_grade"] == 0.12
    assert m["parameters"]["crash_csv"] is None
    by_role = {i["role"]: i for i in m["inputs"]}
    cache = ROOT / "data" / "corridor_rural_sh.json"
    assert by_role["corridor_cache"]["sha256"] == hashlib.sha256(cache.read_bytes()).hexdigest()
    for item in m["inputs"]:
        assert item["sha256"] == hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest()
    assert "crash_history" not in by_role
    with (tmp_path / "pwd_intervention_sheet.csv").open(encoding="utf-8") as fh:
        n_rows = sum(1 for _ in csv.DictReader(fh))
    assert m["counts"]["audit_sites"] == n_rows


def test_manifest_is_deterministic(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    argv = ["--offline", "--corridor", "ghat_nh26_koraput", "--no-validate"]
    audit.main(argv + ["--output-dir", str(tmp_path / "a")])
    audit.main(argv + ["--output-dir", str(tmp_path / "b")])
    a = (tmp_path / "a" / "run_manifest.json").read_bytes()
    b = (tmp_path / "b" / "run_manifest.json").read_bytes()
    assert a == b


def test_manifest_records_power_model(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    audit.main(["--offline", "--no-validate", "--corridor", "nh55_dhenkanal_angul",
                "--budget", "500000", "--power-fatal", "4.6", "--output-dir", str(tmp_path)])
    m = json.loads((tmp_path / "run_manifest.json").read_text(encoding="utf-8"))
    p = m["parameters"]
    assert p["power_fatal"] == 4.6 and p["power_serious"] == 3.0
    assert p["cmf_to_speed_exponent"] == 2.0
    assert set(p["speed_derivation"]) == {"High", "Medium", "Village Entry Transition"}
    high = p["speed_derivation"]["High"]
    assert (high["cmf_reduction_pct_low"], high["cmf_reduction_pct_mid"],
            high["cmf_reduction_pct_high"]) == (16, 20.5, 25)
    assert high["speed_source"].startswith("Derived from FHWA CMF Clearinghouse")
    c = m["counts"]
    assert c["plan_junction_review_sites_funded"] == 1
    assert c["plan_open_road_sites_funded"] == 4
    with (tmp_path / "pwd_intervention_sheet.csv").open(encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh)
                if r["within_budget"] == "True" and r["needs_junction_review"] == "False"]
    mean = round(sum(float(r["expected_fatal_reduction_pct"]) for r in rows) / len(rows), 1)
    assert c["plan_mean_expected_fatal_reduction_pct"] == mean
    assert c["plan_mean_expected_serious_reduction_pct"] is not None


def test_manifest_plan_fields_null_without_budget(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    audit.main(["--offline", "--no-validate", "--corridor", "ghat_nh26_koraput",
                "--output-dir", str(tmp_path)])
    c = json.loads((tmp_path / "run_manifest.json").read_text(encoding="utf-8"))["counts"]
    assert c["plan_mean_expected_fatal_reduction_pct"] is None
    assert c["plan_junction_review_sites_funded"] is None
