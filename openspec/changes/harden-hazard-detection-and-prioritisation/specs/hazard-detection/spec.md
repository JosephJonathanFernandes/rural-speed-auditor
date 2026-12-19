## Purpose

Turns highway centreline geometry and elevation samples into flagged speed-transition hazards (curves, village entries, downhill approaches, night visibility) using IRC:73-1980 physics.

## ADDED Requirements

### Requirement: Direction-aware approach grade
For ways not tagged `oneway=yes`, the system SHALL compute the approach grade over the 100 m before each profile point in both travel directions. It SHALL use the more adverse (most downhill) grade for the downhill-curve flag and for grade-adjusted SSD. For `oneway=yes` ways it SHALL use only the digitised direction.

#### Scenario: Downhill only in reverse direction on a two-way road
- **WHEN** a two-way way rises at +6% in its digitised direction into a curve with ΔV ≥ 20 km/h
- **THEN** the hazard SHALL be flagged `downhill_curve_flag = true` with `approach_direction = "reverse"` and an approach grade of −6%

#### Scenario: One-way carriageway ignores reverse grade
- **WHEN** a `oneway=yes` way rises at +6% in its digitised direction into the same curve
- **THEN** `downhill_curve_flag` SHALL be false

### Requirement: Grade quality control
The system SHALL clamp DEM-derived grades to ±`max_grade` (default 12%, configurable) before using them in SSD, flags, or scoring. It SHALL mark each affected hazard with `grade_clamped = true`. The limitations report SHALL state how many profile points were clamped.

#### Scenario: SRTM cliff spill
- **WHEN** the raw grade at a point is −67.66%
- **THEN** the grade used in SSD and the downhill flag SHALL be −12%, `grade_clamped` SHALL be true, and the limitations report SHALL count the point

#### Scenario: Plausible grade untouched
- **WHEN** the raw grade is −5%
- **THEN** the grade SHALL be used unchanged and `grade_clamped` SHALL be false

### Requirement: Behaviour-preserving refactor
Internal refactoring of the detection pipeline SHALL NOT change any flagged point, radius, V_safe, or ΔV for inputs where neither the two-way-grade nor the grade-clamp requirement applies.

#### Scenario: Flat corridor regression
- **WHEN** the NH-55 corridor (all `oneway=yes`) is audited offline with `--max-grade 100`
- **THEN** the hazard list SHALL match the pre-change output exactly
