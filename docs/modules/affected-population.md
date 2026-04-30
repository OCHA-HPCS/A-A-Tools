# Affected Population Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `scripts/affected_pop/`
- `scripts/affected_pop_analysis.py`
- Affected-population scenarios
- Methodology DOCX and Excel outputs

## Current Responsibilities

The affected-population module:

1. Loads municipality severity data.
2. Loads IDA housing damage and displacement floors.
3. Parses severity justifications for pillar and satellite indicators.
4. Computes multiple affected-population scenarios.
5. Applies minimum floors from direct housing damage and displacement observations.
6. Exports Excel and DOCX methodology products.

## Current Scenario Model

Defined in `scripts/affected_pop/core.py`.

| Scenario | Purpose |
|---|---|
| Severity - Lower Bound | Conservative estimate based mainly on severity phase |
| Severity - Central | Middle estimate with limited indirect impact |
| Severity - Upper Bound | Recommended higher-inclusion reporting estimate |
| Severity + Damage | Combines severity with IDA and satellite damage signals |
| Worst Case | Planning envelope |

## Current Inputs

| Input | Path |
|---|---|
| Severity CSV | `data/events/sinlaku-fsm/severity/chuuk_severity.csv` |
| IDA summary JSON | `data/events/sinlaku-fsm/needs-assessment/chuuk_ida_summary.json` |
| Satellite indicators | Parsed from severity justification text |

## Future Input Contract

```yaml
affected_population_input:
  event_slug: string
  analysis_unit: string
  population_field: population_2024_est
  severity_dataset: path
  direct_impact_dataset: path|null
  satellite_dataset: path|null
  scenarios: list[string]
```

## Scenario Contract

```yaml
scenario:
  name: string
  description: string
  phase_fractions:
    phase_1: float
    phase_2: float
    phase_3: float
    phase_4: float
    phase_5: float
  use_damage_adjustment: bool
  floors:
    housing_damage: bool
    displacement: bool
  cap_at_population: bool
```

## Output Contract

```yaml
affected_population_result:
  event_slug: string
  scenario_name: string
  total_population: int
  affected_total: int
  assumptions: list[string]
  phase_totals:
    phase: int
    population: int
    affected: int
    effective_fraction: float
  admin_results:
    admin_name: string
    admin_pcode: string
    population: int
    phase: int
    fraction_applied: float
    affected: int
    floor_applied: bool
    floor_type: housing|displacement|null
```

## Current Design Strengths

- Uses scenarios instead of a single number.
- Applies direct-impact floors so observed damage is not undercounted.
- Keeps methodology text close to calculations.
- Exports both analytical workbook and narrative methodology document.

## Current Design Issues

- Paths are hardcoded to Sinlaku/Chuuk.
- Satellite data is parsed from severity justification text instead of structured source fields.
- Scenario definitions are Python constants rather than config.
- The product is not yet integrated into the main event/product registry.

## Refactoring Plan

1. Move scenario definitions into config.
2. Replace justification-text parsing with structured severity/satellite fields.
3. Add event and analysis-unit parameters.
4. Add output metadata listing scenario policy and input paths.
5. Add tests for each scenario and floor rule.
6. Expose through future CLI:

```bash
python -m sa run product sinlaku-fsm affected_population
```

## Acceptance Criteria

- Sinlaku current scenarios reproduce.
- A new event can provide severity and direct-impact data without Python edits.
- Excel and DOCX outputs list assumptions and input sources.
- Scenario definitions are versioned.

