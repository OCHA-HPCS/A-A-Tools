# 6 TC Tests Review

Date: 2026-05-13

Scope: detailed review of the `scripts/initial_impact/` project, the six configured TC test runs, the previous EPIC pilot findings, and external methodology sources. This review uses EPIC as the Rust pilot/reference implementation, not EPID/RPID.

## Executive Finding

The core exposure idea is still sound: hazard wind bands, disjoint geometry, admin overlays, WorldPop/COD-PS calibration, and independent comparison against GDACS/CHD. The current project results are unreliable because the offline runner is not yet a country-specific pipeline. It copies or reuses one country's boundary file for every ISO3 in `iso3_list`, then relabels those same admin polygons as other countries during overlay and reporting.

That is why some multi-country maps show the wrong countries highlighted at ADM2, and why good-looking Maila/Sinlaku outputs are partly influenced by previous local work rather than by a generalized initial-impact method.

The second major issue is hazard geometry. The validation exercise used GDACS KML/GeoJSON wind-radii products. The current offline runner can synthesize wind radii from track/intensity when radius columns are missing. Fung-Wong and Kalmaegi are therefore being compared against GDACS/CHD estimates while not necessarily using the same impact geometry family. That explains why Fung-Wong fell from the previous validation estimate of 66.1M for PHL to the current project output of 366,679.

## Six Test Results Reviewed

Current output review from `data/events/*/impact/initial_impact.json` and `source_comparison.json`.

| Test | Current A&A output | External comparison in output | Main issue |
|---|---:|---:|---|
| Sinlaku FSM | 122,061 exposed | GDACS not fetched in output | FSM admin2 records are duplicated as FSM, GUM, and MNP. The Chuuk method is good, but the multi-country run is not country-specific. |
| Maila SLB | 259,200 exposed | GDACS not fetched in output | SLB admin2 records are duplicated as SLB and PNG. Good result is driven by local SLB census supplement and prior Maila work. |
| Gezani MDG | 0 in `initial_impact.json`, 2,459,143 in `source_comparison.json` | GDACS country-comparable 5,687,284 | Internal inconsistency: report summary has zero population while source comparison has a non-zero A&A value. WorldPop source appears to be MOZ-only in the full exposure CSV. |
| Fung-Wong PHL | 366,679 exposed | GDACS country-comparable 85,728,393 | Major under-estimate. Current output has only 4 PHL ADM1 regions, all `proximity`; previous validation had 66,107,463 from GDACS wind-radii geometry. |
| Kalmaegi VNM | 200,000 exposed | GDACS country-comparable 11,928,347 | VNM admin1 units are duplicated as KHM; population falls to proportional fallback with default values, not WorldPop/COD-PS. |
| Melissa JAM | 0 in `initial_impact.json`, 207,919 in `source_comparison.json` | GDACS country-comparable 8,528,720; CHD 2,878,517 | JAM admin2 records are duplicated as HTI, CUB, and BHS in the output, with a BHS WorldPop source. Same country leakage pattern. |

## What Is Wrong

### P0. Boundary Files Are Relabeled As Other Countries

The offline runner loops over every configured ISO3 and writes the same `admin_shapefile` into each country's baseline directory:

- `scripts/initial_impact/run_pipeline.py:520`
- `scripts/initial_impact/run_pipeline.py:528`
- `scripts/initial_impact/run_pipeline.py:546`

Then `_load_admin_from_baseline()` loops over `iso3_list` again and assigns the loop ISO3 to every feature loaded from that country directory:

- `scripts/initial_impact/run_pipeline.py:715`

Observed output evidence:

- Sinlaku: `Weno / FM201` appears as `FSM`, `GUM`, and `MNP`.
- Maila: `Gizo-Kolombangara / SB020208` appears as `SLB` and `PNG`.
- Kalmaegi: `Da Nang city / VN48` appears as `VNM` and `KHM`.
- Melissa: Jamaican admin2 units appear as `JAM`, `HTI`, `CUB`, and `BHS`.

