# audit-reproducibility Specification

## Purpose
Lets judges, PWD reviewers, and teammates reproduce any published audit exactly, and stops the headline results from silently drifting as the code changes.

## Requirements

### Requirement: Run manifest
Each corridor run SHALL write `run_manifest.json` to the output directory. It SHALL contain the tool version, the effective parameter values (e, f, scenario, budget, upstream speeds, max_grade, power-model exponents `power_fatal` and `power_serious`), the speed-derivation basis (CMF-to-speed exponent 2 and each package's CMF low/mid/high with its `speed_source`), the SHA-256 of every input cache file, and summary counts (flagged points, sites, high-risk sites, total cost, the selected plan's open-road mean expected fatal and serious crash reduction, and `plan_junction_review_sites_funded`).

#### Scenario: Manifest reflects inputs
- **WHEN** `python audit.py --offline --corridor rural_sh_nayagarh --budget 500000` completes
- **THEN** `output/run_manifest.json` SHALL list budget 500000, the hash of `data/corridor_rural_sh.json`, and a site count equal to the rows in `pwd_intervention_sheet.csv`

#### Scenario: Manifest records power-model settings
- **WHEN** a run uses `--power-fatal 4.6`
- **THEN** `run_manifest.json` SHALL record `power_fatal` 4.6, `power_serious` 3, the derivation exponent 2 with every package's CMF range and `speed_source`, and the plan-level mean expected fatal reduction printed by the CLI

### Requirement: Golden results regression
The test suite SHALL assert the offline site count, dry/wet high-risk counts, total indicative budget, the selected plan's open-road mean expected fatal and serious crash reduction (default exponents), and `plan_junction_review_sites_funded` for every corridor preset. Any intended change to these values SHALL require updating the golden file and the README Key results table in the same change. Adding new golden fields SHALL NOT change the value of any existing golden field.

#### Scenario: Unintended drift
- **WHEN** a code change alters the SH-65 site count from the golden value
- **THEN** `pytest` SHALL fail and name the corridor and the field that differs

#### Scenario: Existing golden values preserved when fields are added
- **WHEN** the golden file is regenerated to add the expected-reduction fields
- **THEN** every field present before the change SHALL keep its previous value
