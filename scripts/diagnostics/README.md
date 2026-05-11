# Diagnostic Scripts

One-off analysis, validation, and exploration scripts created during the Sinlaku and Maila response cycles. These are **not production code** — they were used for data investigation, debugging, and verification during active operations.

All diagnostic scripts are prefixed with `_` and were moved here from the `scripts/` root to keep the production scripts clean.

## Organization

```
diagnostics/
├── sinlaku/     # 44 scripts — FSM/Chuuk-specific analysis
├── maila/       #  7 scripts — Solomon Islands-specific analysis
└── shared/      #  8 scripts — Generic utilities (encoding, centroids, geometry)
```

## Sinlaku Diagnostics (44 scripts)

| Script | Purpose |
|--------|---------|
| `_add_source_type.py` | Add source type to severity CSV |
| `_affected_pop_analysis.py` | Quick affected-population scenario analysis |
| `_analyze_hh_denominator.py` | Household denominator investigation |
| `_check_chuuk_coverage.py` | Chuuk municipality coverage check |
| `_check_copernicus.py` | Copernicus EMS output validation |
| `_check_displaced_floor.py` | Displacement floor analysis |
| `_check_housing_data.py` | Housing data quality check |
| `_check_ida_data.py` | IDA JSON vs severity CSV comparison |
| `_check_obs.py` | Copernicus observed areas analysis |
| `_clean_unicode.py` | Unicode cleanup in SA report |
| `_compare_housing_baselines.py` | Compare housing baseline denominators |
| `_compare_kobo_downloads.py` | Compare KoBo IDA export versions |
| `_compare_official.py` | Compare KoBo vs Official DECEM/IOM data |
| `_compute_island_distances.py` | Inter-island distance computation |
| `_copernicus_analysis.py` | Copernicus EMS damage by municipality |
| `_dump_official_data.py` | Dump official IDA municipality data |
| `_dump_severity.py` | Dump severity baseline |
| `_estimate_fuel_costs.py` | Inter-island fuel cost estimation |
| `_examine_ppkx_layers.py` | ArcGIS ppkx layer examination |
| `_explore_chuuk.py` | Chuuk population data exploration |
| `_explore_ppkx.py` | ArcGIS ppkx package extraction |
| `_export_housing_scenarios.py` | Housing scenario comparison export |
| `_extract_chuuk_severity.py` | Extract severity from Sinlaku DOCX |
| `_extract_ida_excel.py` | Extract IDA Excel workbook sheets |
| `_fix_citations.py` | Fix ChatGPT citation artifacts |
| `_fuel_cost_analysis.py` | Full fuel cost analysis pipeline |
| `_get_test_values.py` | Extract IDA totals for test fixtures |
| `_get_totals.py` | Extract exact IDA totals |
| `_map_coverage.py` | IDA/satellite/SDR coverage mapping |
| `_official_ida_summary.py` | Official IDA summary with regional breakdown |
| `_regional_crosstab.py` | Regional IDA cross-tabulation |
| `_restore_dual_population.py` | Restore population columns in severity CSV |
| `_scan_housing_data.py` | Scan housing data fields in IDA CSV |
| `_scenario_analysis.py` | Affected population scenario analysis |
| `_spot_check.py` | Spot-check raw CSV values |
| `_status_breakdown.py` | Chuuk sub-region status breakdown |
| `_update_distances.py` | Update port distances with MapAction data |
| `_update_mapaction_distances.py` | Update distances for all 75 municipalities |
| `_update_severity_ida.py` | Update severity from KoboToolbox |
| `_update_severity_ida_sdr.py` | Update severity from IDA + SDR evidence |
| `_validate_outputs.py` | Cross-output consistency validation |
| `_verify_distances.py` | Verify distances against MapAction reference |
| `_verify_fresh.py` | Verify fresh KoBo data |
| `_verify_yap.py` | Verify Yap coverage in all outputs |

## Maila Diagnostics (7 scripts)

| Script | Purpose |
|--------|---------|
| `_build_maila_track.py` | Build TC Maila track CSV from JTWC |
| `_check_data_accuracy.py` | Data accuracy check for SLB IDA |
| `_check_pcodes.py` | P-code validation in SLB boundaries |
| `_diag_housing.py` | Housing data diagnostic per ward |
| `_diag_province_data.py` | Province data field diagnostic |
| `_diag_western_fields.py` | Western/Simbo field investigation |
| `_key_findings.py` | Extract TC Maila IDA key findings |

## Shared Diagnostics (8 scripts)

| Script | Purpose |
|--------|---------|
| `_check_docx.py` | Generic DOCX artifact checker |
| `_check_ida_dates.py` | IDA date range categorization |
| `_debug_geom.py` | Debug GDACS geometry format |
| `_discover_events.py` | GDACS event discovery utility |
| `_fix_encoding.py` | Generic UTF-8 encoding fix |
| `_gen_centroids.py` | ADM2 centroid generation |
| `_recompute_centroids.py` | Centroid recomputation from COD-AB |
| `_update_population_baseline.py` | FSM population baseline update |