This is the direct cause of the mapping issue: the map is not highlighting true impacted ADM2 units per country; it is rendering duplicated admin features with incorrect country labels.

Required fix:

1. Store a separate boundary path per country, not one event-level `admin_shapefile`.
2. Load only boundary files that match their ISO3.
3. Validate P-code prefixes against ISO3 before overlay.
4. Validate every loaded admin feature intersects that country's ADM0.
5. Fail the stage if `iso3` and boundary P-codes disagree.

### P0. Reports Need Country-Specific Scope Layers

The requested report structure should be:

1. Full event scope: all impacted/monitored countries.
2. Country-specific national summary for each country.
3. Admin1 breakdown for each country where boundaries exist.
4. Admin2 breakdown where boundaries and population data exist.
5. Explicit "not processed / data gap" rows for selected countries without valid boundaries or population.

Current output mixes these scopes. `country_selection.json` lists selected countries, but the overlay/report data model is flat and does not guarantee that each admin row belongs to the correct country.

Required schema change:

```yaml
country_impacts:
  - iso3: PHL
    country_name: Philippines
    processing_status: complete|partial|not_processed
    national_summary: {}
    admin1_impacts: []
    admin2_impacts: []
    data_gaps: []
event_summary:
  countries_in_scope: []
  countries_processed: []
  countries_with_data_gaps: []
```

### P0. Fung-Wong Uses The Wrong Effective Geometry

The validation result said Fung-Wong PHL should be approximately 66,107,463 exposed using precise GDACS wind-radii contours, and the 0.343 ratio to GDACS buffer-39 was expected. The current output is 366,679 and only includes four PHL ADM1 records, all marked `proximity`.

Evidence:

- Current `data/events/fungwong-phl/impact/initial_impact.json`: 366,679 exposed.
- Current `source_comparison.json`: GDACS PHL country figure 85,728,393; ratio 0.004.
- Previous `docs/VALIDATION_RESULTS.md`: 66,107,463 exposed; ratio 0.343.

Likely causes:

- The offline runner uses local track CSV hazard generation rather than the validated GDACS KML/GeoJSON route.
- `build_hazard_geometry()` synthesizes wind radii when no radii columns are present.
- `inclusion_buffer_deg` for Fung-Wong is 1.0 degrees, and the output rows are all `proximity`, meaning proper band intersection did not catch the expected regions.

Required fix:

1. Prefer GDACS GeoJSON/KML wind-radii polygons for all events where a GDACS ID exists.
2. Treat synthetic track buffers as fallback geometry with low confidence and do not compare them directly to GDACS impact as if like-for-like.
3. Add a regression test that Fung-Wong PHL stays within the validation band around 66.1M when GDACS wind radii are used.

### P0. Kalmaegi Falls To A Hardcoded/Default Population Fallback

Kalmaegi output is 200,000 exactly, with four admin records:

- `Da Nang city / VN48` as VNM, 50,000
- `Khanh Hoa / VN56` as VNM, 50,000
- the same two records duplicated as KHM, 50,000 each

This comes from proportional fallback behavior, not from a real VNM/KHM/PHL/LAO/THA country-specific exposure run. The fallback has a small hardcoded population dictionary for FSM and SLB, then defaults to 100,000 for other countries.

Required fix:

1. Block proportional fallback for large countries unless a country/admin population source is explicitly loaded.
2. Use WorldPop per selected country as the required population source for VNM, PHL, THA, LAO, and KHM.
3. Add a visible data gap instead of producing a neat-looking default estimate.

### P1. Proximity Inclusion Is Too Broad And Not Clearly Separated

`source_flags="proximity"` records are mixed into the main exposure totals. Fung-Wong's entire output is proximity. That is risky because proximity is not the same as wind exposure.

Required fix:

