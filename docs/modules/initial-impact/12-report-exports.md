# II-11 Final Report Exports Spec

> Roadmap IDs: II-11.01 to II-11.05  
> Status: not-started  
> Last updated: 11 May 2026

## Scope

Add the final Initial Impact product stage after exposure and map generation. This stage produces three analyst-facing outputs from the same validated report model:

- Markdown narrative report;
- Excel workbook;
- Word report.

The exporter must not create new analysis numbers. It must only package, reconcile, and explain outputs already produced by the Initial Impact pipeline.

## Inputs

Required where available:

- `data/events/{slug}/identity/event_details.json`;
- `data/events/{slug}/activation.json`;
- `data/events/{slug}/impact/initial_impact.json`;
- `data/events/{slug}/impact/initial_impact_admin.csv`;
- `data/events/{slug}/impact/hazard_geometry.json`;
- `data/events/{slug}/impact/country_selection.json`;
- `data/events/{slug}/sources/source_index.json`;
- `data/sdr/{slug}/manifest.json`;
- `output/{slug}/maps/initial_impact.png`;
- optional source comparison outputs such as GDACS/CHD comparison JSON.

## Outputs

Use one canonical output folder:

```text
output/{slug}/reports/
```

Required files:

```text
output/{slug}/reports/initial_impact_report.md
output/{slug}/reports/initial_impact_workbook.xlsx
output/{slug}/reports/initial_impact_report.docx
output/{slug}/reports/report_manifest.json
```

Recommended timestamped copies can be added later, but stable filenames are required for dashboards and handoff.

## CLI

Add:

```bash
python scripts/initial_impact/cli.py export-report {slug} --formats md,xlsx,docx
python scripts/initial_impact/cli.py run-stage {slug} 10-export-report
```

The command should default to all formats.

Options:

| Option | Purpose |
|---|---|
| `--formats md,xlsx,docx` | Export subset of formats |
| `--output-dir PATH` | Override report output folder |
| `--title TEXT` | Override report title |
| `--include-map/--no-map` | Include map image when available |
| `--replace` | Overwrite existing stable report products |

## Stage Contract

Add stage:

| Stage | Command | Depends on | Required outputs |
|---|---|---|---|
| `10-export-report` | `export-report` | `08-make-map` | Markdown, Excel, Word, manifest |

If `08-make-map` completed with warnings, report export should still run and record the warning in `report_manifest.json`.

## Report Data Model

Create a single in-memory report package before writing any format:

```yaml
initial_impact_report:
  event:
    slug: string
    name: string
    hazard_type: string
    dates: object
    activation_level: string
  headline:
    selected_countries: list[string]
    exposed_population_34kt: int|null
    exposed_population_50kt: int|null
    exposed_population_64kt: int|null
    exposed_buildings: int|null
    health_facilities_exposed: int|null
    education_facilities_exposed: int|null
    road_km_exposed: number|null
    confidence: string
  sections:
    key_messages: list[string]
    exposure_summary: object
    priority_admin_units: list[object]
    infrastructure_summary: object
    confidence_and_data_gaps: object
    source_comparison: object
    methodology: list[string]
    source_list: list[object]
  assets:
    map_png: string|null
```

All exporters must use this model so totals and caveats stay consistent across Markdown, Excel, and Word.

## Markdown Report

Output: `initial_impact_report.md`

Required sections:

1. Title and event metadata.
2. Key messages.
3. Exposure summary.
4. Priority admin areas.
5. Infrastructure exposure.
6. Confidence, assumptions, and data gaps.
7. Source comparison.
8. Methodology.
9. Source list.

Markdown is the canonical narrative source and should be easy to review in Git.

## Excel Workbook

Output: `initial_impact_workbook.xlsx`

Use `openpyxl`, already present in `requirements.txt`.

Required sheets:

| Sheet | Content |
|---|---|
| `Summary` | Event metadata, headline totals, confidence, data gaps |
| `Admin Exposure` | Rows from `initial_impact_admin.csv` with stable field names |
| `Infrastructure` | Health, education, roads, buildings by admin unit where available |
| `Sources` | Source index and SDR manifest records |
| `Data Gaps` | Machine-readable data gaps, severity, fallback used, retry metadata |
| `Methodology` | Plain-language methodology and version metadata |

Acceptance:

- Workbook opens without Excel repair warnings.
- Admin exposure row count matches CSV.
- Summary totals match `initial_impact.json`.
- Data gaps preserve machine-readable codes.

## Word Report

Output: `initial_impact_report.docx`

Use `python-docx`, already present in `requirements.txt`.

Required behavior:

- Use the Markdown/report model as source.
- Include event metadata, key messages, summary tables, data gaps, methodology, and source list.
- Embed `initial_impact.png` if available.
- If the map is missing, export the report with a visible caveat instead of failing.
- Keep formatting simple and OCHA-compatible.

Acceptance:

- DOCX opens without repair warnings.
- Tables fit page width.
- Map image is embedded when present.
- No numbers differ from Markdown or Excel.

## Report Manifest

Output: `report_manifest.json`

Minimum structure:

```yaml
report_manifest:
  slug: string
  generated_at: datetime
  generator_version: string
  inputs:
    initial_impact_json: path
    admin_csv: path
    map_png: path|null
    source_index: path|null
    sdr_manifest: path|null
  outputs:
    markdown: path|null
    excel: path|null
    word: path|null
  warnings: list[string]
  totals_reconciled: bool
```

## Missing-Data Behavior

| Missing input | Behavior |
|---|---|
| Map PNG | Export all formats; Word and Markdown include "map unavailable" caveat |
| SDR manifest | Export all formats; source list notes no SDR manifest |
| Source comparison | Export all formats; source comparison state is `no_external_estimate` or `not_available` |
| Infrastructure fields | Export population sections; infrastructure sheet/section records unavailable fields |
| `initial_impact.json` | Fail report export |
| Admin CSV | Export Markdown/Word summary only if JSON has admin records; Excel admin sheet marked unavailable |

## Tests

Add fixture tests for:

- report model construction from existing fixture outputs;
- Markdown file creation and required headings;
- Excel workbook opens and sheet names are present;
- Word file opens with `python-docx`;
- totals reconcile across Markdown, Excel, Word source model, and JSON;
- missing map still exports report products;
- `run-stage {slug} 10-export-report` runs after map stage.

## Acceptance

- `export-report` creates Markdown, Excel, Word, and manifest outputs.
- `run-stage` includes `10-export-report`.
- Initial Impact pipeline runbook ends with report export.
- The explicit Initial Impact test suite remains green.
