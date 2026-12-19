# intervention-prioritisation Specification

## Purpose
Ranks clustered audit sites by transparent risk and selects a costed countermeasure plan within a district budget, optionally informed by recorded crash history.

## Requirements

### Requirement: Optimal budget selection
When `--budget` is given, the system SHALL select the set of sites that maximises the summed expected risk reduction (risk score × CMF mid-point) without exceeding the budget. It SHALL prefer open-road sites: junction-review sites may use only budget left after the best open-road selection. Each site SHALL be tagged `within_budget`.

#### Scenario: Greedy trap avoided
- **WHEN** the budget is ₹1,00,000 and the sites are A (₹60,000, reduction 10), B (₹50,000, reduction 8) and C (₹50,000, reduction 8)
- **THEN** B and C SHALL be selected (total 16), not A alone (10)

#### Scenario: Junction-review sites deferred
- **WHEN** a junction-review site has a higher reduction per lakh than every open-road site
- **THEN** it SHALL be selected only from budget left after open-road selection

### Requirement: Optional crash-history weighting
When a crash CSV with `lat, lon, year, severity` columns is supplied, the system SHALL count fatal and grievous crashes within 250 m of each site. It SHALL add an uplift of 5 points per crash, capped at 20, to the risk score (total still capped at 100). It SHALL output `crash_count_250m` and `crash_uplift`. Without a crash CSV, scores SHALL be unchanged and the brief SHALL state that crash history was not used.

#### Scenario: Site with recorded fatalities
- **WHEN** two fatal crashes lie 120 m and 200 m from a site with modelled risk 62
- **THEN** `crash_count_250m` SHALL be 2, `crash_uplift` SHALL be 10, and `risk_score` SHALL be 72

#### Scenario: Malformed crash rows
- **WHEN** a crash CSV row has a non-numeric latitude
- **THEN** the row SHALL be skipped, the run SHALL continue, and the skip count SHALL appear in the limitations report

### Requirement: Expected fatal and serious crash reduction
For every audit site the system SHALL estimate the speed-related harm reduction of its countermeasure package using the Power Model: `reduction_fatal = 1 − (v_after / v_before)^p_fatal` and `reduction_serious = 1 − (v_after / v_before)^p_serious`, with `v_before` = the site's `v_upstream_kmh` and `v_after = max(0, v_before − speed_reduction_kmh)`.

The speed reduction SHALL be derived from the package's existing CMF range, treating the CMF as an all-injury crash reduction under the Power Model with exponent 2: `speed_reduction_kmh = v_before × (1 − sqrt(1 − CMF))`, computed per site for CMF low, mid and high. Consequently `reduction_fatal = 1 − (1 − CMF)^(p_fatal/2)` and `reduction_serious = 1 − (1 − CMF)^(p_serious/2)`.

`speed_source` SHALL read "Derived from <cmf_source> via Nilsson Power Model (exponent 2 for all injury crashes); not an independent speed measurement." The exponents SHALL default to `p_fatal = 4` and `p_serious = 3` and SHALL be configurable per run.

Each site SHALL output `speed_reduction_kmh_low`/`_mid`/`_high`, `v_after_kmh` (mid), `expected_fatal_reduction_pct` and `expected_serious_reduction_pct` (mid), `_low`/`_high` variants computed from CMF low/high, and `speed_source`. Reductions SHALL lie in [0, 100].

#### Scenario: Known power-model values (pure function)
- **WHEN** the power-model function is given `v_before` 70 km/h and a speed reduction of 7 km/h with default exponents
- **THEN** `v_after` SHALL be 63 km/h, the fatal reduction SHALL be 34.4%, and the serious reduction SHALL be 27.1%

#### Scenario: Speed reduction derived from the package CMF
- **WHEN** a High-package site (CMF 16–25%, mid 20.5%) has `v_upstream_kmh` 80, with default exponents
- **THEN** `speed_reduction_kmh_mid` SHALL be 8.67 and `v_after_kmh` 71.3
- **AND** `expected_fatal_reduction_pct` SHALL be 36.8 (low 29.4, high 43.8) and `expected_serious_reduction_pct` 29.1

#### Scenario: Percentages independent of approach speed
- **WHEN** two sites with the same package have `v_upstream_kmh` 80 and 70
- **THEN** their `speed_reduction_kmh_mid` and `v_after_kmh` SHALL differ
- **AND** their `expected_fatal_reduction_pct` and `expected_serious_reduction_pct` SHALL be equal

#### Scenario: No speed change
- **WHEN** the power-model function is given a speed reduction of 0 km/h (equivalently, CMF 0)
- **THEN** `v_after` SHALL equal `v_before` and both reductions SHALL be 0