- Separate `direct_wind_exposure` from `near_track_or_buffer_context`.
- Do not count proximity records in headline exposed population unless an analyst explicitly selects a "near-miss/admin-at-risk" scenario.
- Use kilometre buffers in a projected CRS, not degree buffers.

### P1. COD-PS Adjustment Was Validated But Disabled In The Runner

The validation exercise showed COD-PS adjustment is essential for Pacific atolls. In the current offline exposure run:

- `compute_population_exposure(records, apply_codps=False)` is used.
- Then a custom census supplement replaces low/zero WorldPop estimates for small islands.

This explains why Maila/Sinlaku can look good, but it is not the same as a reusable EPIC-style pipeline. The validated method was WorldPop plus COD-PS scale factors, not event-specific supplements and duplicated countries.

Required fix:

- Enable COD-PS adjustment where COD-PS exists.
- Keep the census supplement as a narrowly scoped SIDS fallback with clear source flags.
- Add tests that prove the same admin P-code is not counted under multiple ISO3s.

### P1. Source Comparison Can Disagree With Initial Impact JSON

Gezani and Melissa show non-zero A&A values in `source_comparison.json` while `initial_impact.json` has zero exposed population. This means report exports can tell different stories depending on which section they read.

Required fix:

- Compute source comparison from the same `initial_impact.json` rows used in reports.
- Add a consistency test: `source_comparison.aa_cell.population_total == initial_impact.summary.total_population_exposed`, unless a named alternate scenario is explicitly set.

## EPIC Lessons To Reapply

The local EPIC review says EPIC's useful pattern is:

```text
provider event
  -> standardized event
  -> hazard geometry
  -> affected countries from geometry bbox
  -> WorldPop/building rasters clipped to bbox
  -> COD/geoBoundaries admin boundaries
  -> OSM infrastructure from Overpass
  -> exposure aggregation by admin unit and intensity band
  -> risk level and API output
```

The current initial-impact module has many of these pieces, but the country/boundary step is not yet faithful to EPIC. EPIC's pattern is per-country processing: load the correct country raster and correct country boundaries, clip to hazard geometry, then aggregate. The current runner's `iso3_list` loop is effectively a relabeling loop.

EPIC also supports the right separation between hazard geometry and exposure engine. The A&A code should follow that: GDACS/JTWC/IBTrACS providers should normalize geometry first; overlay/population should not know about event-specific shortcuts.

## External Research Sources Reviewed

