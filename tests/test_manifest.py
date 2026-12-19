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