#### Scenario: Speed reduction larger than approach speed
- **WHEN** the power-model function is given a speed reduction greater than `v_before`
- **THEN** `v_after` SHALL be 0, never negative, and both reductions SHALL be 100

#### Scenario: Exponent sensitivity
- **WHEN** the run uses `--power-fatal 4.6` on a High-package site (CMF mid 20.5%)
- **THEN** `expected_fatal_reduction_pct` SHALL be 41.0, and `expected_serious_reduction_pct` SHALL be unchanged at 29.1

### Requirement: Harm estimate is reported, never ranked
The expected-reduction metric SHALL NOT alter `risk_score`, site order, site IDs, `within_budget` selection or the budget objective. For a given input and budget, every pre-existing output value SHALL be identical whether or not the power-model exponents are changed.

#### Scenario: Ranking unaffected by exponents
- **WHEN** the same corridor is audited with `--power-fatal 4` and again with `--power-fatal 4.6`
- **THEN** site IDs, risk scores, costs and `within_budget` flags SHALL be identical, and only the expected fatal reduction columns SHALL differ

### Requirement: Plan-level fatal-reduction summary
When `--budget` is given, the system SHALL compute `plan_mean_expected_fatal_reduction_pct` and `plan_mean_expected_serious_reduction_pct` as the arithmetic means of the per-site (rounded) values over sites with `within_budget = true` AND `needs_junction_review = false`. It SHALL also report `plan_junction_review_sites_funded`: the count of `within_budget` sites with `needs_junction_review = true`.

Junction-review sites SHALL be excluded from the means, because their hazard may be a mapping artefact.

The CLI summary for each corridor and the PWD brief SHALL state the figure with the budget in Indian digit grouping, e.g. "Selected ₹5,00,000 plan: mean expected fatal-crash reduction 31.7% at 4 open-road sites (+1 junction-review site funded from leftover budget, excluded from the mean)". The parenthetical SHALL be omitted when no junction-review site is funded. When no open-road site is funded, the figure SHALL read "n/a", and the junction-review count SHALL still be reported.

#### Scenario: Budgeted run summary
- **WHEN** `python audit.py --offline --corridor rural_sh_nayagarh --budget 500000` completes
- **THEN** the output SHALL include the plan-level line
- **AND** X SHALL equal the arithmetic mean of `expected_fatal_reduction_pct` over the sheet rows with `within_budget = true` and `needs_junction_review = false`

#### Scenario: Funded junction-review site excluded from the mean
- **WHEN** `python audit.py --offline --corridor nh55_dhenkanal_angul --budget 500000` completes, with all 5 sites within budget and RSH-005 flagged `needs_junction_review`
- **THEN** `plan_mean_expected_fatal_reduction_pct` SHALL be 31.7, the mean over RSH-001–RSH-004 and not the 32.7 that including RSH-005 would give
- **AND** `plan_junction_review_sites_funded` SHALL be 1
- **AND** the CLI line SHALL read "Selected ₹5,00,000 plan: mean expected fatal-crash reduction 31.7% at 4 open-road sites (+1 junction-review site funded from leftover budget, excluded from the mean)"

#### Scenario: Only junction-review sites funded
- **WHEN** every `within_budget` site has `needs_junction_review = true`
- **THEN** both plan means SHALL be "n/a" (null in JSON outputs), and `plan_junction_review_sites_funded` SHALL equal the number of those sites

### Requirement: Model-estimate disclosure and pilot KPIs
The limitations report SHALL state that the expected reductions are model estimates, not observed crashes. They are derived from the package CMF by treating it as an all-injury reduction under the Power Model (exponent 2), so they are not independent of the CMF and assume the treatment works through speed alone, and the resulting speed reductions are inferred, not measured. The limitations report and the PWD brief SHALL each include a "Pilot KPIs" section. The primary KPI SHALL be the 85th-percentile speed at each treated site, measured before and 30 days after treatment (radar gun) and compared with the site's predicted `v_after_kmh`. The long-term KPI SHALL be fatal + grievous iRAD/eDAR crashes within 250 m over 3 years, re-assessed with `--crash-csv`. The brief SHALL list each within-budget site's predicted `v_after_kmh` with blank before/after measurement cells.

#### Scenario: Brief carries the KPI table
- **WHEN** a budgeted run writes `pwd_audit_brief.html`
- **THEN** it SHALL contain a "Pilot KPIs" section listing every within-budget site with its `v_upstream_kmh`, predicted `v_after_kmh`, and empty "measured V85 before" / "measured V85 after 30 days" cells

#### Scenario: Limitations disclosure
- **WHEN** any run writes `limitations_and_validation.md`
- **THEN** it SHALL state the power-model exponents used, the exponent-2 CMF-to-speed derivation, that the speed reductions are inferred rather than measured, and that the reductions are not observed outcomes
