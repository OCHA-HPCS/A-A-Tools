# Initial Impact Module Spec

> Last updated: 10 May 2026

## Purpose

Build the first dynamic analytics module for A-A-Tools: a Python initial-impact worker that can take cyclone event details, discover or fetch hazard geometry, identify selected impacted countries, download required geospatial reference data, estimate exposure, and write structured outputs for maps, dashboards, SDR, and future A&A Cell Activation APIs.

This module is the first practical implementation step from `docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`.

Detailed developer specs for each roadmap area are stored in `docs/modules/initial-impact/`:

- `00-contracts-fixtures.md`
- `01-event-discovery-activation.md`
- `02-stage-runner-cli.md`
- `03-sdr-source-index.md`
- `04-hazard-geometry.md`
- `05-country-selection.md`
- `06-baseline-admin-overlay.md`
- `07-population-buildings.md`
- `08-infrastructure-exposure.md`
- `09-impact-products-confidence.md`

## Architecture Decision

Use Python first, not Rust first.

EPIC is written in Rust and has useful architecture and geospatial methods, but A-A-Tools should not directly become a Rust-first project yet. The current repo already has working Python analytics, mapping, IDA, affected-population, spreadsheet, and document workflows. The fastest path is to prototype the initial-impact contracts in Python, validate them on real cyclone cases, then decide whether the hot geospatial overlay engine should later be replaced by or supplemented with Rust.

Decision:

```text
A-A-Tools stays the incubation repo.
Initial impact starts as a Python package.
EPIC remains a reference implementation under external_research/epic.
Rust is deferred until schemas, outputs, and workflows are stable.
```

Rust remains a good future option for:

- repeated high-volume raster/vector overlays;
- tile serving;
- very large WorldPop/building raster zonal stats;
- production-grade geospatial API services.

## Scope

The initial-impact module covers:

- user-provided event details;
- multi-source event discovery and direct event lookup;
- event candidate merging across GDACS, ReliefWeb, WFP ADAM, JTWC/ATCF, IBTrACS, and national/RSMC sources where available;
- event folder creation when a candidate is selected for analysis;
- ReliefWeb SDR download into the event folder structure, following the Sinlaku/Maila workflow;
- GDACS KML/GeoJSON hazard geometry parsing as the first geometry adapter;
- forecast, observed, and best-track geometry modes;
- candidate affected-country detection;
- operator-selected countries for detailed processing;
- baseline data preparation for selected countries, starting with HDX COD-AB and COD-PS;
- WorldPop population and building-count raster exposure;
- OSM/COD-PS infrastructure exposure;
- admin-level impact estimates;
- source disagreement and confidence flags;
- JSON/CSV outputs for downstream mapping and analysis.

Out of scope for this module:

- final Situation Analysis prose generation;
- full activation API platform;
- full partner upload workflow;
- IDA/KoBo processing, except as later downstream evidence;
- automatic severity finalization.

## Proposed Package

```text
scripts/initial_impact/
  __init__.py
  cli.py
  schemas.py
  stages.py
  providers/
    __init__.py
    base.py
    gdacs.py
    reliefweb.py
    adam.py
    jtwc.py
    ibtracs.py
    rsmc.py
  baseline/
    __init__.py
    registry.py
    hdx.py
    cod_ab.py
    cod_ps.py
    worldpop.py
    osm.py
    validate.py
  event_finder.py
  event_registry.py
  sdr.py
  gdacs_geometry.py
  country_selection.py
  raster_exposure.py
  infrastructure.py
  exposure_engine.py
  confidence.py
  outputs.py
```

## CLI

The CLI must support both full runs and small staged commands. Non-technical analysts should be able to run one stage at a time after an event is selected and the A&A Cell is activated, check outputs, and rerun failed stages without editing Python.

Minimum analyst commands:

```bash
python scripts/initial_impact/cli.py list-stages
python scripts/initial_impact/cli.py discover-events --hazard TC --provider all
python scripts/initial_impact/cli.py select-event --candidate-id CAND-... --slug sinlaku-fsm
python scripts/initial_impact/cli.py activate-cell sinlaku-fsm --level A1
python scripts/initial_impact/cli.py download-sdr sinlaku-fsm
python scripts/initial_impact/cli.py fetch-geometry sinlaku-fsm
python scripts/initial_impact/cli.py select-countries sinlaku-fsm --iso3 FSM,GUM,MNP --admin-level ADM2
python scripts/initial_impact/cli.py prepare-baseline --event sinlaku-fsm --cod-ab --cod-ps
python scripts/initial_impact/cli.py check-baseline --event sinlaku-fsm
python scripts/initial_impact/cli.py run-exposure sinlaku-fsm
python scripts/initial_impact/cli.py make-map sinlaku-fsm
python scripts/initial_impact/cli.py run-stage sinlaku-fsm 05-exposure
python scripts/initial_impact/cli.py status sinlaku-fsm
```

