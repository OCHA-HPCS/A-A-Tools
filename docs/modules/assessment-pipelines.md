# Assessment Pipelines Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `scripts/analyze_ida.py`
- `scripts/analyze_ida_maila.py`
- `scripts/ida/`
- `scripts/ida_maila/`
- KoBo/ODK assessment ingestion
- Excel workbook generation from assessment data
- GIS/PowerBI assessment exports

## Current Responsibilities

The assessment pipelines do all of the following:

1. Locate or download the latest raw assessment export.
2. Load CSV rows into canonical record dictionaries.
3. Filter records to the relevant event and affected locations.
4. Normalize geography and admin unit names.
5. Match P-codes.
6. Apply quality flags.
7. Detect duplicates and GPS issues.
8. Aggregate records by municipality, ward, province, or other analysis unit.
9. Compute or call severity scoring.
10. Generate multi-sheet Excel workbooks.
11. Generate GIS/PowerBI flat exports.
12. Archive previous outputs.

## Current Sinlaku Pipeline

Entry point: `scripts/analyze_ida.py`

Package: `scripts/ida/`

Current flow:

```text
load_ida()
  -> match_pc()
  -> apply_quality_flags()
  -> detect_duplicates()
  -> flag_gps_issues()
  -> detect_temporal_clusters()
  -> detect_cross_municipality_gps()
  -> aggregate municipality totals
  -> compute_severity()
  -> load satellite layers
  -> merge_severity()
  -> write workbook sheets
  -> write GIS export
  -> archive previous outputs
```

Key modules:

| Module | Current responsibility | Problem to solve |
|---|---|---|
| `ida/core.py` | Paths, constants, fixed column map, styles, loading, P-code matching, basic quality flags | Too many responsibilities; hardcoded Sinlaku paths and fixed column indexes |
| `ida/dedup.py` | Duplicate detection, GPS checks, temporal clusters, cross-municipality GPS | Good candidate for shared assessment service |
| `ida/severity.py` | Severity scoring, satellite severity, merge, CSV writing | Should become policy-driven shared severity module |
| `ida/satellite.py` | Copernicus/WFP/Vantor load, spatial join, aggregation, comparison | Should move to source ingestion plus analysis layer |
| `ida/sheet_*.py` | Workbook sheets and GIS export | Should become workbook product sheets driven by assessment profile |

Current outputs:

- `data/events/sinlaku-fsm/needs-assessment/IDA_Analysis_Chuuk_State_<timestamp>.xlsx`
- `data/events/sinlaku-fsm/needs-assessment/IDA_GIS_Export_Chuuk_State_<timestamp>.xlsx`
- `data/events/sinlaku-fsm/severity/severity_Chuuk_State_<timestamp>.csv`
- Archived previous outputs in `archive/`

## Current Maila Pipeline

Entry point: `scripts/analyze_ida_maila.py`

Package: `scripts/ida_maila/`

Current flow:

```text
optional download_latest()
  -> _find_latest_csv()
  -> remap_columns()
  -> load_ida()
  -> translate household/community records
  -> apply_quality_flags()
  -> detect_duplicates()
  -> aggregate_by_ward()
  -> compute_totals()
  -> compute_severity()
  -> write workbook sheets
  -> write GIS export
  -> write per-province workbooks
  -> record_run()
  -> archive previous outputs
  -> optional SharePoint copy
```

Key modules:

| Module | Current responsibility | Problem to solve |
|---|---|---|
| `ida_maila/core.py` | Latest CSV detection, dynamic column remap, P-codes, loading, aggregation, styles | Good basis for generic form mapping, but too large |
| `ida_maila/quality.py` | Quality flags | Should merge with shared quality engine |
| `ida_maila/dedup.py` | Duplicate scoring | Should merge with shared dedup engine |
| `ida_maila/severity.py` | Ward-level severity | Should move to shared severity policy |
| `ida_maila/tracking.py` | Run history and deltas | Should become product/run metadata |
| `ida_maila/sheet_*.py` | Workbook sheets, dashboards, GIS | Should become workbook product sheets |

Current outputs:

- `data/events/maila-slb/need-assessment/IDA-Analysis-Solomon-<timestamp>.xlsx`
- `data/events/maila-slb/need-assessment/IDA-GIS-Export-Solomon-<timestamp>.xlsx`
- `data/events/maila-slb/need-assessment/IDA-Analysis-{Province}-<timestamp>.xlsx`
- `data/events/maila-slb/need-assessment/ida_tracking.json`

