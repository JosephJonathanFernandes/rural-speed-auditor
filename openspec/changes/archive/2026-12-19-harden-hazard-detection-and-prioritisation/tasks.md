## 1. Safety baseline

- [x] 1.1 Add `tests/golden_results.json` and `tests/test_golden.py` capturing current offline counts/costs for all 3 corridors; verify `pytest` passes on the unchanged code
- [x] 1.2 Refactor `audit_way`/`audit_corridor`: remove the dead settlement loop and the unused per-way elevation closure, compute SSD once per hazard, fix the misplaced docstring, use a grid index for nearest settlement; verify the golden test still passes unchanged

## 2. Hazard detection

- [x] 2.1 Add grade median + clamp (`max_grade`, default 0.12) in `src/elevation.py` and a `--max-grade` CLI flag; verify with unit tests for the −67.66% and −5% scenarios
- [x] 2.2 Add reverse-direction approach grade for non-oneway ways and the `approach_direction` field; verify with synthetic two-way vs one-way tests from the spec
- [x] 2.3 Report clamped-point counts in `limitations_and_validation.md`; verify the NH-26 report shows a non-zero count

## 3. Prioritisation

- [x] 3.1 Replace `apply_budget` with the two-pass 0/1 knapsack DP; verify the greedy-trap and junction-deferral tests
- [x] 3.2 Add `src/crash_history.py` (CSV loader, skip-count, 250 m counting) and the `--crash-csv` flag; verify with fatal-crash and malformed-row tests
- [x] 3.3 Add `crash_count_250m`/`crash_uplift` to the CSV/JSON sheet, PWD brief and map popups; verify the columns appear in an offline run with a fixture CSV

## 4. Reproducibility & docs

- [x] 4.1 Write `run_manifest.json` per corridor; verify the hashes match `shasum -a 256 data/*.json`
- [x] 4.2 Add a Python 3.10/3.12 matrix to CI; verify both jobs pass
- [x] 4.3 Regenerate outputs, update the golden file and the README Key results/Limitations sections; verify `python audit.py --offline --corridor all --budget 500000` matches the README
