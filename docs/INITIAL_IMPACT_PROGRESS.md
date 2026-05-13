# Initial Impact Progress

> Last updated: 13 May 2026

## Reality Check - 13 May 2026

The 6 TC review supersedes the previous operational-readiness note. The current implementation has broad feature coverage and a large passing unit-test baseline, but generated results for the six storm checks show blocking validation issues:

- country leakage in multi-country runs, where one country's admin units can be relabeled under other ISO3s;
- missing country-specific report structure for full scope, national, admin1, admin2, and data-gap sections;
- GDACS wind-radii validation scenarios not consistently selected when a GDACS ID exists;
- unsafe large-country population fallback behavior;
- source comparison totals that can disagree with `initial_impact.json`.

Completed work remains complete as implementation breadth, but operational use is blocked until the new roadmap packages are done:

- `II-HR10.*` country integrity, scenario selection, fallback, and source reconciliation fixes;
- `II-HR11.01`-`II-HR11.04` country-scoped output, reports, exports, and maps;
- `II-HR11.05` six-TC regression validation.

Current planning documents:

- `docs/reviews/6-tc-tests-review.md`
- `docs/modules/initial-impact/14-country-specific-processing.md`
- `docs/modules/initial-impact/15-six-tc-validation-regression.md`

## Reality Check - 12 May 2026

Current implementation is ahead of the early sprint narrative below. The active Initial Impact test baseline is:

```text
pytest tests/test_initial_impact.py tests/test_validation.py tests/test_hardening_hr3_hr5_hr6.py tests/test_report_exports.py tests/test_map_products.py tests/test_hardening_hr9.py -q
350+ passed
```

II-11 (report exports) and II-12 (advanced mapping) are complete with hardening rounds II-HR7 and II-HR8 applied. HR8 adds path traversal prevention, provider failure resilience, registry dedup, CRS validation, and overlay failure tracking.

HR9 adds GDACS impact export population extraction (per-country and per-buffer), CHD/GDACS cross-reference integration, and multi-source comparison in report exports.

Progress notes below retain older sprint-level test counts as historical notes. Treat this reality check, the roadmap, and `docs/reviews/initial-impact-hardening-review-2026-05-11.md` as the current source for next development sequencing.

## Hardening Round 9 - 12 May 2026

GDACS impact population and cross-reference integration:

- **II-HR9.01**: GDACS `export/getimpact` endpoint integration for TC population. Replaced use of `getepisodedata` (which has no population for TCs) with correct API flow: `geteventdata` → follow `impacts[].resource.buffer39` URL → parse `SUMPOP50.0` from datums. Also extracts per-country `POP_AFFECTED` from `country` datum group with `ISO_3DIGIT` keys.
- **II-HR9.02**: Pipeline `_fetch_external_exposure_estimates()` now writes `gdacs.population_country`, `gdacs.population_by_country`, and `gdacs.affected_countries` to `source_comparison.json`. Comparison ratio uses country-specific population for like-for-like comparison.
- **II-HR9.03**: Markdown and Word report exports show per-country GDACS breakdown rows ("GDACS (all countries)" total + "— GDACS: {ISO3}" sub-rows) in the source comparison section.
- **II-HR9.04**: Hardening test suite for GDACS impact parsing (`_parse_impact_population`, `_parse_country_population`), network error resilience, and DBNull/empty response handling.
- **II-HR9.05**: CHD adapter failure resilience tests covering network errors, malformed JSON, and missing storm events.
- **II-HR9.06**: Report model and pipeline edge-case tests for zero-population GDACS, missing country in breakdown, and partial external data scenarios.

### Verified Behaviors

- Maila-SLB: A&A Cell 119,368 vs GDACS SLB-only 60,377 (ratio 1.98) vs GDACS total 414,587. Per-country breakdown: SLB=60,377, PNG=237,023.
- Sinlaku-FSM: A&A Cell 32,836 vs GDACS total 272,944. FSM not in GDACS country breakdown (only MNP=41,579, GUM=166,535). Code handles gracefully by falling back to total.
- Both pipelines run end-to-end without errors.

## Hardening Update - 11 May 2026

Verified hardening fixes:

- HR-0 repo hygiene: generated validation caches and debug scratch scripts are ignored.
- HR-1 contracts and stage integrity: `hazard_geometry.json` and `country_selection.json` now resolve under `data/events/{slug}/impact/`; `completed_with_warnings` is a valid dependency-satisfying stage state; automatable stages are wired into `run-stage`.
- HR-4 dependency direction: COD-PS adjustment logic now lives in the production initial-impact baseline package, with validation importing through a compatibility shim.
- HR-2 and HR-4 confidence hardening were pushed in `fa643a5`: structured data gaps, evidence metadata, graceful fallback behavior, optional CHD/OCHA comparison handling, COD-PS fallback to WorldPop, source disagreement states, and confidence evidence accuracy.
- HR-3, HR-5, and HR-6 were pushed in `a7296f8`: non-Pacific fixtures, geospatial edge-case tests, end-to-end workflow/status tests, and the database sink specification.

All documented Initial Impact hardening rounds `II-HR0.*` through `II-HR6.01` are now complete. Next work should move to implementation follow-up from the database sink spec, operational packaging, or new roadmap items beyond hardening.

## Sprint 1 — Completed

Sprint scope: II-00.* through II-02.* (Contracts, Fixtures, Event Discovery, Activation, Stage Runner, CLI).

### Work Package Status

