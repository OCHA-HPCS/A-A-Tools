# A-A-Tools - Module Map And Current Specs

> Last updated: 28 April 2026

## Purpose

This file maps the current repository by folder and module. It is a working reference for later restructuring and should be updated as modules are moved, merged, or deprecated.

## Top-Level Folders

| Path | Current role | Restructure note |
|---|---|---|
| `.github/` | GitHub metadata if the project is later versioned remotely | Keep infrastructure metadata separate |
| `.projectmemory/` | Local project memory | Do not treat as production pipeline code |
| `.venv/`, `.mypy_cache/`, `.pytest_cache/` | Local/generated tooling folders | Exclude from docs, source inventory, and commits |
| `archive/` | Pre-standardization docs, data, and outputs | Read-only historical reference |
| `config/` | Event and policy configuration | Expand into validated schemas |
| `data/` | Raw and processed operational data | Preserve, standardize naming after response |
| `db/` | SQLite database | Keep as optional query/cache product |
| `docs/` | Architecture, specs, event prompts, research | Source of truth for project knowledge |
| `logs/` | Runtime logs | Generated operational artifacts |
| `output/` | Generated maps, reports, text, workbooks | Generated products, should be reproducible |
| `scripts/` | Current production, diagnostic, and test code | Needs classification and gradual package extraction |

## Config

| File | Purpose | Current spec |
|---|---|---|
| `config/events.json` | Central event registry | Must map event slug to metadata, source IDs, boundaries, data files, and outputs |
| `config/ida_severity_policy.json` | IDA severity and dedup policy if present | Should become a versioned severity-policy schema |

Expected future config specs:

- `config/events-schema.json`
- `config/forms/{form-name}.yaml`
- `config/severity/{hazard-policy}.yaml`
- `config/products/{product-profile}.yaml`

## Data

| Path pattern | Purpose | Current spec |
|---|---|---|
| `data/boundaries/{territory}/` | ADM boundary files | Contains shapefile/GeoJSON used for maps and joins |
| `data/events/{slug}/track/` | Storm track data | CSV/XLSX with datetime, lat, lon, wind, pressure, category |
| `data/events/{slug}/severity/` | Severity data | CSV/XLSX with admin unit, phase, label, justification, source |
| `data/events/{slug}/needs-assessment/` | Assessment data | Preferred future spelling |
| `data/events/{slug}/need-assessment/` | Assessment data | Existing Maila spelling; preserve until migration |
| `data/events/{slug}/sat-imagery/` | Satellite damage layers | Raw shapefiles plus processed CSV/GeoJSON/summary |
| `data/SDR/{slug}/` | Source documents | Existing uppercase path used by some report loaders |
| `data/sdr/{slug}/` | Source documents | Existing lowercase path used by earlier docs/scripts |

Future data rule: new events should use one canonical source-document path and `needs-assessment`.

## Docs

| File or folder | Purpose |
|---|---|
| `docs/ARCHITECTURE.md` | Canonical architecture and folder structure |
| `docs/SPECS.md` | Current file, workflow, and data specs |
| `docs/CURRENT_SYSTEM_ANALYSIS.md` | Current system behavior, lessons, and technical debt |
| `docs/RESTRUCTURING_ROADMAP.md` | Future disaster-agnostic architecture and migration plan |
| `docs/MODULE_MAP.md` | This module/file map |
| `docs/SCRIPT_INVENTORY.md` | Detailed script-by-script inventory and classification |
| `docs/modules/` | Separate in-depth specs for each module family and target package |
| `docs/IDA_MODULE_ROADMAP.md` | Detailed Sinlaku IDA module roadmap |
| `docs/events/{slug}/` | Event-specific prompts and templates |
| `docs/mapping/` | Mapping research and specs |
| `docs/research/` | Methodology and pipeline research |

## Production Entry Scripts

