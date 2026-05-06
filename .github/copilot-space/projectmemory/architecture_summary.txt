# Architecture Summary — project
Generated: 2026-05-02T10:40:30.440Z | Files: 185 | Languages: python

## Module Map

- scripts/ (97 files, python) — Exports: main, main, main, archive_previous, download_and_extract_zip (+403 more). 1138 exports, 664 imports. centrality: 0.15
- scripts/ida/ (36 files, python) — Exports: si, cell_val, hdr_row, auto_w, add_pie (+65 more). 127 exports, 151 imports. centrality: 0.16
- scripts/ida_maila/ (24 files, python) — Exports: download_ts_label, admin_vals_ward, admin_vals_rec, si, sf (+36 more). 89 exports, 98 imports. centrality: 0.10
- scripts/mapping/ (7 files, python) — Exports: add_attribution, add_footer, add_basemap, add_scalebar, add_north_arrow (+13 more). 55 exports, 15 imports. centrality: 0.07
- scripts/report/ (7 files, python) — Exports: analyze_by_region, analyze_by_subgroup, analyze_by_island_type, build_municipality_table, build_triangulation_summary (+59 more). 91 exports, 36 imports. centrality: 0.03
- scripts/report_maila/ (6 files, python) — Exports: analyze_by_province, analyze_by_constituency, build_ward_table, analyze_housing, analyze_services_access (+31 more). 63 exports, 32 imports. centrality: 0.04
- scripts/affected_pop/ (4 files, python) — Exports: load_severity_data, load_housing_damage_data, compute_scenario, compute_all_scenarios, export_docx (+1 more). 35 exports, 26 imports. centrality: 0.13
- scripts/mapping_slb/ (3 files, python) — Exports: load_adm1, load_adm2, load_adm3, load_adm0, load_severity (+2 more). 31 exports, 4 imports. centrality: 0.01
- scripts/tests/ (1 files, python) — Exports: test_data_loads, test_required_fields, test_geographic_hierarchy, test_gps_bounds, test_population_consistency (+6 more). 12 exports, 7 imports

## Key Dependencies

Most depended-on files:
1. scripts/test_housing_scenarios.py (centrality: 0.103)
2. scripts/affected_pop/core.py (centrality: 0.071)
3. scripts/ida/core.py (centrality: 0.060)
4. scripts/affected_pop/export_docx.py (centrality: 0.054)
5. scripts/ida_maila/core.py (centrality: 0.043)
6. scripts/analyze_ida.py (centrality: 0.038)
7. scripts/ida_maila/severity.py (centrality: 0.033)
8. scripts/ida/corrections.py (centrality: 0.027)
9. scripts/ida/dedup.py (centrality: 0.022)
10. scripts/ida/severity.py (centrality: 0.022)

Bridge nodes (high betweenness):
- scripts/test_housing_scenarios.py (betweenness: 0.002)
- scripts/analyze_ida.py (betweenness: 0.001)
- scripts/process_copernicus.py (betweenness: 0.000)
- scripts/report/core.py (betweenness: 0.000)
- scripts/report/export_report.py (betweenness: 0.000)

Module clusters: 101 communities detected.
Graph density: 0.0037

## Circular Dependencies

None detected. ✅

## Key Interfaces & Types

### Classes
- **TestSafeInt** (scripts/test_analyze_ida.py): test_normal, test_float_string, test_empty, test_none, test_non_numeric, test_whitespace
- **TestLoadIDA** (scripts/test_analyze_ida.py): records, test_total_records, test_all_have_category, test_category_counts, test_valid_states_only, test_states, test_state_counts, test_training_all_2025 ...
- **TestPcodes** (scripts/test_analyze_ida.py): pcm, test_40_municipalities, test_all_have_required_fields, test_exact_match, test_alias_match, test_piispenau_alias, test_fuzzy_match, test_no_match ...
- **TestAggregations** (scripts/test_analyze_ida.py): sinlaku, test_population_non_negative, test_dead_leq_population, test_houses_sum_consistent, test_displaced_leq_population, test_gender_sums
- **TestColumnIndices** (scripts/test_analyze_ida.py): test_csv_has_enough_columns, test_state_column_content, test_header_labels, test_uuid_column_correct
- **TestExcelOutput** (scripts/test_analyze_ida.py): generate_excel, test_file_exists, test_file_not_empty, test_all_sheets_present, test_all_data_sinlaku_row_count, test_sinlaku_detail_row_count, test_coverage_row_count, test_food_security_sheet_exists ...
- **TestSinlakuTotals** (scripts/test_analyze_ida.py): sinlaku, test_sinlaku_count, test_total_population, test_total_households, test_total_dead, test_total_injured, test_total_sick, test_total_missing ...
- **TestSpotCheckRecords** (scripts/test_analyze_ida.py): recs, _find, test_udot_record, test_romanum_record, test_uman_record, test_parem_record, test_makur_duplicate, test_fefen_new_record ...
- **TestOtherEventRecords** (scripts/test_analyze_ida.py): other, test_mostly_pohnpei, test_all_2026, test_count_63, test_no_chuuk_apr_records
- **TestTrainingRecords** (scripts/test_analyze_ida.py): training, test_count_35, test_all_2025, test_state_distribution, test_chuuk_training_not_tagged_sinlaku
- **TestPcodeMatchingSpotChecks** (scripts/test_analyze_ida.py): pcm, sinlaku, test_piisemwar_alias, test_piispenau_alias, test_romanum_exact, test_pollap_exact, test_udot_pcode, test_namoluk_pcode ...
... (truncated to fit token budget)

## High-Churn Files

1. .github/copilot-instructions.md — 1 changes
2. .../projectmemory/architecture_summary.txt — 1 changes
3. .../projectmemory/database_summary.txt — 1 changes
4. .../copilot-space/projectmemory/drift_summary.txt — 1 changes
5. .../copilot-space/projectmemory/full_summary.txt — 1 changes
6. .github/copilot-space/projectmemory/task-debug.txt — 1 changes
7. .../projectmemory/task-onboarding.txt — 1 changes
8. .../copilot-space/projectmemory/task-refactor.txt — 1 changes
9. .../projectmemory/task-schema-change.txt — 1 changes
10. .../projectmemory/variables_summary.txt — 1 changes
11. .gitignore — 1 changes
12. .projectmemory/architecture.graph.json — 1 changes
13. .projectmemory/context/architecture.md — 1 changes
14. .projectmemory/context/architecture_summary.txt — 1 changes
15. .projectmemory/context/database_summary.txt — 1 changes

## Database Schema

No database schemas detected.

## Drift Score: 0/100 (healthy)

- Circular dependency penalty: 0/100
- Layer violation penalty: 0/100
- Churn concentration: 0/100
- Interface stability: 0/100
- Schema volatility: 0/100