| ID | Status | Owner | Current note | Last updated |
|---|---|---|---|---|
| II-00.01 | done | — | Package skeleton at `scripts/initial_impact/` | 2026-05-10 |
| II-00.02 | done | — | `schemas.py` with 11 dataclass models and validators | 2026-05-10 |
| II-00.03 | done | — | Fixtures under `tests/fixtures/initial_impact/` | 2026-05-10 |
| II-01.01 | done | — | `providers/base.py` with EventFinder, HazardDataProvider, ProductDiscovery | 2026-05-10 |
| II-01.02 | done | — | `registry.py` with load/save/merge/find | 2026-05-10 |
| II-01.03 | done | — | `providers/gdacs.py` — RSS parse, GeoJSON parse, hazard geometry | 2026-05-10 |
| II-01.04 | done | — | `providers/reliefweb.py` — disaster/report search, product discovery | 2026-05-10 |
| II-01.05 | done | — | Merge by GLIDE, GDACS ID, RW disaster, fuzzy match | 2026-05-10 |
| II-01.06 | done | — | `select-event` CLI creates workspace + event_details.json | 2026-05-10 |
| II-01.07 | done | — | `activate-cell` CLI with A0/A1/A2/SD levels | 2026-05-10 |
| II-02.01 | done | — | `stages.py` with 10 stages, dep checks, status persistence | 2026-05-10 |
| II-02.02 | done | — | `cli.py` with all analyst commands | 2026-05-10 |
| II-03.01 | done | — | Source index initialized on event selection | 2026-05-10 |
| II-03.02 | done | — | `sdr.py`: ReliefWeb SDR download with checksum, manifest, source index append | 2026-05-10 |
| II-04.01 | done | — | `hazard.py`: GDACS product downloader (GeoJSON, KML, CAP, event data) | 2026-05-10 |
| II-04.02 | done | — | `hazard.py`: KML parser — wind radii, cones, track, degenerate filter | 2026-05-10 |
| II-05.01 | done | — | `country_detect.py`: ADM0 bbox intersection with ~80-country lookup table | 2026-05-10 |
| II-05.02 | done | — | Country selection CLI with `--iso3` | 2026-05-10 |
| II-06.01 | done | — | `baseline/registry.py` with register/check/load | 2026-05-10 |
| II-06.02 | done | — | `providers/hdx.py`: HDX dataset search, format preference, COD-level detection | 2026-05-10 |
| II-06.03 | done | — | `baseline/cod_ab.py`: COD-AB download, metadata, field detection | 2026-05-10 |

## Sprint 2 — Completed

Sprint scope: II-03.02, II-04.01–02, II-05.01, II-06.02–03

### Modules Implemented

- **`sdr.py`** — SDR document downloader: actual file download with checksum, skip-existing, failure handling; manifest writer; source index append with deduplication.
- **`hazard.py`** — GDACS product downloader (GeoJSON/KML/CAP/event-data) with source index registration; KML parser with wind-radii classification (34/50/64kt), cone detection, degenerate polygon filtering, track point/segment extraction; `kml_features_to_hazard_geometry()` converter.
- **`country_detect.py`** — ADM0 country detection from hazard bbox using ~80-country lightweight lookup table covering Pacific Islands, East/Southeast Asia, Indian Ocean, Caribbean, Central/North America, and West Africa. Supports metadata hint enrichment and overlap classification (country_contained, hazard_contained, partial).
- **`providers/hdx.py`** — HDX CKAN API search for COD-AB datasets by ISO3. Format preference ranking (GPKG > GDB > SHP > GeoJSON). COD classification level detection (enhanced/standard).
- **`baseline/cod_ab.py`** — COD-AB download and baseline registration. Admin-level field name detection (ADM{level}_EN/PCODE patterns). Metadata normalization and provenance recording.

### CLI Enhancements

- `download-sdr` now actually downloads PDF/document files, computes checksums, writes manifest with report_count, and appends to source_index.json.
- `fetch-geometry` now downloads raw GDACS products (GeoJSON, KML, CAP, event data) and appends them to source_index.json.
- `select-countries` now auto-detects candidate countries from hazard geometry bbox and enriches selection_reasons.
- `prepare-baseline --cod-ab` now searches HDX for COD-AB, picks best format, downloads, writes metadata.json.

## Test Coverage

96 tests across 15 test classes:
- Sprint 1 (61 tests): schemas, paths, providers, registry, stages, CLI workflow, source index, baseline registry
- Sprint 2 (35 tests):
  - TestSDRDownload (6): download, skip-existing, failure handling, manifest, deduplication, CLI workflow
  - TestGDACSHazardProducts (2): product download, partial failure
  - TestKMLParser (7): feature parsing, wind band classification, degenerate filtering, closed linestring conversion, track points, hazard geometry conversion, invalid KML
  - TestCountryDetection (8): FSM detection, multi-country, metadata hints, enrichment, empty bbox, no intersection, overlap classification, CLI integration
  - TestHDXSearch (5): COD-AB search, format preference, fallback, empty, HTTP error
  - TestCODABAdapter (7): download, failure, metadata, write metadata, admin field detection (level 1 & 2), SHP→ZIP format

All tests pass without network access in ~2.2s.

## Files Created

```
scripts/__init__.py
scripts/initial_impact/__init__.py
scripts/initial_impact/__main__.py
scripts/initial_impact/cli.py
scripts/initial_impact/country_detect.py          # Sprint 2
scripts/initial_impact/hazard.py                   # Sprint 2
scripts/initial_impact/paths.py
scripts/initial_impact/registry.py
scripts/initial_impact/schemas.py
scripts/initial_impact/sdr.py                      # Sprint 2
scripts/initial_impact/stages.py
scripts/initial_impact/providers/__init__.py
scripts/initial_impact/providers/base.py
scripts/initial_impact/providers/gdacs.py
scripts/initial_impact/providers/hdx.py            # Sprint 2
scripts/initial_impact/providers/reliefweb.py
scripts/initial_impact/baseline/__init__.py
scripts/initial_impact/baseline/cod_ab.py          # Sprint 2
scripts/initial_impact/baseline/registry.py
tests/conftest.py
tests/test_initial_impact.py
tests/fixtures/initial_impact/README.md
tests/fixtures/initial_impact/gdacs/rss_tc_sample.xml
tests/fixtures/initial_impact/gdacs/geojson_1001270_16.json
tests/fixtures/initial_impact/gdacs/kml_1001270_16.kml     # Sprint 2
tests/fixtures/initial_impact/hdx/cod_ab_fsm_search.json   # Sprint 2
tests/fixtures/initial_impact/reliefweb/disasters_tc_response.json
tests/fixtures/initial_impact/reliefweb/reports_sinlaku_response.json
```

