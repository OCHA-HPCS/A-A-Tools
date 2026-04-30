# A-A-Tools - Script Inventory

> Last updated: 28 April 2026

## Purpose

This inventory maps the current `scripts/` tree so the project can be safely restructured after active emergency work. It excludes generated `__pycache__`, pytest cache files, and most generated outputs.

Classification values:

- **Production:** used to generate operational products.
- **Package:** imported by production scripts.
- **Test:** pytest or test support.
- **Diagnostic:** checks, probes, and exploratory analysis.
- **Utility:** helper script that supports production.
- **Legacy:** older backup or compatibility file.
- **Generated:** generated asset or runtime state.

## Root Production And Utility Scripts

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/analyze_ida.py` | Production | Sinlaku/Chuuk IDA workbook, severity, satellite, GIS export pipeline | Keep as wrapper around shared assessment product |
| `scripts/analyze_ida_maila.py` | Production | Maila/Solomon IDA workbook, province workbooks, GIS export, tracking | Keep as wrapper around shared assessment product |
| `scripts/generate_report.py` | Production | Sinlaku analytical report and charts | Convert to report product runner |
| `scripts/generate_report_maila.py` | Production | Maila analytical report and charts | Convert to report product runner |
| `scripts/affected_pop_analysis.py` | Production | Affected-population scenario workflow | Convert to affected-population product runner |
| `scripts/process_copernicus.py` | Production | Copernicus EMS shapefile processing | Convert to satellite source adapter |
| `scripts/download_sdr.py` | Production | ReliefWeb/SDR document download | Move to source adapter |
| `scripts/download_kobo.py` | Production | KoBo download for Maila | Merge into generic KoBo source adapter |
| `scripts/download_kobo_fsm.py` | Production | KoBo download for FSM/Sinlaku | Merge into generic KoBo source adapter |
| `scripts/download_boundaries.py` | Production | Boundary download | Move to geography source adapter |
| `scripts/generate_sinlaku_track_map.py` | Production | Sinlaku track map | Convert to generic cyclone track map product |
| `scripts/generate_sinlaku_maps.py` | Production | Sinlaku/FSM severity maps | Convert to config-driven map product |
| `scripts/generate_chuuk_maps.py` | Production | Chuuk severity maps | Convert to config-driven map product |
| `scripts/generate_chuuk_analysis_maps.py` | Production | Chuuk analysis maps | Review and merge into map product |
| `scripts/generate_maila_maps.py` | Production | Maila maps for PNG/Solomon areas | Convert to config-driven map product |
| `scripts/export_excel.py` | Utility | Formatted Excel exports for CSV datasets | Fold into product export utilities |
| `scripts/export_docx.py` | Utility | DOCX export helper | Fold into report/export utilities |
| `scripts/improve_report.py` | Utility | Post-process DOCX reports | Keep as report post-processor or retire |
| `scripts/archive_outputs.py` | Utility | Move previous generated products into archive | Keep as shared utility |
| `scripts/init_db.py` | Utility | Build SQLite database | Treat as optional product/cache |
| `scripts/update_severity_from_sdr.py` | Utility | Update severity from SDR evidence | Review before making generic |
| `scripts/review_sa.py` | Utility | Review SA outputs | Document inputs/outputs before reuse |
| `scripts/schedule_daily.py` | Utility | Daily run scheduling | Replace with CLI/scheduler docs |
| `scripts/run_daily_ida.bat` | Utility | Windows wrapper for daily IDA run | Replace with CLI wrapper later |

## Legacy Root Files

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/analyze_ida.py.bak` | Legacy | Backup of older Sinlaku IDA script | Archive or remove after comparison |
| `scripts/test_analyze_ida.py.bak` | Legacy | Backup of older test | Archive or remove after comparison |