1. GDACS TC methodology: GDACS/JRC uses NOAA and JTWC TC bulletins, calculates high-wind affected areas, exposed population, and critical infrastructure, and uses 1-minute sustained wind classes. https://www.gdacs.org/knowledge/models_tc.aspx
2. OCHA COD-AB guidance: COD-AB layers include boundaries, gazetteers, P-codes, and can link to COD-PS using P-codes. https://knowledge.base.unocha.org/wiki/spaces/imtoolbox/pages/2557378679
3. OCHA CODs guidance: CODs are disseminated on HDX and include administrative boundaries and population statistics. https://humanitarian.atlassian.net/wiki/spaces/imtoolbox/pages/42045911
4. OCHA AnticiPy COD-AB docs: COD-AB is downloaded from HDX and loaded as country-specific admin levels. https://aa-toolbox.readthedocs.io/en/latest/datasources/codab.html
5. WorldPop population counts: WorldPop advises choosing the correct population product and notes bespoke country datasets may be more accurate where available. https://hub.worldpop.org/project/categories?id=3
6. WorldPop R2025A release statement: confirms the 2015-2030 R2025A global demographic data product and model context. https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf
7. NCEI IBTrACS: IBTrACS merges global best-track data from multiple agencies and is the most complete global TC collection. https://www.ncei.noaa.gov/products/international-best-track-archive
8. JTWC best-track report: JTWC best-track files include center locations and maximum 1-minute sustained 10-meter wind at six-hour intervals. https://www.metoc.navy.mil/jtwc/products/best-tracks/tc-bt-report.html
9. WFP ADAM overview: ADAM combines multiple sources, including WFP databases and JRC disaster data, for rapid disaster impact dashboards. https://www.wfp.org/stories/world-food-programme-extends-alert-system-help-cut-risks-tropical-storms
10. OCHA-DAP storm impact harmonisation repo: relevant CHD/OCHA reference for keeping source-specific exposure estimates rather than collapsing everything into one number. https://github.com/OCHA-DAP/ds-storm-impact-harmonisation
11. Philippines COD-AB metadata: PHL COD-AB has ADM0-ADM4, uses PSA/NAMRIA data and 2023-compatible P-codes, and was reviewed in April 2024. https://geo.btaa.org/catalog/caf116df-f984-4deb-85ca-41b349d3f313
12. HDX HAPI docs: admin endpoints expose admin names and P-codes, but geometry still needs to come from HDX datasets. https://hdx-hapi.readthedocs.io/en/latest/examples/
13. OCHA COD-EM guidance: edge-matched CODs can help cartography/topology, but definitive COD-AB remains the reference. https://humanitarian.atlassian.net/wiki/spaces/imtoolbox/pages/3092348933
14. OCHA State of Open Humanitarian Data 2026: baseline population and administrative divisions availability declined in 2025, so the pipeline must record dataset freshness and gaps. https://data.humdata.org/dataset/2048a947-5714-4220-905b-e662cbcd14c8/resource/9f83159c-5cda-47ab-b5fe-597034c37bd8/download/state-of-open-humanitarian-data-2026.pdf

## File Review

### Core Runner And CLI

| File | Review |
|---|---|
| `run_pipeline.py` | Highest-risk file. It mixes event registry, workspace seeding, boundary preparation, hazard generation, overlay, population fallback, infrastructure, reporting, and external comparison. Boundary seeding is the main P0 bug. It contains event-specific hardcoded paths and population fallbacks. Split into provider/config, baseline, geometry, overlay, population, and reporting stages. |
| `cli.py` | Large command surface. Needs alignment with the corrected country-specific data model. CLI should require explicit selected countries and should warn/fail when a country lacks valid COD-AB/WorldPop. |
| `stages.py` | Good simple stage definition pattern. Needs output validation hooks after each stage, especially "country/boundary consistency passed". |
| `registry.py` | Useful event/candidate registry layer. Should become the source of normalized event identity and provider IDs. |
| `schemas.py` | Stronger schemas are needed for country-level outputs, scenario labels, and boundary provenance. Current flat admin impact shape allows ISO relabeling to pass silently. |
| `paths.py` | Mostly fine. Needs clearer separation between event workspace, country baseline cache, and per-country boundary/raster products. |

### Providers

| File | Review |
|---|---|
| `providers/gdacs.py` | Critical provider. Should be primary for TC hazard polygons where GDACS ID exists. Current runner bypasses too much of this by building local geometry from CSV. Add tests using GDACS event IDs for the six cases. |
| `providers/jtwc.py` | Useful fallback for tracks/best-track, but raw/synthetic JTWC geometry should not be treated as equivalent to GDACS wind-radii polygons. |
| `providers/ibtracs.py` | Good secondary track/radii source. Should be used for historical validation and cross-checking, not silent replacement of GDACS geometry. |
| `providers/chd.py` | Important comparison adapter. Keep CHD estimates source-specific (`adam`, `gdacs`, `chd`) instead of one max value without scenario context. |
| `providers/hdx.py` | Needs stronger integration into baseline preparation so each ISO3 downloads/loads its own COD-AB and COD-PS. |
| `providers/reliefweb.py` and `reliefweb_download.py` | Useful for SDR/report source discovery. Not a blocker for exposure correctness. |
| `providers/base.py` | Keep; provider abstraction matches EPIC's trait pattern. |