## Sprint 3 — Completed

Sprint scope: II-06.04, II-07.01

### Work Package Status

| ID | Status | Owner | Current note | Last updated |
|---|---|---|---|---|
| II-06.04 | done | — | `overlay.py`: disjoint band computation, admin overlay, exposure CSV/GeoJSON output | 2026-05-11 |
| II-07.01 | done | — | `baseline/worldpop.py`: WorldPop download, constrained/unconstrained fallback, baseline registration | 2026-05-11 |

### Modules Implemented

- **`overlay.py`** — Hazard/admin-boundary overlay with disjoint band computation. Subtracts higher-priority wind bands (64kt, 50kt, 34kt) to avoid double-counting. Intersects admin units with disjoint bands, computes approximate area in km² using latitude-scaled projection. Outputs `exposure_admin.csv` (per-admin-unit band areas) and `exposure_admin.geojson` (intersection geometries as FeatureCollection).
- **`baseline/worldpop.py`** — WorldPop population raster download adapter. Builds URLs for constrained (100m) and unconstrained datasets. Automatic fallback from constrained to unconstrained on download failure. Registers downloaded rasters in baseline index with checksum, source URL, and status tracking. Injectable `http_getter` for testability.

### CLI Enhancements

- `run-overlay` command: Loads hazard geometry, builds disjoint bands, discovers admin boundaries from country selection + COD-AB baseline, runs overlay, writes exposure CSV and GeoJSON.
- Added `rasterio>=1.3` to requirements.txt.

### Path Helpers Added

- `exposure_admin_csv(slug)` → `data/events/{slug}/impact/exposure_admin.csv`
- `exposure_admin_geojson(slug)` → `data/events/{slug}/impact/exposure_admin.geojson`
- `worldpop_dir(iso3)` → `data/baseline/{ISO3}/worldpop/`
- `worldpop_raw_dir(iso3)` → `data/baseline/{ISO3}/worldpop/raw/`
- `worldpop_processed_dir(iso3)` → `data/baseline/{ISO3}/worldpop/processed/`

## Test Coverage

117 tests across 20 test classes:
- Sprint 1 (61 tests): schemas, paths, providers, registry, stages, CLI workflow, source index, baseline registry
- Sprint 2 (35 tests): SDR download, GDACS hazard products, KML parser, country detection, HDX search, COD-AB adapter
- Sprint 3 (21 tests):
  - TestDisjointBands (4): three nested bands, single band, empty geometry, multi-polygon merge
  - TestAdminOverlay (3): band intersection, no intersection, multiple admin units
  - TestExposureOutput (4): CSV output, GeoJSON output, area approximation, no-double-counting end-to-end
  - TestWorldPopAdapter (7): URL construction (constrained/unconstrained), download, skip existing, fallback unconstrained, total failure, metadata
  - TestSprint3Paths (3): exposure CSV path, exposure GeoJSON path, WorldPop directory paths

All 117 tests pass without network access in ~3.0s.

## Files Created

```
scripts/__init__.py
scripts/initial_impact/__init__.py
scripts/initial_impact/__main__.py
scripts/initial_impact/cli.py
scripts/initial_impact/country_detect.py          # Sprint 2
scripts/initial_impact/hazard.py                   # Sprint 2
scripts/initial_impact/impact_writer.py            # Sprint 4
scripts/initial_impact/infrastructure.py           # Sprint 4
scripts/initial_impact/overlay.py                  # Sprint 3
scripts/initial_impact/paths.py
scripts/initial_impact/population.py               # Sprint 4
scripts/initial_impact/registry.py
scripts/initial_impact/schemas.py
scripts/initial_impact/sdr.py                      # Sprint 2
scripts/initial_impact/stages.py
scripts/initial_impact/providers/__init__.py
scripts/initial_impact/providers/base.py
scripts/initial_impact/providers/gdacs.py
scripts/initial_impact/providers/hdx.py            # Sprint 2
scripts/initial_impact/providers/reliefweb.py
scripts/initial_impact/baseline/__init__.py
scripts/initial_impact/baseline/cod_ab.py          # Sprint 2
scripts/initial_impact/baseline/cod_ps.py          # Sprint 4
scripts/initial_impact/baseline/osm.py             # Sprint 4
scripts/initial_impact/baseline/registry.py
scripts/initial_impact/baseline/worldpop.py        # Sprint 3
tests/conftest.py
tests/test_initial_impact.py
tests/fixtures/initial_impact/README.md
tests/fixtures/initial_impact/gdacs/rss_tc_sample.xml
tests/fixtures/initial_impact/gdacs/geojson_1001270_16.json
tests/fixtures/initial_impact/gdacs/kml_1001270_16.kml     # Sprint 2
tests/fixtures/initial_impact/hdx/cod_ab_fsm_search.json   # Sprint 2
tests/fixtures/initial_impact/reliefweb/disasters_tc_response.json
tests/fixtures/initial_impact/reliefweb/reports_sinlaku_response.json
```

## Sprint 4 — Completed

Sprint scope: II-07.02, II-08.01, II-08.02, II-08.03, II-09.01

### Work Package Status

| ID | Status | Owner | Current note | Last updated |
|---|---|---|---|---|
| II-07.02 | done | — | `population.py`: zonal stats with RasterReader/MockRasterReader, cumulative totals | 2026-05-11 |
| II-08.01 | done | — | `baseline/cod_ps.py`: HDX COD-PS search, download, resource classification | 2026-05-11 |
| II-08.02 | done | — | `baseline/osm.py`: Overpass adapter, retry 429/504, local caching, 6 layers | 2026-05-11 |
| II-08.03 | done | — | `infrastructure.py`: point facility counts + road_km per admin/band | 2026-05-11 |
| II-09.01 | done | — | `impact_writer.py`: initial_impact.json + exposure_full.csv writer | 2026-05-11 |

