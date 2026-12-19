# audit-reproducibility Specification

## Purpose
Lets judges, PWD reviewers, and teammates reproduce any published audit exactly, and stops the headline results from silently drifting as the code changes.

## Requirements

### Requirement: Run manifest
Each corridor run SHALL write `run_manifest.json` to the output directory. It SHALL contain the tool version, the effective parameter values (e, f, scenario, budget, upstream speeds, max_grade), the SHA-256 of every input cache file, and summary counts (flagged points, sites, high-risk sites, total cost).

#### Scenario: Manifest reflects inputs
- **WHEN** `python audit.py --offline --corridor rural_sh_nayagarh --budget 500000` completes
- **THEN** `output/run_manifest.json` SHALL list budget 500000, the hash of `data/corridor_rural_sh.json`, and a site count equal to the rows in `pwd_intervention_sheet.csv`

### Requirement: Golden results regression
The test suite SHALL assert the offline site count, dry/wet high-risk counts, and total indicative budget for every corridor preset. Any intended change to these values SHALL require updating the golden file and the README Key results table in the same change.

#### Scenario: Unintended drift
- **WHEN** a code change alters the SH-65 site count from the golden value
- **THEN** `pytest` SHALL fail and name the corridor and the field that differs