| Script | Purpose | Inputs | Outputs | Restructure note |
|---|---|---|---|---|
| `scripts/analyze_ida.py` | Sinlaku/Chuuk IDA analysis orchestrator | KoBo CSV, severity CSV, satellite layers | IDA workbook, GIS export, updated severity CSV | Keep as compatibility wrapper later |
| `scripts/analyze_ida_maila.py` | Maila/Solomon IDA analysis orchestrator | Latest KoBo CSV, form header mapping, P-codes | Workbook, GIS export, province workbooks, tracking | Keep as adapter/wrapper later |
| `scripts/generate_report.py` | Sinlaku analytical DOCX/PDF report | IDA, severity, SDR, satellite, chart data | DOCX, optional PDF, charts | Merge into product runner |
| `scripts/generate_report_maila.py` | Maila analytical DOCX/PDF report | IDA, severity, SDR, chart data | DOCX, optional PDF, severity CSV | Merge into product runner |
| `scripts/affected_pop_analysis.py` | Affected-population scenario command | Severity and IDA summary | Scenario workbook/DOCX | Wrap `scripts/affected_pop/` |
| `scripts/process_copernicus.py` | Process Copernicus EMS shapefiles | Satellite shapefiles, boundaries | CSV, GeoJSON, summary JSON | Generalize as satellite source adapter |
| `scripts/download_sdr.py` | Download ReliefWeb source documents | `events.json`, `.env` | SDR files and manifest | Move to `sources/reliefweb.py` |
| `scripts/download_boundaries.py` | Download boundary files | Hardcoded or configured sources | Boundary files | Move to `geography/boundaries.py` |
| `scripts/download_kobo.py` | Download Maila KoBo export | KoBo credentials | CSV export | Move to `sources/kobo.py` |
| `scripts/download_kobo_fsm.py` | Download FSM KoBo export | KoBo credentials | CSV export | Merge with generic KoBo downloader |
| `scripts/init_db.py` | Build SQLite event database | Config and data files | `db/sa_events.db` | Treat as optional product/cache |
| `scripts/export_excel.py` | Export formatted track/severity Excel | CSV inputs | XLSX files | Fold into product/export utilities |
| `scripts/export_docx.py` | DOCX export helper | Markdown/report content | DOCX | Fold into product/export utilities |
| `scripts/improve_report.py` | Clean and format DOCX reports | Input DOCX and map assets | Improved DOCX | Keep as report post-processor or retire |
| `scripts/archive_outputs.py` | Archive previous outputs | Output directory and keep list | Files moved to archive | Keep as shared utility |
| `scripts/review_sa.py` | SA review utility | Report text/doc | Review output | Classify after inspection |
| `scripts/schedule_daily.py` | Schedule daily runs | Local environment | Scheduled task or command | Operational utility |
| `scripts/run_daily_ida.bat` | Windows daily IDA runner | Local Python environment | Scheduled IDA run | Wrapper around future CLI |

## Event-Specific Map Scripts

| Script | Purpose | Restructure note |
|---|---|---|
| `scripts/generate_sinlaku_track_map.py` | Sinlaku storm track maps | Convert to generic track map product |
| `scripts/generate_sinlaku_maps.py` | FSM regional maps | Convert to config-driven admin map template |
| `scripts/generate_chuuk_maps.py` | Chuuk severity maps | Convert to config-driven admin map template |
| `scripts/generate_chuuk_analysis_maps.py` | Chuuk analytical maps | Review and merge with map product |
| `scripts/generate_maila_maps.py` | PNG/Solomon maps | Convert to config-driven admin map template |
| `scripts/generate_sinlaku_track_map.py` | Track map renderer | Share track logic across cyclone events |

## `scripts/ida/` Package Spec

Sinlaku/Chuuk IDA package. This is the most mature pipeline and should be the main source for shared assessment-core extraction.