### Modules Implemented

- **`population.py`** — Population exposure via zonal statistics. Groups ExposureRecords by ISO3 for raster reuse. `RasterReader` wraps rasterio for real GeoTIFF zonal sums; `MockRasterReader` uses geometry area × density for testing. Computes exclusive (per-band) and cumulative (running total across bands) population. `merge_population_into_exposure()` produces merged output rows.
- **`baseline/cod_ps.py`** — COD-PS (Common Operational Dataset - Population Statistics) adapter. Searches HDX CKAN API for COD-PS datasets by country. Classifies resources into layers (health, education, populated_places, transportation). Downloads resources with checksum and registers in baseline index. `load_cod_ps_layers()` for later retrieval.
- **`baseline/osm.py`** — OSM Overpass API adapter. Standard queries for 6 layers: health, education, roads, airports, ports, bridges. Retry logic with exponential backoff on 429 (rate limit) and 504 (gateway timeout). Local JSON caching per event to avoid re-querying. `bbox_from_hazard_geometry()` for automatic bbox extraction. `extract_features()` with deduplication.
- **`infrastructure.py`** — Infrastructure exposure engine. Counts point features (health, education, airports, ports, bridges) within each admin/band intersection geometry using Shapely `contains()`. Computes road_km by clipping LineString geometries to band polygons with latitude-corrected length. `features_from_osm_elements()` converts raw Overpass output to typed `InfraFeature` objects.
- **`impact_writer.py`** — Consolidated output writer. `write_initial_impact()` produces `initial_impact.json` with version, event metadata, summary (totals), and per-admin impacts (area, population, infrastructure). `write_full_exposure_csv()` produces `exposure_full.csv` with all columns.

### CLI Enhancements

- `run-exposure` command: loads hazard geometry, re-runs overlay for intersection geometries, computes population exposure (with WorldPop raster or graceful fallback), queries OSM for infrastructure, writes `initial_impact.json` and `exposure_full.csv`.
- Flags: `--skip-population`, `--skip-infrastructure` for selective analysis.

### Test Coverage

153 tests across 25 test classes:
- Sprint 1 (61 tests): schemas, paths, providers, registry, stages, CLI workflow, source index, baseline registry
- Sprint 2 (35 tests): SDR download, GDACS hazard products, KML parser, country detection, HDX search, COD-AB adapter
- Sprint 3 (21 tests): disjoint bands, admin overlay, exposure output, WorldPop adapter, Sprint 3 paths
- Sprint 4 (25 tests):
  - TestPopulationExposure (4): mock raster, no raster, cumulative calculation, merge helper
  - TestCODPS (5): classify health/education/transportation/unknown, search with mock, download with mock
  - TestOSMOverpass (6): query success, invalid layer, caching, extract features, deduplication, bbox extraction
  - TestInfrastructureExposure (3): point counts, road km, OSM element conversion
  - TestImpactWriter (4): basic JSON output, with population, with infrastructure, full CSV
  - TestCLIRunExposure (2): no overlay error, mock end-to-end

All 153 tests pass without network access in ~3.4s.

### Files Created (Sprint 4)

```
scripts/initial_impact/population.py               # II-07.02
scripts/initial_impact/infrastructure.py           # II-08.03
scripts/initial_impact/impact_writer.py            # II-09.01
scripts/initial_impact/baseline/cod_ps.py          # II-08.01
scripts/initial_impact/baseline/osm.py             # II-08.02
```

## Sprint 5 — Completed

Sprint scope: II-07.04, II-10.02, plus validation-derived improvements to population pipeline.

### Work Package Status

| ID | Status | Owner | Current note | Last updated |
|---|---|---|---|---|
| II-07.04 | done | — | WorldPop R2025A with smart 100m/1km resolution selection; SIDS-aware auto-tier | 2026-05-11 |
| II-07.05 | done | — | COD-PS dasymetric population adjustment in production pipeline | 2026-05-11 |
| II-10.02 | done | — | Validation against GDACS for SINLAKU-26 and FUNG-WONG-25; results in `docs/VALIDATION_RESULTS.md` | 2026-05-11 |

### Modules Implemented / Upgraded

- **`baseline/worldpop.py`** (UPGRADED) — Added R2025A URL templates for both 100m and 1km constrained rasters. Smart resolution selection via `SIDS_PREFER_100M` set (FSM, MHL, PLW, GUM, MNP, etc. get 100m; larger countries get 1km). 3-step fallback chain: 100m → 1km → unconstrained. `_resolve_resolution()` maps `"auto"` to the correct tier per country. Default year changed from 2020 to 2025.
- **`population.py`** (UPGRADED) — `RasterReader` now clips input geometries to raster footprint (avoids rasterio errors on out-of-bounds geometry) and uses `all_touched=True` to capture pixels on atoll/islet edges. `compute_population_exposure()` now performs two-pass COD-PS dasymetric adjustment: Pass 1 collects raw admin1 totals, `compute_scale_factors()` derives per-admin1 factors from census data, Pass 2 applies factors to each band×admin intersection. New `apply_codps` parameter (default True) can be disabled.

### Validation Pipeline (scripts/validation/)

Built a standalone validation pipeline that proved the methodology before production integration:

- **`validation/worldpop.py`** — R2025A raster download with SIDS 100m preference, local caching, footprint-aware `PopulationRaster`.
- **`validation/cod_ps.py`** — COD-PS census registry (FSM, GUM, MNP, MHL, PLW) with `compute_scale_factors()` and factor clamping [0.5, 10.0].
- **`validation/boundaries.py`** — geoBoundaries API loader with SIDS-specific 0.0001° simplification tolerance (vs 0.001° for larger countries).
- **`validation/exposure.py`** — Two-pass exposure with COD-PS integration.
- **`validation/compare.py`** — GDACS comparison with country auto-detection and per-event result output.

### Validation Results