### Hazard And Country Selection

| File | Review |
|---|---|
| `hazard.py` | Should own hazard geometry normalization. Add explicit `geometry_confidence` and `geometry_mode`: `gdacs_wind_radii`, `jtwc_observed_radii`, `synthetic_track_buffer`, etc. |
| `country_detect.py` | Bbox table is useful as an initial candidate detector only. It should not drive final country processing. Replace final selection with actual ADM0 intersection and nearest-country logic. |
| `gdacs_compare.py` | Useful comparison layer, but comparisons must be scenario-aware: GDACS buffer-39 is not directly equivalent to wind-radii exposure. |
| `calibration.py` and `historical.py` | Important next step after fixing country leakage. Do not calibrate on current outputs because duplication/default fallbacks will poison ratios. |

### Baselines

| File | Review |
|---|---|
| `baseline/cod_ab.py` | Should be the only route for boundary acquisition/registration. Enforce ISO3, admin level, P-code prefix, CRS, and ADM0 intersection checks here. |
| `baseline/cod_ps.py` | Needed for official population adjustment. Extend beyond Pacific where reliable COD-PS exists. |
| `baseline/codps_adjust.py` | Good concept. Registry is narrow and keyed by admin1 names. Use P-codes where possible to avoid ambiguous names. |
| `baseline/worldpop.py` | Good direction with 100m/1km logic. The runner currently uses `scripts.validation.worldpop` instead of this adapter in setup. Consolidate to one production WorldPop adapter. |
| `baseline/osm.py` | Useful for infrastructure, but live Overpass should remain a fallback/cache fill, not a required operational dependency. |
| `baseline/registry.py` | Good; needs stronger provenance and freshness fields. |

### Exposure Engine

| File | Review |
|---|---|
| `overlay.py` | The disjoint band logic is right and matches EPIC/validation. Weaknesses: approximate area in EPSG:4326, no admin full area stored, no country guardrail. Use equal-area CRS per region and attach admin total area. |
| `population.py` | Correct general zonal-stat shape. Risks: COD-PS scale factors keyed by `admin_name`; population index keyed only by `admin_pcode`; large-country failures can silently become zero. Use `(iso3, admin_level, admin_pcode)` keys. |
| `buildings.py` | Fine conceptually, but building exposure should be part of the same per-country baseline validation. |
| `infrastructure.py` | Good category structure. Needs per-country source tracking and clearer distinction between OSM live, COD-PS/HDX, and local baseline shapefiles. |
| `confidence.py` | Useful, but currently cannot catch country relabeling or scenario mismatch. Add confidence penalties for synthetic geometry, proximity totals, missing boundaries, and source mismatch. |
| `impact_writer.py` | Writes the flat output that enables mixed-country mistakes. Refactor to country-scoped output while still exporting a flat CSV for analysis. |

### Mapping

| File | Review |
|---|---|
| `map_output.py` | Current legacy map uses the flat exposure GeoJSON and event config assumptions. It has hardcoded country labels only for SLB/FSM and neighbor labels only for SLB/FSM. It will mislead on multi-country runs until exposure rows are country-correct. |
| `map_products.py` | Better product architecture, but it reads the same flat `exposure_admin.geojson`. Once the output is country-scoped, generate full-event, per-country, ADM1, and ADM2 maps separately. |
| `map_config.py` | Mostly fine. Add map profiles for `full_scope`, `country_overview`, `admin1_detail`, and `admin2_detail`. |

### Reporting