| Module | Current responsibility | Future target |
|---|---|---|
| `core.py` | Paths, constants, column map, styles, load IDA, P-code matching, quality flags | Split into paths, form mapping, style, loaders, geography |
| `severity.py` | IDA and satellite severity scoring, merge, CSV writing | Move to shared `severity/scoring.py` and `severity/merge.py` |
| `dedup.py` | Duplicate, GPS, temporal, cross-municipality detection | Move to shared `assessments/dedup.py` |
| `satellite.py` | Copernicus/WFP loading, joins, aggregation, comparison | Move to `sources/satellite.py` plus product comparison |
| `sheet_dashboard.py` | Workbook dashboard | Product workbook sheet |
| `sheet_all_data.py` | Full IDA data sheet | Product workbook sheet |
| `sheet_detail.py` | Field-level detail sheet | Product workbook sheet |
| `sheet_coverage.py` | P-code coverage sheet | Product workbook sheet |
| `sheet_quality.py` | Quality flags sheet | Product workbook sheet |
| `sheet_housing.py` | Housing analysis sheet | Product workbook sheet |
| `sheet_wash.py` | WASH sheet | Product workbook sheet |
| `sheet_food.py` | Food/agriculture sheet | Product workbook sheet |
| `sheet_displacement.py` | Displacement sheet | Product workbook sheet |
| `sheet_health.py` | Health sheet | Product workbook sheet |
| `sheet_crosstab.py` | Cross-tab sheet | Product workbook sheet |
| `sheet_severity.py` | Severity methodology/results sheet | Product workbook sheet |
| `sheet_metadata.py` | Metadata/methodology sheet | Product workbook sheet |
| `sheet_satellite.py` | Satellite comparison sheet | Product workbook sheet |
| `sheet_sat_all_data.py` | Raw satellite records sheet | Product workbook sheet |
| `sheet_wfp_all_data.py` | Raw WFP/Vantor records sheet | Product workbook sheet |
| `sheet_wfp_comparison.py` | Three-way comparison sheet | Product workbook sheet |
| `sheet_field_definitions.py` | Field definitions sheet | Generate from form mapping |
| `sheet_gis.py` | Standalone GIS/PowerBI export | Move to `products/gis_export.py` |
| `sheet_q*_*.py` | Questionnaire section sheets | Generate from form mapping and analysis config |

Current pipeline spec:

```text
load_ida -> match_pc -> quality flags -> dedup/GPS checks -> aggregate
-> compute severity -> load satellite -> merge severity -> write workbook
-> write GIS export -> archive previous outputs
```

## `scripts/ida_maila/` Package Spec

Maila/Solomon IDA package. This package adds dynamic column remapping and province dashboards.

| Module | Current responsibility | Future target |
|---|---|---|
| `core.py` | Paths, latest CSV detection, header remapping, P-codes, loaders, aggregation | Use as basis for generic form mapping |
| `quality.py` | Maila quality flags | Merge into shared quality engine with config |
| `dedup.py` | Maila duplicate scoring | Merge into shared dedup engine |
| `severity.py` | Ward-level severity | Move to shared severity policy |
| `tracking.py` | Run tracking and deltas | Keep as product/run metadata feature |
| `sheet_dashboard.py` | Workbook dashboard | Product workbook sheet |
| `sheet_province_dashboard.py` | Province tabs and per-province workbooks | Product workbook profile |
| `sheet_all_data.py` | Full record sheet | Product workbook sheet |
| `sheet_demographics.py` | Demographic breakdown | Product workbook sheet |
| `sheet_shelter.py` | Shelter/housing | Product workbook sheet |
| `sheet_wash.py` | WASH | Product workbook sheet |
| `sheet_food.py` | Food/livelihoods | Product workbook sheet |
| `sheet_health.py` | Health | Product workbook sheet |
| `sheet_education.py` | Education | Product workbook sheet |
| `sheet_protection.py` | Protection | Product workbook sheet |
| `sheet_infrastructure.py` | Infrastructure | Product workbook sheet |
| `sheet_relief.py` | Relief received/provider | Product workbook sheet |
| `sheet_severity.py` | Severity results | Product workbook sheet |
| `sheet_crosstab.py` | Cross-dimensional summary | Product workbook sheet |
| `sheet_quality.py` | Quality and dedup flags | Product workbook sheet |
| `sheet_metadata.py` | Metadata | Product workbook sheet |
| `sheet_field_definitions.py` | Field definitions | Generate from form mapping |
| `sheet_gis.py` | GIS export | Move to `products/gis_export.py` |

Current pipeline spec:

```text
optional KoBo download -> latest CSV detection -> header remap -> filter affected
-> translate household/community records -> quality flags -> dedup -> ward aggregation
-> severity -> workbook -> GIS export -> province workbooks -> tracking -> archive
```

## `scripts/report/` Package Spec