Two events validated (full results in [`docs/VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md)):

| Event | GDACS Impact | A&A Cell | Ratio | Assessment |
|---|---:|---:|---:|---|
| SINLAKU-26 (FSM/GUM/MNP) | 272,944 | 245,354 | 0.899 | Excellent — within 10% |
| FUNG-WONG-25 (PHL) | 192,819,582 | 66,107,463 | 0.343 | Expected — GDACS uses larger circular buffer |

Key validation findings:
- WorldPop 100m + COD-PS adjustment brings Chuuk from 22,664 → 33,074 (vs census 33,885)
- SIDS boundary simplification at 0.0001° preserves atoll geometry (0.001° lost 1.9%)
- COD-PS factors: Yap=1.309, Chuuk=1.459, Pohnpei=0.712, Kosrae=0.722
- Large countries (PHL) work well at 1km without COD-PS correction

### CLI Enhancements

- `run-exposure --worldpop-resolution auto|100m|1km` — Override resolution for all countries in the event.
- `run-exposure --no-codps` — Disable COD-PS dasymetric adjustment.

### Test Coverage

201 tests across all modules:
- Sprint 1–4 (153 tests): initial_impact module
- Validation (48 tests): worldpop download/caching, boundaries, COD-PS factors, exposure pipeline, GDACS comparison

All 201 tests pass without network access in ~7.9s.

## Next Sprint (Sprint 6) — Planned

Focus: II-07.05 spec formalization, II-09.02, II-09.04

1. **Confidence and data-gap scoring** (II-09.02) — Score based on population data recency, wind radii uncertainty, admin boundary quality, COD-PS availability.
2. **GDACS exposure comparison adapter** (II-09.04) — Fetch GDACS impact estimates and compare against A&A Cell calculations (port `validation/compare.py` patterns).
3. **GDACS historical TC event collector** (II-10.01) — Collect all Pacific TC events from May 2025–May 2026 for validation dataset.

## Research Phase — Completed (12 May 2026)

Feasibility research for historical exposure collection and A&A Cell's own exposure model.

### Sources Assessed

| Source | Access | Verdict |
|---|---|---|
| WorldPop 100m constrained | ✅ Public HTTP, CC-BY 4.0 | **PRIMARY** — base population layer |
| GDACS API | ✅ Public, no auth | **PRIMARY** — hazard geometry + validation |
| JTWC best-track | ✅ Public download | **SECONDARY** — used via GDACS ingestion |
| NASA GPM/IMERG | ✅ Free Earthdata registration | **FUTURE** — rainfall/flood extension |
| PDC DisasterAWARE | ❌ HTTP 403 on all endpoints | **EXCLUDED** — needs partner agreement |
| WFP ADAM | ❌ No public API found | **EXCLUDED** — internal WFP platform |
| EPIC codebase | ✅ In `external_research/epic/` | **REFERENCE** — methodology guide |

### Key Findings

- **EPIC methodology confirmed:** WorldPop 100m constrained → GDACS wind radii polygons → HDX COD-AB → zonal statistics → per-admin exposure by band. This is exactly the approach A&A Cell should implement in Python.
- **GDACS provides both hazard geometry AND impact estimates** — wind radii polygons for our calculation plus their own population estimates for validation.
- **WorldPop 100m constrained available for all countries** including Pacific Islands. REST API at `worldpop.org/rest/data` for metadata, direct HTTP download for rasters.
- **JTWC best-track data** is already ingested by GDACS — no need to parse raw JTWC files separately.
- **NASA IMERG** is useful for rainfall/flood extension but not needed for initial wind-based exposure model.
- **PDC and ADAM** are not accessible without formal partnerships. Excluded from automated collection.

### Detailed Spec

Full feasibility assessment, data architecture, and implementation plan: [`docs/modules/initial-impact/10-historical-exposure-model.md`](docs/modules/initial-impact/10-historical-exposure-model.md)

## CLI Reference

```bash
python -m scripts.initial_impact.cli list-stages
python -m scripts.initial_impact.cli discover-events --hazard TC --provider gdacs,reliefweb
python -m scripts.initial_impact.cli select-event --candidate-id CAND-... --slug sinlaku-fsm
python -m scripts.initial_impact.cli activate-cell sinlaku-fsm --level A1
python -m scripts.initial_impact.cli download-sdr sinlaku-fsm
python -m scripts.initial_impact.cli fetch-geometry sinlaku-fsm
python -m scripts.initial_impact.cli select-countries sinlaku-fsm --iso3 FSM --admin-level ADM2
python -m scripts.initial_impact.cli prepare-baseline --event sinlaku-fsm --cod-ab --cod-ps
python -m scripts.initial_impact.cli check-baseline --event sinlaku-fsm
python -m scripts.initial_impact.cli run-overlay sinlaku-fsm --admin-level 1
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm --skip-infrastructure
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm --worldpop-resolution 100m
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm --no-codps
python -m scripts.initial_impact.cli status sinlaku-fsm
python -m scripts.initial_impact.cli run-stage sinlaku-fsm 07-run-exposure
```

## Sprint 6 — Completed

Sprint scope: II-09.02, II-09.04, II-10.01 (Confidence scoring, GDACS comparison adapter, Historical TC collector).

### Work Package Status

| ID | Status | Owner | Current note | Last updated |
|---|---|---|---|---|
| II-09.02 | done | — | `confidence.py` — weighted multi-factor confidence scoring with data gap detection | 2026-05-11 |
| II-09.04 | done | — | `gdacs_compare.py` — GDACS exposure comparison adapter with source_comparison.json output | 2026-05-11 |
| II-10.01 | done | — | `historical.py` — Historical TC collector for GDACS Pacific events with CLI subcommand | 2026-05-11 |

### Modules Implemented

- **`confidence.py`** (NEW) — Weighted multi-factor confidence scoring for initial impact estimates. Five factors: geometry_type (0.25), population_data (0.25), admin_boundaries (0.20), infrastructure (0.15), codps_adjustment (0.15). Score maps to levels: high (≥0.80), medium (≥0.45), low (<0.45). Data gap detection for: forecast-only geometry, missing population, outdated rasters, missing infrastructure, SIDS without COD-PS. Source disagreement scoring from AA/GDACS ratio: low (0.7–1.5), medium (0.4–2.5), high (outside). `ConfidenceResult.to_dict()` for JSON serialization.
- **`gdacs_compare.py`** (NEW) — GDACS exposure comparison adapter. `fetch_gdacs_impact()` retrieves population estimates from GDACS event API. `compare_with_gdacs()` computes side-by-side metrics: ratio, absolute/relative difference, per-band and per-country breakdowns. `write_comparison()` produces `source_comparison.json` alongside `initial_impact.json`. `GDACSComparison` dataclass with full serialization.
- **`historical.py`** (NEW) — Historical TC event collector. `collect_historical_events()` queries GDACS API for past TC events, downloads event data, episode data, geometry, and impact estimates per event. Pacific bbox filter with dateline-crossing longitude normalization. Outputs `historical_events.json` index and per-event directories under `data/events/_historical/`.
- **`impact_writer.py`** (UPGRADED) — Now accepts `confidence_result` parameter. Version bumped from "1.0" to "1.1". Confidence block included in `initial_impact.json` output when provided.

### CLI Enhancements

- `run-exposure` now automatically computes confidence scoring and includes it in `initial_impact.json`.
- `compare-gdacs` new subcommand: compares A&A Cell exposure against GDACS estimates. Requires `--gdacs-event-id`. Reads existing `initial_impact.json`, fetches GDACS data, writes `source_comparison.json`.
- `collect-historical` new subcommand: collects historical TC events from GDACS. Options: `--from-date`, `--to-date`, `--region` (pacific|all), `--delay`, `--output-dir`.

### Test Coverage

172 tests across 28 test classes:
- Sprint 1–5 (153 tests): All previous tests
- Sprint 6 (19 tests):
  - TestConfidenceScoring (9): high/medium/low confidence levels, forecast gap, source disagreement (low/high), SIDS COD-PS gap, to_dict, integration with impact_writer
  - TestGDACSCompare (5): mock comparison, zero population, fetch failure, write_comparison, to_dict
  - TestHistoricalCollector (5): collect events, event files written, Pacific filter, API failure, event list parsing

All 172 tests pass without network access in ~4s.

### Files Created (Sprint 6)

```
scripts/initial_impact/confidence.py               # II-09.02
scripts/initial_impact/gdacs_compare.py            # II-09.04
scripts/initial_impact/historical.py               # II-10.01
```

### CLI Usage (Sprint 6 commands)

```bash
# Run exposure with automatic confidence scoring
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm

# Compare with GDACS estimates
python -m scripts.initial_impact.cli compare-gdacs sinlaku-fsm --gdacs-event-id 1001270

# Collect historical Pacific TC events
python -m scripts.initial_impact.cli collect-historical --from-date 2020-01-01 --to-date 2024-12-31
python -m scripts.initial_impact.cli collect-historical --from-date 2023-01-01 --to-date 2024-12-31 --region all
```

## Sprint 7 — Completed

**Date**: 2026-05-11

### Roadmap Items

| ID | Title | Status |
|---|---|---|
| II-07.03 | Building exposure | done |
| II-09.03 | Map output profile | done |
| II-10.03 | Confidence calibration from historical data | done |

### What Was Done

**II-07.03 — Building Exposure**
- Created `scripts/initial_impact/buildings.py` with `BuildingExposure` dataclass, `compute_building_exposure()`, `build_buildings_url()`, and `download_building_raster()`.
- Uses WorldPop building count rasters (100m PIB) with same zonal-stats pattern as population but without COD-PS adjustment.
- Integrated building columns into `impact_writer.py`: JSON output includes `buildings_by_band`, `buildings_total`, and `total_buildings_exposed` in summary; CSV includes `buildings_wind_64kt/50kt/34kt` and `buildings_total` columns.
- Added `--skip-buildings` CLI flag to `run-exposure`.

**II-09.03 — Map Output**
- Created `scripts/initial_impact/map_output.py` with `generate_impact_map()`.
- Renders wind radii bands (64kt/50kt/34kt), TC track, admin boundaries coloured by max wind band, auto-zoom, legend, and subtitle with summary stats.
- Output to `output/{slug}/maps/initial_impact.png` via matplotlib Agg backend.
- Added `make-map` CLI subcommand with `--dpi`, `--output`, `--title` options.

**II-10.03 — Confidence Calibration**
- Created `scripts/initial_impact/calibration.py` with `CalibrationResult` dataclass, `compute_calibration()`, `write_calibration()`, `load_calibration()`, and `apply_calibration_to_confidence()`.
- Computes geometric mean of AA/GDACS ratios from historical events (minimum 3 required).
- Supports SIDS vs non-SIDS category-specific factors.
- Added `calibrate` CLI subcommand.

### Test Coverage

- 193 tests passing (~6s)
- Sprint 7 (21 tests):
  - `TestBuildingExposure` (8 tests): mock raster computation, no-raster graceful handling, multi-ISO3, URL builder, dataclass, writer/CSV integration
  - `TestMapOutput` (5 tests): no-data handling, PNG generation, wind radii rendering, band colours, CLI command registration
  - `TestCalibration` (8 tests): no data, insufficient data, sufficient data, geometric mean, write/load round-trip, confidence adjustment, to_dict, SIDS category factors

### Files Created (Sprint 7)

```
scripts/initial_impact/buildings.py                 # II-07.03
scripts/initial_impact/map_output.py                # II-09.03
scripts/initial_impact/calibration.py               # II-10.03
```

### Files Modified (Sprint 7)

```
scripts/initial_impact/impact_writer.py             # Building columns in JSON + CSV
scripts/initial_impact/cli.py                       # --skip-buildings, make-map, calibrate
```

### CLI Usage (Sprint 7 commands)

```bash
# Run exposure including building counts
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm

# Skip building exposure
python -m scripts.initial_impact.cli run-exposure sinlaku-fsm --skip-buildings

# Generate impact map
python -m scripts.initial_impact.cli make-map sinlaku-fsm
python -m scripts.initial_impact.cli make-map sinlaku-fsm --dpi 300 --title "Custom Title"

# Compute calibration from historical data
python -m scripts.initial_impact.cli calibrate
python -m scripts.initial_impact.cli calibrate --historical-dir data/events/_historical
```

### Documentation Updates

- Renamed all text references from "OCHA-DAP" to "OCHA CHD" across 7 documentation files (13 occurrences). GitHub URLs/repo paths unchanged since they're real repository identifiers.

---

## Sprint 8: External Data Source Adapters

**Goal**: Add three external data providers (CHD, IBTrACS, JTWC/ATCF) and corresponding CLI commands for cross-referencing and validation.

### New Modules

| File | Purpose |
|------|---------|
| `scripts/initial_impact/providers/chd.py` | OCHA CHD storm exposure adapter (harmonised ADAM/GDACS/CHD estimates) |
| `scripts/initial_impact/providers/ibtracs.py` | IBTrACS v04r01 historical best-track adapter (canonical storm IDs, tracks, intensity) |
| `scripts/initial_impact/providers/jtwc.py` | JTWC/ATCF provider (wind radii by quadrant, real-time geometry) |

### Key Capabilities

**CHD Adapter** (`providers/chd.py`):
- Fetches public harmonised exposure estimates from OCHA CHD dashboard
- Country-level and admin-1 level lookups
- Multi-source comparison (ADAM vs GDACS vs CHD estimates)
- `fetch_chd_exposure()`, `lookup_storm()`, `get_storm_summary()`, `write_chd_comparison()`

**IBTrACS Adapter** (`providers/ibtracs.py`):
- Parses IBTrACS CSV (multi-row-per-storm format with header + units row)
- Supports multiple datasets: last3years, since1980, all, basin-specific
- Storm properties: max_wind, min_pressure, SSHS category, landfall detection
- GeoJSON track export: `track_as_geojson` property
- `fetch_ibtracs_storms()`, `lookup_storm_by_gdacs_event()`, `write_ibtracs_data()`

**JTWC/ATCF Provider** (`providers/jtwc.py`):
- Parses ATCF b-deck format (comma-delimited, multiple radii lines per time)
- Wind radii at 34/50/64 kt thresholds by quadrant (NE/SE/SW/NW in nautical miles)
- Quadrant-to-polygon geometry conversion for wind footprint mapping
- Implements `EventFinder` and `HazardDataProvider` interfaces
- `parse_atcf_data()`, `fetch_atcf_bdeck()`, `write_atcf_data()`
- `_radii_to_polygon()` — quadrant wind radii → approximate GeoJSON polygon

### CLI Commands (Sprint 8)

```bash
# Fetch CHD exposure estimates for an event
python -m scripts.initial_impact.cli fetch-chd sinlaku-fsm --event-id 1000123
python -m scripts.initial_impact.cli fetch-chd sinlaku-fsm --name SINLAKU --season 2024

# Fetch IBTrACS best-track
python -m scripts.initial_impact.cli fetch-ibtracs sinlaku-fsm --sid WP012024
python -m scripts.initial_impact.cli fetch-ibtracs sinlaku-fsm --name SINLAKU --dataset last3years

# Fetch JTWC/ATCF best-track with wind radii
python -m scripts.initial_impact.cli fetch-jtwc sinlaku-fsm --atcf-id WP012024
```

### Test Coverage

27 new tests across 3 test classes:
- `TestCHDAdapter`: record parsing, null handling, lookup filtering, summary aggregation, file output
- `TestIBTrACSAdapter`: CSV parsing, storm properties, GeoJSON, filtering, file output
- `TestJTWCProvider`: ATCF parsing, wind radii, coordinate parsing, polygon generation, event finder

**Total tests: 220** (up from 193 in Sprint 7).

---

## Sprint 9 — Report Exports (II-11.01–05) — Completed 12 May 2026

Sprint scope: II-11.* (Report data model, Markdown, Excel, Word exports, CLI integration).

### Files Created

| File | Roadmap ID | Purpose |
|---|---|---|
| `scripts/initial_impact/report_model.py` | II-11.01 | Dataclass-based report model (`InitialImpactReport`, `build_report(slug)`) |
| `scripts/initial_impact/export_markdown.py` | II-11.02 | Markdown narrative export with 9 sections |
| `scripts/initial_impact/export_excel.py` | II-11.03 | Excel workbook with 6 sheets |
| `scripts/initial_impact/export_word.py` | II-11.04 | Word document with embedded map |
| `tests/test_report_exports.py` | II-11.05 | 23 fixture-based tests |

### Key Design Decisions

- Report model reads `initial_impact.json` (required) plus optional files (source_index.json, SDR manifest, source_comparison.json, confidence/data_gaps).
- Markdown is the canonical narrative source — Excel and Word derive from the same model.
- All three formats reconcile on event metadata, population totals, infrastructure totals, confidence, data gaps, and source list.
- Missing optional products handled gracefully: Word exports without map, Excel without infrastructure, Markdown without SDR.
- CLI: `run-stage 09-export-report` and `export-report` command.

### Test Coverage

23 new tests across 5 test classes:
- `TestReportModel`: build_report, event metadata, headline totals, admin exposure, priority sorting, key messages, methodology, data gaps, source list, missing impact error, missing map warning
- `TestMarkdownExport`: file creation, required headings, population figures
- `TestExcelExport`: file creation, sheet names, admin row count, opens without errors
- `TestWordExport`: file creation, opens with docx, missing map still exports
- `TestTotalsReconciliation`: totals match across formats, admin row count matches JSON

**Total tests: 243** (up from 220 in Sprint 8).

---

## Sprint 10 — Advanced Mapping (II-12.01–08) — Completed 12 May 2026

Sprint scope: II-12.* (Map config, 6 map product generators, manifest, CLI integration).

### Files Created

| File | Roadmap ID | Purpose |
|---|---|---|
| `scripts/initial_impact/map_config.py` | II-12.01 | `MapProfile` dataclass, SSHS colors, wind category thresholds, choropleth bins, basemap provider aliases |
| `scripts/initial_impact/map_products.py` | II-12.02–07 | 6 map generators: overview (M01), exposure (M02), track (M03), infrastructure (M04), confidence (M05), inset (M06) |
| `tests/test_map_products.py` | II-12.08 | 25 fixture-based tests |

### Files Modified

| File | Changes |
|---|---|
| `scripts/initial_impact/map_output.py` | Added `generate_advanced_maps()` orchestrator, `_write_map_manifest()`, re-exports from `map_config` |
| `scripts/initial_impact/cli.py` | Extended `make-map` parser with `--products`, `--basemap`, `--no-basemap`, `--format` |

### Key Design Decisions

- Learned from Sinlaku and Maila mapping modules: SSHS pairwise track segments, 00Z emphasis (s=60 vs 18), peak star marker, white-halo labels, wind radii circles.
- CRS: EPSG:4326 throughout, DPI default 300 for print quality.
- `generate_all_maps()` accepts `profile_overrides` dict for per-product style customization.
- Legacy `generate_impact_map()` preserved unchanged for backward compatibility.
- Map manifest (`map_manifest.json`) lists all generated products with filenames and timestamps.
- Legacy `initial_impact.png` alias auto-created from overview map for existing report embed paths.

### Test Coverage

25 new tests across 10 test classes:
- `TestMapConfig`: profiles present, required fields, wind thresholds, basemap aliases, unknown profile, SSHS colors, choropleth bins, band colors
- `TestOverviewMap`: creates PNG, correct filename
- `TestExposureMap`: creates PNG, returns None without GeoJSON
- `TestTrackMap`: creates PNG, returns None without track, SSHS categories detected
- `TestInfrastructureMap`: creates PNG, returns None without data
- `TestConfidenceMap`: creates PNG
- `TestInsetMap`: creates PNG
- `TestAllProducts`: generates all products, generates subset
- `TestMapManifest`: writes manifest, contains filenames
- `TestBackwardCompat`: legacy generate_impact_map, band_colors importable from map_output

**Total tests: 268** (up from 243 in Sprint 9).

---

## Hardening Round 7 (II-HR7) — Completed 12 May 2026

Code review of II-11 and II-12 identified 26 issues. Fixes applied:

### Critical (1 fixed)
- `generate_advanced_maps()` mutated global `MAP_PROFILES` dict entries in-place via `profile.basemap = ...`. Replaced with `dataclasses.replace()` copies passed as `profile_overrides`.

### High (6 fixed)
- Removed unused `import csv` from `report_model.py`.
- Removed unused `WD_ALIGN_PARAGRAPH` and `qn` imports from `export_word.py`.
- Guarded peak star marker with `max(winds) > 0` to prevent misleading 0 kt peak annotation.
- Filtered zero-coordinate track points in `_draw_track_basic` and `_draw_track_sshs`.
- Converted absolute map PNG path to relative filename in Markdown image reference.
- Wrapped `doc.add_picture()` in try/except in `export_word.py` for corrupt PNG resilience.

### Medium (5 fixed)
- Removed unused `datetime` import from `export_markdown.py`.
- Removed unused `field` and `Any` imports from `map_config.py`.
- Fixed substring matching bug in confidence dedup (`text in g.message` → `text == g.message`).
- Changed undocumented `"available"` state to documented `"matched"` in source comparison.
- Removed redundant if/else branch in `generate_all_maps` (inset vs other — identical code).
- Wired `profile_overrides` parameter through `generate_all_maps` signature.

### Deferred (low risk)
- `_plot_polygon`/`_plot_geometry` duplication between `map_output.py` and `map_products.py` — deferred to avoid refactoring risk.
- `_auto_width` potential slowness on large Excel sheets — acceptable for current data volumes.
- Inline `INFRA_STYLES` dict and magic number 30 for `max_labels` — cosmetic, no functional impact.

**All 48 tests pass (23 report + 25 map). Zero regressions.**

**Running total: 302 (core) + 48 (report + map) = 350 tests.**

## Hardening Round 8 (II-HR8) — Completed 12 May 2026

Security and resilience hardening of core pipeline modules (paths, cli, registry, overlay, population).

### Critical (1 fixed)
- **Path traversal prevention**: Added `_validate_slug()` and `_validate_iso3()` in `paths.py` with regex guards (`^[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}$` and `^[A-Za-z]{3}$`). Applied to all path constructors (`event_dir`, `sdr_dir`, `output_maps_dir`, `output_reports_dir`, `baseline_dir`).

### High (2 fixed)
- **Provider failure resilience**: `cmd_discover_events()` now aggregates errors and returns exit code 1 when all providers fail with zero candidates discovered.
- **Registry deduplication**: Added `_append_provider_record()` helper in `merge_record_into_candidates()` that deduplicates by `(provider_name, provider_event_id)` tuple before appending.

### Medium (3 fixed)
- **CRS validation warning**: `RasterReader.__init__()` logs a warning if the raster CRS is not EPSG:4326.
- **Overlay failure tracking**: `overlay_admin_with_bands()` now counts intersection failures and logs a summary warning at completion.
- **Unused import cleanup**: Removed dead `import json` from `cli.py`.

### Deferred (low priority, acceptable risk)
- Missing type hints on public API functions — cosmetic, no runtime impact.
- SDR download checksum validation — network reliability, not security.
- Missing docstrings in overlay.py, population.py, infrastructure.py — code is clear.
- Env var validation for API URLs — all URLs are hardcoded constants, not env-controlled.
- CSV column order validation in impact_writer.py — columns are defined as constants.
- Hardcoded confidence weights — acceptable for current maturity.
- No stage execution time logging — operational convenience, not correctness.

**All 350 tests pass. Zero regressions.**
