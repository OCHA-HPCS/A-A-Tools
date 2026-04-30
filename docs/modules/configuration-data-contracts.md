# Configuration And Data Contracts Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `config/events.json`
- `config/ida_severity_policy.json`
- Future event schemas
- Future form mappings
- Future product profiles
- Data path conventions
- Output contracts

## Current Config Files

| File | Current role |
|---|---|
| `config/events.json` | Central registry for Sinlaku and Maila metadata, source IDs, boundary paths, data files, and output dirs |
| `config/ida_severity_policy.json` | Severity/dedup policy used by IDA modules when present |

## Current Event Config Strengths

- Event slugs are useful stable keys.
- ReliefWeb and GDACS IDs are stored centrally.
- Boundary and data-file paths are partially centralized.
- Output directories are declared per event.

## Current Event Config Gaps

- No enforced schema file currently exists in `config/`.
- `type` is cyclone-oriented (`TC`) instead of a generic `hazard_type`.
- Assessment form mappings are not declared.
- Products to run are not declared.
- Analysis units are implicit in code.
- Source priority and source index are not declared.
- Some active paths in code do not fully use `events.json`.

## Future Event Schema

```yaml
event:
  slug: string
  name: string
  hazard_type: tropical_cyclone|flood|earthquake|volcano|drought|epidemic|conflict|landslide|other
  glide: string|null
  date_start: date|null
  date_end: date|null
  status: monitoring|active|closed|archive
  primary_country: string
  affected_countries: list[string]

  external_ids:
    reliefweb_disaster_id: string|null
    gdacs_event_id: string|null
    gdacs_episode_id: string|null
    other: object

  analysis_units:
    - id: string
      admin_level: string
      boundary_ref: string
      name_field: string
      pcode_field: string

  assessments:
    - id: string
      source_type: kobo|odk|csv|xlsx|manual
      form_mapping: path
      raw_dir: path
      analysis_unit: string

  severity:
    baseline: path|null
    policy: path

  sources:
    source_index: path
    source_dirs: list[path]

  products:
    workbook: object
    gis_export: object
    maps: object
    affected_population: object
    analytical_report: object
    situation_analysis: object
```

## Path Conventions

Future canonical paths:

```text
data/events/{slug}/assessments/{assessment-id}/raw/
data/events/{slug}/assessments/{assessment-id}/processed/
data/events/{slug}/sources/
data/events/{slug}/severity/
data/events/{slug}/satellite/
data/events/{slug}/track/
output/{slug}/workbooks/
output/{slug}/gis/
output/{slug}/maps/
output/{slug}/charts/
output/{slug}/reports/
output/{slug}/text/
output/{slug}/archive/
```

Compatibility notes:

- Existing `need-assessment` and `needs-assessment` paths should remain readable.
- Existing `data/SDR` and `data/sdr` paths should remain readable until migrated.
- New events should use the future canonical paths.

## Product Profile Contract

```yaml
product_profile:
  id: sinlaku_chuuk_ida_workbook
  product_type: workbook
  event_slug: sinlaku-fsm
  assessment_id: iom_ida
  enabled_sheets:
    - dashboard
    - all_data
    - quality
    - severity
    - gis
  output_dir: output/sinlaku-fsm/workbooks
```

## Validation Rules

Config validation should check:

- Event slug matches folder naming.
- Required paths exist or are creatable.
- Boundary files exist and expose required fields.
- Form mapping files exist.
- Severity policy file exists.
- Product output directories are writable.
- No new event uses deprecated path names.

## Refactoring Plan

1. Add `config/events-schema.json`.
2. Add a validation script or CLI command.
3. Add form mapping schemas.
4. Add product profile schema.
5. Add source-index schema.
6. Update docs and tests to enforce path conventions.

## Acceptance Criteria

- `events.json` can be validated before running any product.
- New events can be scaffolded from schema.
- Existing Sinlaku and Maila paths remain compatible.
- Product runners consume config rather than hardcoded paths.

