# Severity, Quality, And Deduplication Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `scripts/ida/severity.py`
- `scripts/ida_maila/severity.py`
- `scripts/ida/dedup.py`
- `scripts/ida_maila/dedup.py`
- `scripts/ida_maila/quality.py`
- `apply_quality_flags()` in `scripts/ida/core.py`
- Severity CSV outputs
- Confidence tiers and source merge rules

## Current Responsibilities

The current severity/quality/dedup layer:

- Scores sector/pillar impacts.
- Computes weighted severity phases.
- Applies confidence tiers.
- Flags data quality issues.
- Detects duplicate or suspect records.
- Merges baseline, IDA-derived, and satellite-derived severity.
- Writes updated severity CSVs.
- Supplies workbook and report modules with severity and confidence data.

## Current Sinlaku Severity Model

Module: `scripts/ida/severity.py`

Current scoring functions:

- `_housing_score()`
- `_displacement_score()`
- `_water_score()`
- `_food_score()`
- `_health_score()`
- `_mortality_score()`
- `compute_severity()`
- `compute_satellite_severity()`
- `merge_severity()`
- `write_severity_csv()`

Current pillars:

| Pillar | Approximate role |
|---|---|
| Housing | Damage/destruction and habitability |
| Displacement | Displaced population and households |
| WASH | Water safety/access and sanitation stress |
| Food Security | Food duration, agriculture, coping |
| Health | Health access, illness, injury |
| Mortality | Deaths and missing persons |

Current merge concept:

```text
IDA-derived severity
  + satellite-derived severity
  + SDR/baseline severity
  -> merged severity with source type
```

## Current Maila Severity Model

Module: `scripts/ida_maila/severity.py`

Current scoring functions:

- `_housing_score()`
- `_services_access_score()`
- `_food_security_score()`
- `_health_score()`
- `_infrastructure_score()`
- `_mortality_score()`
- `compute_severity()`

Current pillars:

| Pillar | Approximate role |
|---|---|
| Housing | Damage/destruction |
| Services Access | Health, education, water, food, markets, transport, sanitation |
| Food Security | Gardens, livestock, food access |
| Health | Illness, injury, facility function |
| Infrastructure | Roads, wharf, bridges, water infrastructure |
| Mortality | Dead and missing |

## Current Quality Flags

Sinlaku quality flags are partly in `ida/core.py`; Maila quality flags are in `ida_maila/quality.py`.

Quality categories should be standardized:

| Category | Example flags | Intended behavior |
|---|---|---|
| Geography | `PCODE_MISMATCH`, `PCODE_FUZZY`, `GPS_MISSING`, `GPS_BOGUS` | Warn or block aggregation depending severity |
| Completeness | `NO_DATE`, `MISSING_CORE_TOTALS` | Warn; show in workbook metadata |
| Plausibility | `DEAD_GT_POP`, `DISP_GT_POP`, `HIGH_POP_RATIO` | Error/warning; keep visible |
| Duplication | `DUPLICATE`, `LIKELY_DUPLICATE`, `TEMPORAL_CLUSTER` | Exclude confirmed duplicate from aggregation |
| Coverage | `LOW_SAMPLE_SIZE` | Confidence indicator, not an error |
| Consistency | `GENDER_SUM_MISMATCH`, `HOUSES_GT_3xHH` | Warning/info |

## Current Deduplication

Sinlaku deduplication includes:

- GPS proximity.
- Assessment date.
- Village token similarity.
- Numeric field similarity.
- Reporter identity.
- Temporal clusters.
- Cross-municipality GPS matches.

Maila deduplication includes:

- GPS proximity.
- Date.
- Village similarity.
- Numeric field similarity.

Future dedup should be shared and configurable.

## Future Severity Policy Contract

Severity policies should be files, not hardcoded logic.

```yaml
name: tropical_cyclone_rapid_assessment
version: 1
phase_scale:
  1: Minimal impact / adequate conditions
  2: Low impact
  3: Moderate impact
  4: High impact
  5: Extreme impact / critical conditions

pillars:
  housing:
    weight: 0.25
    indicators:
      damaged_houses_pct:
        thresholds:
          - {gte: 75, score: 5}
          - {gte: 50, score: 4}
          - {gte: 25, score: 3}
          - {gte: 10, score: 2}
          - {gte: 0, score: 1}
  displacement:
    weight: 0.20
  wash:
    weight: 0.20
  food_security:
    weight: 0.15
  health:
    weight: 0.10
  mortality:
    weight: 0.10

confidence:
  high:
    min_records: 2
    min_population: 100
  indicative:
    min_records: 1
    min_population: 50
  low:
    default: true
```

## Severity Output Contract

Every severity row should contain:

```yaml
event_slug: string
admin_level: string
admin_name: string
admin_pcode: string
phase: int
phase_label: string
weighted_score: float
confidence: high|indicative|low|unknown
source_type: baseline|assessment|satellite|merged|manual
source_refs: list[string]
policy_name: string
policy_version: string
pillar_scores:
  housing: int|null
  displacement: int|null
  wash: int|null
  food_security: int|null
  health: int|null
  mortality: int|null
justification: string
date_assigned: date
```

## Severity Merge Contract

Future merge should be explicit:

```yaml
merge_order:
  - manual_override
  - assessment_high_confidence
  - satellite_strong_signal
  - assessment_indicative
  - baseline_sdr
  - default_no_data

rules:
  max_phase_without_mortality_signal: 4
  require_explanation_for_phase_5: true
  keep_all_source_scores: true
```

## Refactoring Plan

1. Move policy loading into shared `severity/policy.py`.
2. Move generic phase calculation into `severity/scoring.py`.
3. Implement separate adapters for Sinlaku and Maila indicator extraction.
4. Move quality flags into `assessment/quality.py`.
5. Move dedup logic into `assessment/dedup.py`.
6. Add policy validation tests.
7. Add golden tests for Sinlaku and Maila severity outputs.

## Acceptance Criteria

- Current severity outputs can be reproduced.
- Policy files can be validated without running the full pipeline.
- Every phase has pillar scores and confidence.
- Phase merge decisions are visible in workbook/report outputs.
- Dedup settings are configurable per assessment form or event.