## Root Test Files

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/test_analyze_ida.py` | Test | Sinlaku IDA tests | Move to `tests/` |
| `scripts/test_ida_module.py` | Test | IDA unit tests | Move to `tests/` |
| `scripts/test_phase4_phase5.py` | Test | Dedup/satellite policy tests | Move to `tests/` |
| `scripts/test_ida_maila.py` | Test | Maila IDA tests | Move to `tests/` |
| `scripts/test_new_sheets.py` | Test | Workbook sheet tests | Move to `tests/` |
| `scripts/test_report.py` | Test | Report tests | Move to `tests/` |
| `scripts/test_report_accuracy.py` | Test | Report accuracy tests | Move to `tests/` |
| `scripts/test_report_sinlaku.py` | Test | Sinlaku report tests | Move to `tests/` |
| `scripts/test_mapping.py` | Test | Mapping tests | Move to `tests/` |
| `scripts/test_gis_metadata_mapping.py` | Test | GIS metadata mapping tests | Move to `tests/` |
| `scripts/test_data_accuracy.py` | Test | Data accuracy tests | Move to `tests/` |
| `scripts/test_consistency.py` | Test | Consistency checks | Move to `tests/` |
| `scripts/test_apis.py` | Test | API connectivity tests | Move to `tests/` |
| `scripts/test_copernicus.py` | Test | Copernicus processing tests | Move to `tests/` |

## Diagnostic And One-Off Root Scripts

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/_add_source_type.py` | Diagnostic | Add/fix source type fields | Review before reuse |
| `scripts/_affected_pop_analysis.py` | Diagnostic | Earlier affected-population helper | Compare with `scripts/affected_pop/` |
| `scripts/_check_chuuk_coverage.py` | Diagnostic | Chuuk coverage validation | Move to diagnostics if still useful |
| `scripts/_check_copernicus.py` | Diagnostic | Copernicus validation | Move to diagnostics if still useful |
| `scripts/_check_data_accuracy.py` | Diagnostic | Data accuracy probe | Move to diagnostics |
| `scripts/_check_displaced_floor.py` | Diagnostic | Affected-pop displacement floor check | Preserve methodology check |
| `scripts/_check_docx.py` | Diagnostic | DOCX inspection | Move to report diagnostics |
| `scripts/_check_housing_data.py` | Diagnostic | Housing-data validation | Move to diagnostics |
| `scripts/_check_ida_data.py` | Diagnostic | IDA data validation | Move to diagnostics |
| `scripts/_check_ida_dates.py` | Diagnostic | IDA date validation | Move to diagnostics |
| `scripts/_check_obs.py` | Diagnostic | Observed-area validation | Move to satellite diagnostics |
| `scripts/_check_pcodes.py` | Diagnostic | P-code validation | Move to geography diagnostics |
| `scripts/_clean_unicode.py` | Utility | Text cleanup helper | Keep only if report cleanup needs it |
| `scripts/_copernicus_analysis.py` | Diagnostic | Copernicus exploratory analysis | Merge useful checks into satellite tests |
| `scripts/_diag_housing.py` | Diagnostic | Housing diagnostics | Move to diagnostics |
| `scripts/_diag_province_data.py` | Diagnostic | Province data diagnostics | Move to diagnostics |
| `scripts/_diag_western_fields.py` | Diagnostic | Western province field diagnostics | Move to diagnostics |
| `scripts/_explore_chuuk.py` | Diagnostic | Chuuk exploration | Archive after extracting findings |
| `scripts/_extract_chuuk_severity.py` | Utility | Severity extraction | Replace with structured severity export |
| `scripts/_extract_ida_excel.py` | Utility | Excel extraction | Keep if repeatable |
| `scripts/_fix_citations.py` | Utility | Citation cleanup | Fold into report post-processing if used |
| `scripts/_get_totals.py` | Diagnostic | Quick totals calculation | Replace with product/test command |
| `scripts/_key_findings.py` | Diagnostic | Findings extraction | Review and archive or productize |
| `scripts/_map_coverage.py` | Diagnostic | Map coverage check | Move to mapping diagnostics |
| `scripts/_regional_crosstab.py` | Diagnostic | Regional crosstab check | Move to diagnostics |
| `scripts/_scan_housing_data.py` | Diagnostic | Housing data scan | Move to diagnostics |
| `scripts/_spot_check.py` | Diagnostic | Spot checks | Move to diagnostics |
| `scripts/_update_severity_ida.py` | Utility | One-off severity update | Review before reuse |
| `scripts/_update_severity_ida_sdr.py` | Utility | One-off severity update from IDA/SDR | Review before reuse |

