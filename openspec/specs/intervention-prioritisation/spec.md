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