Sinlaku analytical report package.

| Module | Current responsibility | Future target |
|---|---|---|
| `core.py` | Load config, severity, IDA, satellite, SDR, aggregations, shared constants | Split into loaders and shared report context |
| `analysis_geographic.py` | Region/subgroup/island-type analysis | Shared report analysis module |
| `analysis_sectoral.py` | Housing, displacement, WASH, food, health, mortality, heatmaps | Shared sector analysis module |
| `analysis_questionnaire.py` | Question-by-question analysis | Generate from form mapping where possible |
| `charts.py` | Chart rendering | Shared product chart library |
| `export_report.py` | DOCX/PDF export | Shared report product |

## `scripts/report_maila/` Package Spec

Maila analytical report package.

| Module | Current responsibility | Future target |
|---|---|---|
| `core.py` | Load event, IDA, SDR, severity rows, collection summary | Shared report context with Maila adapter |
| `analysis_geographic.py` | Province/constituency/ward analysis | Shared geographic analysis |
| `analysis_sectoral.py` | Shelter, services, food, health, infrastructure, mortality | Shared sector analysis |
| `charts.py` | Maila charts | Shared chart library |
| `export_report.py` | Maila DOCX/PDF report | Shared report product with profile |

## `scripts/affected_pop/` Package Spec

| Module | Current responsibility | Future target |
|---|---|---|
| `core.py` | Load severity and IDA summary, compute scenario estimates | Shared affected-population product |
| `export_excel.py` | Scenario workbook | Product export |
| `export_docx.py` | Methodology document | Product export |

Current scenarios:

- Severity lower bound
- Severity central
- Severity upper bound
- Severity plus damage
- Worst case

## `scripts/mapping/` Package Spec

| Module | Current responsibility | Future target |
|---|---|---|
| `core.py` | Shared paths, colors, labels, figure defaults | Move hardcoded event paths into config |
| `boundaries.py` | Boundary loading/helpers | Shared geography service |
| `basemap.py` | Basemap helpers | Shared map product utility |
| `attribution.py` | Attribution text | Shared map metadata |
| `legend.py` | Legend helpers | Shared map styling |
| `labels.py` | Label placement | Shared map styling |

## Diagnostic And Utility Scripts

Files prefixed with `_` are mostly diagnostics, probes, extraction helpers, and one-off fixes. They should be inventoried before deletion. Suggested classes:

| Pattern | Suggested class | Action |
|---|---|---|
| `_check_*.py` | Diagnostic validation | Keep if it catches data/product issues |
| `_diag_*.py` | Diagnostic exploration | Archive or move to diagnostics |
| `_extract_*.py` | Extraction utility | Keep if repeatable, otherwise archive |
| `_update_*.py` | One-off data mutation | Review carefully before reuse |
| `_test_*.png` | Generated visual test output | Move to output/archive or delete after confirmation |
| `_clean_unicode.py`, `_fix_citations.py` | One-off repair helpers | Classify as report utilities or archive |

## Test Scripts

Current tests live under `scripts/test_*.py`. Future structure should move them to top-level `tests/`.

| Test area | Current files |
|---|---|
| IDA Sinlaku | `test_analyze_ida.py`, `test_ida_module.py`, `test_phase4_phase5.py` |
| IDA Maila | `test_ida_maila.py`, `test_new_sheets.py` |
| Reports | `test_report.py`, `test_report_accuracy.py`, `test_report_sinlaku.py` |
| Mapping/GIS | `test_mapping.py`, `test_gis_metadata_mapping.py` |
| Data quality | `test_data_accuracy.py`, `test_consistency.py` |
| APIs | `test_apis.py` |
| Copernicus | `test_copernicus.py` |

Future test specs:

- Event schema validation tests.
- Form mapping contract tests.
- Severity policy calculation tests.
- Product output smoke tests.
- Path convention tests.

## Naming And Path Issues To Resolve Later

Do not change these while active response products still depend on them:

- `data/SDR` vs `data/sdr`
- `need-assessment` vs `needs-assessment`
- Event-specific hardcoded paths inside modules
- Tests inside `scripts/`
- Generated `__pycache__` and `.pytest_cache` folders inside source tree