Later, these can route into a platform worker or API service.

### Stage Rules

Every stage should be:

1. Idempotent: rerunning a stage should update or skip existing outputs safely.
2. Inspectable: each stage writes a small status JSON and human-readable log.
3. Non-destructive: stages do not delete analyst edits unless `--replace` is explicit.
4. Dry-run capable: download stages support `--dry-run` to show source URLs and target paths.
5. Analyst-friendly: commands accept ISO3, event slug, provider names, and simple CSV/JSON files.
6. Modular: adding a new baseline source should not require changing event discovery or exposure logic.

### Analyst Stage Flow

| Stage | Command | Main output |
|---|---|---|
| A0 | `discover-events --hazard TC --provider all` | `data/events/_registry/candidates.json` |
| A0 | `select-event --candidate-id ... --slug ...` | event folders and `event_details.json` |
| A1 | `activate-cell {slug} --level A1` | `activation.json` and stage checklist |
| A1 | `download-sdr {slug}` | `data/sdr/{slug}/manifest.json` and source index records |
| A1 | `fetch-geometry {slug}` | `hazard_geometry.json` |
| A1 | `select-countries {slug} --iso3 ...` | `country_selection.json` |
| A1 | `prepare-baseline --event {slug} --cod-ab --cod-ps` | selected-country baseline cache |
| A1 | `run-exposure {slug}` | `exposure_admin.csv` |
| A1/A2 | `make-map {slug}` | `output/{slug}/maps/initial_impact.png` |

Baseline pre-caching is optional for high-risk countries:

```bash
python scripts/initial_impact/cli.py prepare-baseline --iso3 FSM --cod-ab --cod-ps
python scripts/initial_impact/cli.py check-baseline --iso3 FSM
```

## Baseline Data Modules

Baseline data is its own module family. The event pipeline should request baselines through a registry after the event is selected and impacted countries are confirmed, instead of hardcoding HDX, COD, WorldPop, or OSM logic inside the exposure engine.

### Baseline Sources

| Module | First source | Purpose | Required in MVP |
|---|---|---|---:|
| `baseline.cod_ab` | HDX COD-AB | Admin boundaries and PCodes | Yes |
| `baseline.cod_ps` | HDX COD-PS | Health, education, roads, airports, ports, bridges where available | Yes |
| `baseline.worldpop` | WorldPop | Population raster exposure | Yes |
| `baseline.osm` | Overpass/Geofabrik | Infrastructure fallback and supplement | Yes, as fallback |
| `baseline.registry` | Local index | Source metadata, freshness, local paths, checksums | Yes |

More baselines can be added later, for example building footprints, shelters, schools, health facility master lists, population age/sex grids, or government reference layers. They should implement the same registry contract.

### Baseline Storage

```text
data/baseline/{ISO3}/
  baseline_index.json
  cod_ab/
    raw/
    processed/
  cod_ps/
    raw/
    processed/
  worldpop/
    raw/
    processed/
  osm/
    raw/
    processed/
```

### Baseline Index Contract

```yaml
baseline_index:
  iso3: string
  country_name: string|null
  updated_at: datetime
  datasets:
    - dataset_type: cod_ab|cod_ps|worldpop|osm|other
      provider: HDX|WorldPop|OSM|government|manual
      title: string
      source_url: string|null
      hdx_dataset_id: string|null
      local_paths: list[path]
      processed_paths: list[path]
      admin_levels: list[ADM0|ADM1|ADM2|ADM3]
      geometry_type: polygon|point|line|raster|mixed
      license: string|null
      downloaded_at: datetime|null
      checksum: string|null
      status: available|missing|failed|manual_required
      notes: string|null
```

### Baseline Processing Rules

1. COD-AB is the preferred boundary source for humanitarian products.
2. COD-PS is the preferred operational infrastructure source where available.
3. OSM is a fallback or supplement, not a silent replacement for COD-PS.
4. The baseline registry records missing datasets explicitly; missing COD-PS should not fail the full event.
5. Exposure modules read from `baseline_index.json`, not directly from raw download folders.
6. Analysts can prepare baselines after country selection; pre-caching before an event is allowed but optional.
7. New baseline adapters must produce `baseline_index` records and processed files in a predictable format.

## Inputs

### Event Details

Minimum manually entered event details:

```yaml
event_details:
  event_slug: string
  event_name: string
  hazard_type: tropical_cyclone
  start_date: date|null
  country_hints: list[string]
  identifiers:
    gdacs_event_id: string|null
    gdacs_episode_id: string|null
    atcf_id: string|null
    ibtracs_sid: string|null
    glide: string|null
    reliefweb_disaster_id: string|null
    adam_event_id: string|null
    rsmc_event_id: string|null
```

### Event Provider Roles

Not every source provides the same thing. The discovery layer should classify provider output by role rather than forcing all providers into a GDACS shape.

| Provider/source | Event discovery | Hazard geometry | Exposure estimate | Documents/products | Notes |
|---|---:|---:|---:|---:|---|
| GDACS | Yes | Yes | Yes, coarse impact/exposure metadata | Yes | First full adapter because it provides event ID, geometry products, and alert metadata |
| ReliefWeb | Yes | No | No | Yes | Useful for activation/disaster detection, reports, maps, and GLIDE/disaster IDs |
| WFP ADAM | Yes | Partial/source-dependent | Yes | Sometimes | Important for exposure comparison and event confirmation |
| JTWC/ATCF | Yes | Yes | No | Advisories/tracks | Important for observed/best-track geometry and advisory updates |
| IBTrACS | Historical/backfill | Yes, historical track | No | No | Important for stable SID and historical analogues |
| National/RSMC feeds | Yes | Sometimes | No | Advisories/bulletins | Examples: NHC/CPHC, JMA, BoM, Fiji Met, PAGASA, IMD, national met/disaster agencies |

### Event Candidate Contract

```yaml
event_candidate:
  candidate_id: string
  hazard_type: tropical_cyclone
  names: list[string]
  provider_records:
    - provider: gdacs|reliefweb|adam|jtwc|atcf|ibtracs|rsmc|manual
      provider_event_id: string|null
      observed_at: datetime|null
      url: string|null
      confidence: low|medium|high
  identifiers:
    gdacs_event_id: string|null
    gdacs_episode_id: string|null
    reliefweb_disaster_id: string|null
    adam_event_id: string|null
    atcf_id: string|null
    ibtracs_sid: string|null
    glide: string|null
  affected_iso3s: list[string]
  event_time: datetime|null
  status: candidate|registered|ignored|merged
  merge_confidence: low|medium|high
```

Merge rules:

1. Exact stable IDs win: GLIDE, GDACS event ID, ATCF ID plus season, or IBTrACS SID.
2. ReliefWeb disaster ID confirms an activation context but should not replace storm identity.
3. Name/date/basin/country fuzzy matches remain candidates until a stable ID or operator confirmation exists.
4. A source can enrich an existing candidate even if it cannot provide geometry.
5. Source provenance must be preserved in `provider_records`.

### Source Inputs

| Source | Use | MVP status |
|---|---|---|
| GDACS RSS/API | Candidate event discovery and direct lookup | Required |
| GDACS event API/KML | Event details, forecast/observed polygons, track | Required |
| ReliefWeb disaster/report API | Event/disaster confirmation, GLIDE/disaster ID, source documents | Required as second event source |
| JTWC/ATCF | Best-track and advisory geometry | Next after GDACS/ReliefWeb |
| OCHA CHD exposure JSON | Cross-source exposure comparison | Optional in MVP |
| ADAM | Exposure estimates | Later/auth-dependent |
| CHD/IBTrACS exposure | Historical analogue and comparison | Later/data-dependent |
| National/RSMC advisories | Event confirmation and local warning context | Later/source-specific |
| HDX COD-AB | Admin boundaries | Required |
| HDX COD-PS | Health, education, roads, airports, ports, bridges where available | Required if available |
| OSM/Overpass | Fallback or supplement for infrastructure | Required fallback |
| WorldPop | Population and building raster exposure | Required |

## Outputs

```text
data/sdr/{slug}/
  manifest.json
  *.pdf
  *.html

data/events/{slug}/impact/
  event_details.json
  hazard_geometry.json
  country_selection.json
  exposure_admin.csv
  exposure_admin.geojson
  initial_impact.json
  initial_impact_admin.csv
  initial_impact_sources.json

data/events/{slug}/sources/
  source_index.json
  reliefweb/
  extracted_text/

output/{slug}/maps/
  initial_impact.png

data/baseline/{ISO3}/
  baseline_index.json
  cod_ab/
  cod_ps/
  worldpop/
  osm/
```

## Event Selection And SDR

When a candidate is selected for analysis, the module should immediately create the event folder structure and populate the SDR from ReliefWeb. This preserves the working pattern used for Typhoon Sinlaku and Cyclone Maila while adding structured source indexing.