## Generated Root Assets

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/_test_adjusttext.png` | Generated | Visual test asset | Move to output/archive or remove |
| `scripts/_test_ocean.png` | Generated | Visual test asset | Move to output/archive or remove |
| `scripts/_test_OceanBase_z10.png` | Generated | Visual test asset | Move to output/archive or remove |
| `scripts/_test_Voyager.png` | Generated | Visual test asset | Move to output/archive or remove |
| `scripts/_test_WorldTopoMap.png` | Generated | Visual test asset | Move to output/archive or remove |
| `scripts/data/events/maila-slb/need-assessment/ida_tracking.json` | Generated | Run tracking data in scripts tree | Move under canonical `data/events/...` |

## `scripts/ida/`

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/ida/__init__.py` | Package | Package marker | Keep until package extraction |
| `scripts/ida/core.py` | Package | Sinlaku constants, paths, styles, loaders, P-code matching, quality flags | Split into shared loaders, form mapping, geography, styles |
| `scripts/ida/dedup.py` | Package | Deduplication and GPS checks | Move to shared assessment dedup |
| `scripts/ida/severity.py` | Package | IDA/satellite severity, merge, CSV writing | Move to shared severity package |
| `scripts/ida/satellite.py` | Package | Satellite loading, spatial join, aggregation, comparison | Move to source adapter plus analysis module |
| `scripts/ida/sheet_all_data.py` | Package | Workbook all-data sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_coverage.py` | Package | P-code coverage sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_crosstab.py` | Package | Cross-tab sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_dashboard.py` | Package | Dashboard sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_detail.py` | Package | Field-level detail sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_displacement.py` | Package | Displacement sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_field_definitions.py` | Package | Field definitions sheet | Generate from form mapping later |
| `scripts/ida/sheet_food.py` | Package | Food/agriculture sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_gis.py` | Package | GIS export | Move to product GIS export |
| `scripts/ida/sheet_health.py` | Package | Health sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_housing.py` | Package | Housing sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_metadata.py` | Package | Metadata sheet | Keep and standardize |
| `scripts/ida/sheet_quality.py` | Package | Quality flags sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_sat_all_data.py` | Package | Raw satellite sheet | Keep if satellite product enabled |
| `scripts/ida/sheet_satellite.py` | Package | Satellite comparison sheet | Keep if satellite product enabled |
| `scripts/ida/sheet_severity.py` | Package | Severity methodology/results sheet | Keep and standardize |
| `scripts/ida/sheet_wash.py` | Package | WASH sheet | Keep as workbook product sheet |
| `scripts/ida/sheet_wfp_all_data.py` | Package | WFP/Vantor raw data sheet | Keep if satellite product enabled |
| `scripts/ida/sheet_wfp_comparison.py` | Package | WFP/Copernicus/IDA comparison | Keep if satellite product enabled |
| `scripts/ida/sheet_q1_access.py` | Package | Questionnaire access sheet | Generate from form mapping later |
| `scripts/ida/sheet_q2_comms.py` | Package | Questionnaire communications sheet | Generate from form mapping later |
| `scripts/ida/sheet_q3_demographics.py` | Package | Questionnaire demographics sheet | Generate from form mapping later |
| `scripts/ida/sheet_q4_wash_detail.py` | Package | Questionnaire WASH detail sheet | Generate from form mapping later |
| `scripts/ida/sheet_q5_infrastructure.py` | Package | Questionnaire infrastructure sheet | Generate from form mapping later |
| `scripts/ida/sheet_q6_shelter.py` | Package | Questionnaire shelter sheet | Generate from form mapping later |
| `scripts/ida/sheet_q8_education.py` | Package | Questionnaire education sheet | Generate from form mapping later |
| `scripts/ida/sheet_q10_environment.py` | Package | Questionnaire environment sheet | Generate from form mapping later |
| `scripts/ida/sheet_q11_security.py` | Package | Questionnaire security sheet | Generate from form mapping later |