| File | Review |
|---|---|
| `report_model.py` | Central model is useful, but it currently flattens selected countries and admin impacts. Needs country sections and scenario-aware source comparisons. |
| `export_markdown.py` | Useful first export. Should print full event, country summaries, national/admin1/admin2 sections, and data gaps per country. |
| `export_excel.py` | Should include separate sheets: event summary, country summary, admin1, admin2, source comparison, data gaps, methodology, QA checks. |
| `export_word.py` | Should use the same country-scoped model and include caveats when geometry is synthetic or proximity-only. |
| `charts.py` | Charts are only as good as report model. Add per-country charts and prevent mixed-country duplicated rows. |
| `narrative.py` | Should not generate confident text from fallback/default scenarios unless data gaps are explicit. |
| `sdr.py` | Secondary for this review. Useful source ingestion, not the current root cause. |

### Package Files

| File | Review |
|---|---|
| `__init__.py`, `__main__.py`, `baseline/__init__.py`, `providers/__init__.py` | Low risk. Keep minimal. |

## Recommended Fix Plan

### Phase 1: Stop Wrong Outputs

1. Add a boundary integrity guard: if loaded admin P-codes do not match ISO3/country expectations, fail the stage.
2. Stop copying one event-level shapefile into every selected country's baseline directory.
3. Remove country duplication from all existing outputs by rerunning only after country-specific baselines are valid.
4. Add tests for "same `admin_pcode` cannot appear under different `iso3` in one run".
5. Mark synthetic/proximity scenarios separately from wind exposure in reports.

### Phase 2: Restore Validated Geometry

1. Use GDACS KML/GeoJSON wind-radii products as primary geometry for the six tests where GDACS IDs exist.
2. Reproduce validation values:
   - Sinlaku: close to 245,354 adjusted in validation, without FSM/GUM/MNP duplication.
   - Fung-Wong PHL: close to 66,107,463 when using GDACS wind radii, not 366,679.
3. Keep GDACS buffer-39 as an external comparison, not the target geometry.

### Phase 3: Country-Specific Reporting

1. Write `country_impacts[]`.
2. Export full-event and per-country maps.
3. Add national/admin1/admin2 sections where possible.
4. Add country-level data gaps when a selected country is in scope but cannot be processed.

### Phase 4: Calibration And Confidence

1. Rebuild six-event validation only after the country/geometry fixes.
2. Compare against GDACS, CHD, ADAM where available, and ground validation for Sinlaku/Maila.
3. Calibrate expected ratios by geometry type:
   - GDACS buffer-39 vs A&A wind-radii exposure
   - GDACS/CHD 34kt vs A&A 34kt
   - field-assessment affected population vs direct wind exposure

## Tests To Add

| Test | Purpose |
|---|---|
| `test_country_boundary_integrity` | A loaded admin feature's P-code/ADM0 must match its ISO3. |
| `test_no_admin_pcode_cross_iso_duplicates` | Same admin P-code cannot appear under multiple ISO3s in one event output. |
| `test_report_country_sections_match_rows` | Country summaries equal the sum of their admin rows. |
| `test_fungwong_validation_regression` | Fung-Wong PHL GDACS-wind-radii run remains near the validated 66.1M estimate. |
| `test_kalmaegi_no_default_population_for_large_country` | Large-country fallback cannot emit default 50,000/100,000 rows. |
| `test_source_comparison_consistency` | A&A source comparison total equals the exported scenario total. |
| `test_proximity_not_in_direct_exposed_total` | Proximity rows are excluded from direct exposure headline unless scenario says otherwise. |
| `test_gdacs_geometry_preferred_when_event_id_exists` | GDACS event ID triggers GDACS hazard geometry before synthetic buffers. |

## Bottom Line

The project is not hardcoded to Maila/Sinlaku results in one obvious single constant, but it is hardcoded structurally in ways that make those two look better than the generalized tests:

- local event configs point to known Maila/Sinlaku assets;
- local census supplements exist for FSM/SLB;
- population fallbacks include FSM/SLB and default values;
- boundary seeding relabels one country's geometry under every configured ISO3;
- maps and reports still assume a primary-country story rather than true full-scope multi-country outputs.

Fixing country-specific baselines and GDACS-first hazard geometry should be treated as blocking before using these outputs operationally.
