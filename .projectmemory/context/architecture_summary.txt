# Architecture Summary — project
Generated: 2026-04-30T09:20:54.545Z | Files: 172 | Languages: python

## Module Map

- scripts/ (89 files, python) — Exports: main, main, main, archive_previous, download_and_extract_zip (+376 more). 1051 exports, 606 imports. centrality: 0.15
- scripts/ida/ (35 files, python) — Exports: si, cell_val, hdr_row, auto_w, add_pie (+61 more). 118 exports, 146 imports. centrality: 0.14
- scripts/ida_maila/ (24 files, python) — Exports: download_ts_label, admin_vals_ward, admin_vals_rec, si, sf (+36 more). 89 exports, 98 imports. centrality: 0.09
- scripts/mapping/ (7 files, python) — Exports: add_attribution, add_footer, add_basemap, add_scalebar, add_north_arrow (+13 more). 55 exports, 15 imports. centrality: 0.07
- scripts/report/ (7 files, python) — Exports: analyze_by_region, analyze_by_subgroup, analyze_by_island_type, build_municipality_table, build_triangulation_summary (+59 more). 91 exports, 36 imports. centrality: 0.04
- scripts/report_maila/ (6 files, python) — Exports: analyze_by_province, analyze_by_constituency, build_ward_table, analyze_housing, analyze_services_access (+28 more). 60 exports, 31 imports. centrality: 0.05
- scripts/affected_pop/ (4 files, python) — Exports: load_severity_data, load_housing_damage_data, compute_scenario, compute_all_scenarios, export_docx (+1 more). 35 exports, 26 imports. centrality: 0.14

## Key Dependencies

Most depended-on files:
1. scripts/test_housing_scenarios.py (centrality: 0.111)
2. scripts/affected_pop/core.py (centrality: 0.076)
3. scripts/affected_pop/export_docx.py (centrality: 0.058)
4. scripts/ida/core.py (centrality: 0.053)
5. scripts/ida_maila/core.py (centrality: 0.041)
6. scripts/analyze_ida.py (centrality: 0.035)
7. scripts/ida_maila/severity.py (centrality: 0.029)
8. scripts/ida/corrections.py (centrality: 0.023)
9. scripts/ida/dedup.py (centrality: 0.023)
10. scripts/ida/satellite.py (centrality: 0.018)

Bridge nodes (high betweenness):
- scripts/test_housing_scenarios.py (betweenness: 0.001)
- scripts/analyze_ida.py (betweenness: 0.001)
- scripts/process_copernicus.py (betweenness: 0.000)
- scripts/report/core.py (betweenness: 0.000)
- scripts/report/export_report.py (betweenness: 0.000)

Module clusters: 96 communities detected.
Graph density: 0.0039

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

No change frequency data available.

## Database Schema

No database schemas detected.

## Drift Score: 0/100 (healthy)

- Circular dependency penalty: 0/100
- Layer violation penalty: 0/100
- Churn concentration: 0/100
- Interface stability: 0/100
- Schema volatility: 0/100