## `scripts/ida_maila/`

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/ida_maila/__init__.py` | Package | Package marker | Keep until package extraction |
| `scripts/ida_maila/core.py` | Package | Maila paths, latest CSV detection, dynamic header remap, loaders, P-codes, aggregation | Use as basis for shared form mapping |
| `scripts/ida_maila/dedup.py` | Package | Maila deduplication | Move to shared assessment dedup |
| `scripts/ida_maila/quality.py` | Package | Maila quality flags | Move to shared assessment quality |
| `scripts/ida_maila/severity.py` | Package | Maila severity scoring | Move to shared severity package |
| `scripts/ida_maila/tracking.py` | Package | Run tracking/deltas | Keep as run metadata feature |
| `scripts/ida_maila/sheet_all_data.py` | Package | Workbook all-data sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_crosstab.py` | Package | Cross-dimensional summary | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_dashboard.py` | Package | Dashboard sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_demographics.py` | Package | Demographics sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_education.py` | Package | Education sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_field_definitions.py` | Package | Field definitions | Generate from form mapping later |
| `scripts/ida_maila/sheet_food.py` | Package | Food/livelihoods sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_gis.py` | Package | GIS export | Move to product GIS export |
| `scripts/ida_maila/sheet_health.py` | Package | Health sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_infrastructure.py` | Package | Infrastructure sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_metadata.py` | Package | Metadata sheet | Keep and standardize |
| `scripts/ida_maila/sheet_protection.py` | Package | Protection sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_province_dashboard.py` | Package | Province dashboards and per-province workbooks | Keep as workbook profile |
| `scripts/ida_maila/sheet_quality.py` | Package | Quality flags and duplicate sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_relief.py` | Package | Relief received/provider sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_severity.py` | Package | Severity sheet | Keep and standardize |
| `scripts/ida_maila/sheet_shelter.py` | Package | Shelter sheet | Keep as workbook product sheet |
| `scripts/ida_maila/sheet_wash.py` | Package | WASH sheet | Keep as workbook product sheet |

## `scripts/report/`

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/report/__init__.py` | Package | Package marker | Keep until package extraction |
| `scripts/report/core.py` | Package | Report context loaders and shared constants | Split into shared report context/loaders |
| `scripts/report/analysis_geographic.py` | Package | Region/subgroup/island analysis | Generalize |
| `scripts/report/analysis_sectoral.py` | Package | Sector analysis | Generalize |
| `scripts/report/analysis_questionnaire.py` | Package | Question-by-question analysis | Generate from form mapping where possible |
| `scripts/report/charts.py` | Package | Chart generation | Move to shared chart product |
| `scripts/report/export_report.py` | Package | DOCX/PDF export | Move to shared report product |

## `scripts/report_maila/`

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/report_maila/__init__.py` | Package | Package marker | Keep until package extraction |
| `scripts/report_maila/core.py` | Package | Maila report context loaders | Generalize with event adapter |
| `scripts/report_maila/analysis_geographic.py` | Package | Province/constituency analysis | Generalize |
| `scripts/report_maila/analysis_sectoral.py` | Package | Sector analysis | Generalize |
| `scripts/report_maila/charts.py` | Package | Maila charts | Move to shared chart product |
| `scripts/report_maila/export_report.py` | Package | DOCX/PDF export | Move to shared report product |

## `scripts/affected_pop/`

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/affected_pop/__init__.py` | Package | Package marker | Keep until product extraction |
| `scripts/affected_pop/core.py` | Package | Scenario definitions and calculations | Move to affected-population product |
| `scripts/affected_pop/export_excel.py` | Package | Scenario workbook export | Move to affected-population product |
| `scripts/affected_pop/export_docx.py` | Package | Methodology document export | Move to affected-population product |

## `scripts/mapping/`

| File | Class | Current role | Future action |
|---|---|---|---|
| `scripts/mapping/__init__.py` | Package | Package marker | Keep until package extraction |
| `scripts/mapping/core.py` | Package | Map paths, colors, labels, defaults | Remove hardcoded event paths |
| `scripts/mapping/boundaries.py` | Package | Boundary helpers | Move to geography package |
| `scripts/mapping/basemap.py` | Package | Basemap helpers | Keep under map product |
| `scripts/mapping/attribution.py` | Package | Attribution text | Keep under map product |
| `scripts/mapping/labels.py` | Package | Label helpers | Keep under map product |
| `scripts/mapping/legend.py` | Package | Legend helpers | Keep under map product |