Required event selection behavior:

1. Create canonical event directories:

```text
data/events/{slug}/impact/
data/events/{slug}/sources/
data/events/{slug}/sources/extracted_text/
data/sdr/{slug}/
output/{slug}/maps/
```

2. If the candidate has `reliefweb_disaster_id`, download reports by disaster ID.
3. If no disaster ID exists, search ReliefWeb by event name, hazard, countries, GLIDE, and date window.
4. Store downloaded SDR documents under `data/sdr/{slug}/`, matching existing Sinlaku/Maila convention.
5. Write or update `data/sdr/{slug}/manifest.json`.
6. Write or update `data/events/{slug}/sources/source_index.json`.
7. Record every ReliefWeb document with source ID, title, publisher, URL, local path, published date, retrieved timestamp, format, relevance, and checksum where available.
8. Leave document text extraction for a later worker, but reserve `data/events/{slug}/sources/extracted_text/`.

### SDR Source Record

```yaml
source_record:
  source_id: string
  event_slug: string
  source_type: reliefweb
  title: string
  publisher: string|null
  published_at: date|null
  retrieved_at: datetime
  url: string
  local_path: path
  text_path: path|null
  file_type: pdf|html|docx|xlsx|png|unknown
  reliefweb:
    report_id: string
    disaster_id: string|null
    format: string|null
  geography: list[string]
  reliability: primary|secondary|unknown
  relevance: high|medium|low|archive
  checksum: string|null
  citation: string|null
```

## Data Contracts

### Hazard Geometry

```yaml
hazard_geometry:
  event_slug: string
  source: gdacs|jtwc|atcf|manual|model
  path_type: forecast|observed|best_track
  source_url: string|null
  retrieved_at: datetime
  bbox: [min_lon, min_lat, max_lon, max_lat]
  bands:
    - band_id: wind_34kt
      label: 34 kt winds
      priority: 1
      unit: kt
      threshold_min: 34
      geometry_path: path
      feature_count: int
    - band_id: wind_50kt
      label: 50 kt winds
      priority: 2
      unit: kt
      threshold_min: 50
      geometry_path: path
      feature_count: int
    - band_id: wind_64kt
      label: 64 kt winds
      priority: 3
      unit: kt
      threshold_min: 64
      geometry_path: path
      feature_count: int
```

### Country Selection

```yaml
country_selection:
  event_slug: string
  generated_at: datetime
  candidates:
    - iso3: string
      country_name: string|null
      reason: bbox_intersection|hazard_intersection|track_distance|gdacs_metadata|manual
      selected_for_analysis: bool
      selected_by: auto|operator
      analysis_admin_level: ADM1|ADM2|ADM3
      download_cod_ab: bool
      download_cod_ps: bool
      download_worldpop: bool
      download_osm: bool
      notes: string|null
```

### Admin Exposure

Store both exclusive and cumulative measures.

```yaml
admin_exposure:
  event_slug: string
  iso3: string
  admin_level: ADM1|ADM2|ADM3
  admin_name: string
  admin_pcode: string|null
  parent_pcode: string|null
  max_band: wind_34kt|wind_50kt|wind_64kt|null
  exclusive_population_by_band:
    wind_34kt: int|null
    wind_50kt: int|null
    wind_64kt: int|null
  cumulative_population_by_threshold:
    wind_34kt: int|null
    wind_50kt: int|null
    wind_64kt: int|null
  buildings_by_band:
    wind_34kt: int|null
    wind_50kt: int|null
    wind_64kt: int|null
  infrastructure_by_band:
    health:
      wind_34kt: int|null
      wind_50kt: int|null
      wind_64kt: int|null
    education:
      wind_34kt: int|null
      wind_50kt: int|null
      wind_64kt: int|null
    roads_km:
      wind_34kt: number|null
      wind_50kt: number|null
      wind_64kt: number|null
  source_flags: list[string]
  confidence: low|medium|high
```

### Initial Impact Result

```yaml
initial_impact_result:
  event_slug: string
  generated_at: datetime
  geometry_mode: forecast|observed|best_track|mixed
  selected_iso3s: list[string]
  summary:
    population_exposed_34kt: int|null
    population_exposed_50kt: int|null
    population_exposed_64kt: int|null
    buildings_exposed: int|null
    health_facilities_exposed: int|null
    education_facilities_exposed: int|null
    road_km_exposed: number|null
    source_disagreement: low|medium|high|unknown
    overall_confidence: low|medium|high
  priority_admin_units:
    - admin_pcode: string|null
      admin_name: string
      iso3: string
      max_band: string|null
      exposed_population: int|null
      buildings_exposed: int|null
      health_facilities_exposed: int|null
      education_facilities_exposed: int|null
      road_km_exposed: number|null
      confidence: low|medium|high
      drivers: list[string]
      data_gaps: list[string]
  sources: list[string]
  data_gaps: list[string]
```