## Assessment Data Contract

Future assessment records should use canonical field groups:

```yaml
record:
  event_slug: string
  source_form: string
  record_id: string
  submission_time: datetime
  assessment_date: date
  assessment_type: community|household|key_informant|facility|unknown

geography:
  adm0_name: string
  adm0_pcode: string
  adm1_name: string
  adm1_pcode: string
  adm2_name: string
  adm2_pcode: string
  adm3_name: string
  adm3_pcode: string
  village: string
  latitude: float|null
  longitude: float|null

demographics:
  population_total: int|null
  households_total: int|null
  female_total: int|null
  male_total: int|null
  age_sex_breakdown: object

impact:
  dead: int|null
  injured: int|null
  missing: int|null
  sick: int|null
  displaced_population: int|null
  displaced_households: int|null

shelter:
  houses_total: int|null
  houses_ok: int|null
  houses_minor: int|null
  houses_moderate: int|null
  houses_major: int|null
  houses_significant: int|null
  houses_destroyed: int|null

sectors:
  wash: object
  food_security: object
  health: object
  education: object
  protection: object
  infrastructure: object
  livelihoods: object
  access: object
  communications: object

quality:
  flags: list[string]
  confidence: high|indicative|low|unknown
  duplicate_status: kept|dropped|possible|not_checked
```

## Form Mapping Contract

Future form mappings should be external files rather than hardcoded dictionaries.

```yaml
name: iom_ida_maila
version: 2026-04
format: csv
delimiter: ";"
header_strategy: contains
filters:
  - canonical: event.is_affected
    op: equals
    value: "Yes"
fields:
  adm1_name:
    header_contains: "Province"
    canonical: geography.adm1_name
  total_population:
    header_contains: "total population"
    canonical: demographics.population_total
    type: int
  houses_destroyed:
    header_contains: "Completely Destroyed"
    canonical: shelter.houses_destroyed
    type: int
```

## Workbook Product Contract

Every assessment workbook should declare:

- Event slug and event name.
- Form mapping name and version.
- Raw source file path and download timestamp.
- Analysis run timestamp.
- Assessment period.
- Record counts before/after filters.
- Duplicate counts.
- Quality flag counts.
- Admin coverage.
- Severity policy name/version if severity is included.

Minimum sheets:

1. Dashboard
2. All Data
3. Geography Coverage
4. Data Quality
5. Severity
6. Metadata
7. GIS Export or pointer to standalone GIS file

Optional sheets:

- Sector sheets by configured sectors.
- Questionnaire section sheets.
- Satellite comparison sheets.
- Province/region dashboards.
- Field definitions.

## Refactoring Plan

### Step 1 - Freeze Contracts

- Write golden-output notes for Sinlaku and Maila workbooks.
- Document expected sheet names and major columns.
- Add smoke tests that assert workbook creation and expected sheet names.

### Step 2 - Extract Common Helpers

Create:

- `assessment/types.py`
- `assessment/form_mapping.py`
- `assessment/loaders.py`
- `assessment/quality.py`
- `assessment/dedup.py`
- `assessment/aggregate.py`

Do not move sheet modules yet.

### Step 3 - Externalize Form Mapping

- Convert Maila dynamic header map into `config/forms/maila_ida.yaml`.
- Convert Sinlaku fixed column map into `config/forms/sinlaku_ida.yaml`.
- Keep old constants as compatibility until tests pass.

### Step 4 - Productize Workbook Generation

- Introduce workbook profiles:
  - `sinlaku_chuuk_ida`
  - `maila_solomon_ida`
  - `generic_rapid_assessment`
- Reuse existing sheet modules behind profiles.

### Step 5 - Replace Entry Scripts With Wrappers

Keep:

```bash
python scripts/analyze_ida.py
python scripts/analyze_ida_maila.py
```

But internally route to:

```bash
python -m sa run assessment sinlaku-fsm iom_ida
python -m sa run assessment maila-slb iom_ida
```

## Risks

- Workbook users may depend on sheet names and column order.
- Some formulas or charts may rely on exact ranges.
- Hardcoded path migration can break active operational workflows.
- Dynamic form mapping may reveal hidden assumptions in fixed-index Sinlaku code.

## Acceptance Criteria

- Existing Sinlaku and Maila pipelines still run.
- Workbook sheet names remain stable unless documented.
- GIS exports retain current columns or provide a migration map.
- Form mappings can be validated before running analysis.
- New assessment forms can be added without editing Python loader code.

