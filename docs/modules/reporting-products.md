# Reporting Products Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `scripts/generate_report.py`
- `scripts/generate_report_maila.py`
- `scripts/report/`
- `scripts/report_maila/`
- Chart generation
- DOCX/PDF export
- Analytical report product contracts

## Current Responsibilities

The reporting modules:

1. Load event configuration.
2. Load assessment, severity, satellite, and SDR context.
3. Aggregate data by geography.
4. Run sectoral analysis.
5. Generate charts.
6. Compose DOCX reports.
7. Optionally export PDF.
8. Optionally copy reports to SharePoint.

## Current Sinlaku Report Pipeline

Entry point: `scripts/generate_report.py`

Package: `scripts/report/`

Current flow:

```text
load_event_config()
  -> load_severity()
  -> load_ida_data()
  -> load_satellite_data()
  -> load_sdr_context()
  -> aggregate_ida_by_municipality()
  -> run geographic analyses
  -> run sectoral analyses
  -> run questionnaire analyses
  -> generate charts
  -> build_report()
  -> optional export_pdf()
```

Key modules:

| Module | Current responsibility | Future target |
|---|---|---|
| `report/core.py` | Context loading, constants, severity/IDA/satellite/SDR loading, aggregation | Split into report context and shared loaders |
| `report/analysis_geographic.py` | Region, subgroup, island-type, municipality, triangulation analysis | Shared geographic analysis with configurable groupings |
| `report/analysis_sectoral.py` | Housing, displacement, WASH, food, health, mortality, pillar heatmap | Shared sector analysis |
| `report/analysis_questionnaire.py` | Q1-Q12 questionnaire analysis | Generate from form mapping or assessment profile |
| `report/charts.py` | Matplotlib chart generation | Shared chart product library |
| `report/export_report.py` | DOCX composition and PDF export | Shared report renderer |

## Current Maila Report Pipeline

Entry point: `scripts/generate_report_maila.py`

Package: `scripts/report_maila/`

Current flow:

```text
load_event_config()
  -> load_ida_data()
  -> load_sdr_context()
  -> build_collection_summary()
  -> build_severity_rows()
  -> aggregate_ida_by_ward()
  -> run geographic analyses
  -> run sectoral analyses
  -> generate charts
  -> build_report()
  -> optional export_pdf()
  -> export severity CSV
  -> optional SharePoint copy
```

Key modules:

| Module | Current responsibility | Future target |
|---|---|---|
| `report_maila/core.py` | Context loading, IDA loading, severity rows, collection summary, aggregation | Merge with report context plus Maila adapter |
| `report_maila/analysis_geographic.py` | Province/constituency/ward analysis | Shared geographic analysis |
| `report_maila/analysis_sectoral.py` | Housing, services, food, health, infrastructure, mortality | Shared sector analysis |
| `report_maila/charts.py` | Maila chart rendering | Shared chart library |
| `report_maila/export_report.py` | DOCX/PDF report builder | Shared report renderer with profile |

## Report Product Contract

Every analytical report run should declare:

```yaml
report:
  event_slug: string
  product_type: analytical_report
  report_profile: sinlaku_chuuk|maila_solomon|generic
  run_timestamp: datetime
  output_docx: path
  output_pdf: path|null
  source_inputs:
    event_config: path
    severity: path
    assessment: path
    satellite: list[path]
    sdr: list[path]
  chart_outputs: list[path]
  limitations: list[string]
```

## Standard Report Sections

Future report profiles should choose from these sections:

1. Cover page and metadata
2. Data collection summary
3. Event context and source-document summary
4. Severity overview
5. Geographic analysis
6. Sectoral analysis
7. Satellite and source triangulation
8. Questionnaire analysis
9. Administrative severity tables
10. Methodology
11. Data limitations
12. Annexes

## Chart Contract

Every chart function should:

- Accept structured analysis data, not raw records.
- Save to a known chart output directory.
- Return the image path or `None`.
- Use consistent colors for severity phases.
- Include clear title and source/caption metadata where feasible.
- Avoid recomputing business logic already handled by analysis modules.

Chart output path convention:

```text
output/{event-slug}/report_charts/{chart_key}.png
```

## Analysis Object Contract

Analysis functions should return:

```yaml
analysis:
  table: list[object]
  summary: object
  chart_data: object
  narrative: list[string]
  limitations: list[string]
```

This allows the same analysis to feed DOCX, dashboards, APIs, and tests.

## Refactoring Plan

1. Define report profiles:
   - `sinlaku_chuuk_ida_satellite`
   - `maila_solomon_ida`
   - `generic_disaster_assessment`
2. Extract shared chart helpers from `report/charts.py` and `report_maila/charts.py`.
3. Extract shared DOCX style helpers from both `export_report.py` files.
4. Move event-specific text and section ordering into profile config.
5. Keep existing entry scripts as wrappers.
6. Add report smoke tests:
   - Builds DOCX.
   - Expected sections exist.
   - Expected charts exist.
   - No missing image references.

## Risks

- DOCX layout is sensitive to python-docx styling changes.
- Operational partners may expect current report filenames.
- Some chart functions still combine analysis and rendering.
- Source-document loading currently uses path assumptions that differ from earlier docs.

## Acceptance Criteria

- Sinlaku and Maila reports still generate.
- Shared report renderer can build both profiles.
- Chart generation is profile-driven.
- Report metadata lists input files and limitations.
- PDF export remains optional and gracefully skipped if converter is unavailable.