## Processing Rules

1. Treat forecast output as provisional and re-run when observed/best-track geometry arrives.
2. Do not process every bbox country by default. Generate candidates, then process selected countries.
3. Prefer COD-AB for admin boundaries. Fall back to geoBoundaries only when COD-AB is unavailable.
4. Prefer COD-PS for operational infrastructure where available. Use OSM as fallback or supplement.
5. Clip WorldPop and building rasters to the hazard bbox before processing.
6. Build disjoint hazard bands before exclusive band aggregation.
7. Store cumulative thresholds separately for operational communication.
8. Preserve source URLs, retrieval timestamps, and processing notes.
9. Flag source disagreement instead of picking a hidden "best" estimate.
10. Keep all outputs deterministic from inputs so an event can be rerun.
11. Event selection must create the SDR folder and source index before impact outputs are finalized.
12. ReliefWeb SDR download failures should not block hazard geometry processing, but they must appear as data gaps.
13. Baseline preparation should be independently runnable before event discovery.
14. Event exposure should use only selected-country baselines, not every country touched by a broad bbox.
15. Missing COD-PS should fall back to OSM where possible and remain visible as a data gap.

## Confidence Scoring

Initial confidence is not humanitarian severity. It is a statement about evidence quality.

| Confidence | Conditions |
|---|---|
| High | Observed/best-track geometry, selected COD-AB, WorldPop loaded, infrastructure loaded, source estimates broadly agree |
| Medium | Forecast geometry or partial infrastructure, selected COD-AB, WorldPop loaded, limited source comparison |
| Low | Forecast-only geometry, missing COD-AB or raster, only coarse GDACS/ADAM estimate, major source disagreement |

Confidence should be stored at event summary and admin-unit level.

## Tests

Minimum tests before using operationally:

- Event discovery can merge GDACS and ReliefWeb records for the same event.
- Provider records preserve source provenance and confidence.
- GDACS RSS/API parser handles TC events and missing metadata.
- ReliefWeb disaster/report search handles country/date/hazard filters and no-result cases.
- Selected event creates `data/sdr/{slug}/` and `data/events/{slug}/sources/source_index.json`.
- ReliefWeb SDR manifest/source index includes downloaded document metadata and local paths.
- Baseline preparation writes `data/baseline/{ISO3}/baseline_index.json`.
- COD-AB and COD-PS adapters record available, missing, and failed datasets separately.
- Exposure can run from a pre-existing baseline cache without downloading again.
- GDACS KML parser extracts track points, wind radii, cones, and filters degenerate polygons.
- Country selection returns expected ISO3s for known cyclone geometry.
- COD downloader chooses COD-AB and records fallback when needed.
- Band disjointing prevents double counting in overlapping hazard polygons.
- Raster exposure sums population for a simple synthetic polygon.
- Infrastructure exposure counts points and road length inside a polygon.
- Output JSON validates against schema.

## Build Sequence

1. Implement schemas and file layout.
2. Implement stage runner and analyst CLI shell.
3. Implement baseline registry.
4. Implement HDX COD-AB and COD-PS baseline adapters.
5. Implement provider base interfaces.
6. Implement GDACS discovery and direct lookup.
7. Implement ReliefWeb disaster/report discovery as the second event source.
8. Implement candidate merge rules and provider provenance.
9. Implement event folder creation on candidate selection.
10. Implement ReliefWeb SDR download and source-index writing.
11. Port EPIC-style GDACS KML parsing to Python with fixtures.
12. Implement country candidates and manual selection file.
13. Implement polygon overlay with admin boundaries.
14. Add WorldPop population exposure.
15. Add building raster exposure.
16. Add OSM/COD-PS infrastructure exposure.
17. Write `initial_impact.json` and `initial_impact_admin.csv`.
18. Add map generation profile.
19. Compare against OCHA CHD/GDACS/ADAM exposure estimates when available.

## Future Rust Boundary

If Python becomes too slow, replace only the hot overlay engine with Rust. The Rust service should consume and produce the same JSON/GeoParquet contracts:

```text
input:
  hazard_geometry
  country_selection
  admin_boundaries
  raster_paths
  infrastructure_layers

output:
  exposure_admin
  processing_log
```

Do not port event discovery, document processing, AI analysis, or assessment logic to Rust unless there is a clear performance need.
