# EPIC Review For Initial Impact Estimation

> Last updated: 10 May 2026

## Source Reviewed

Repository cloned locally to:

```text
external_research/epic/
```

Upstream:

```text
https://github.com/OCHA-HPCS/epic
```

EPIC is a Rust/PostGIS/Redis platform for detecting hazard events, running geospatial exposure analysis, and serving results through an API. The useful parts for A-A-Tools are mostly architectural and methodological, not a direct code transplant.

## What EPIC Does Well

| EPIC capability | Where it appears | Relevance for A-A-Tools |
|---|---|---|
| Provider abstraction | `epic_core/src/traits.rs` | Good model for GDACS, ADAM, ReliefWeb, IBTrACS, JTWC, HDX, COD-PS adapters |
| Standard event object | `epic_core/src/models.rs` | Good pattern for normalizing event identity before analysis |
| Event coordinator | `epic_coordinator/src/main.rs` | Good pattern for polling providers and creating analysis jobs |
| Worker pipeline | `epic_worker/src/main.rs`, `epic_core/src/processing/pipeline.rs` | Good model for async initial-impact jobs |
| Hazard geometry abstraction | `HazardGeometry::Grid` and `HazardGeometry::Polygons` | Strong fit for forecast cones, observed tracks, wind swaths, flood extents, ShakeMaps |
| GDACS ingestion | `epic_provider_gdacs/src/lib.rs` and `kml.rs` | Useful for GDACS RSS discovery, KML product discovery, wind radii/cone parsing |
| WorldPop service | `epic_core/src/services/worldpop.rs` | Good approach for high-resolution population and building exposure |
| COD/HDX boundary loading | `epic_core/src/services/hdx.rs`, `cod.rs` | Good pattern for selecting only impacted-country COD-AB/COD-PS |
| OSM infrastructure extraction | `epic_core/src/services/osm.rs` | Useful for health, education, airport, bridge, shelter, road/infrastructure exposure |
| PostGIS schema | `migrations/*.sql` | Confirms PostgreSQL/PostGIS is a good core database for activation/event/exposure data |
| Progress/job tracking | `analysis_jobs`, Redis queue | Useful for long-running exposure and document-processing jobs |

## EPIC Method To Reuse

EPIC's core method is:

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

For A-A-Tools, this should become:

```text
activation event
  -> cyclone identity and source registry
  -> observed/forecast hazard geometry
  -> selected impacted countries
  -> COD-AB and COD-PS download only for impacted countries
  -> WorldPop and building exposure
  -> OSM/COD-PS exposure for health, education, roads, buildings, ports, airports
  -> initial impact estimate by admin unit
  -> SDR/document ingestion
  -> analysis pack and API output
```

## Initial Impact Design Borrowed From EPIC

### 1. Standardized Event

EPIC's `StandardizedEvent` has provider ID, provider name, hazard type, timestamp, event location, event name, and JSON metadata. A-A-Tools should extend this rather than only using `config/events.json`.

Recommended A-A event object:

```yaml
activation_event:
  activation_id: uuid
  event_id: uuid
  event_slug: string
  event_name: string
  hazard_type: tropical_cyclone
  status: candidate|active|monitoring|closed
  provider_ids:
    gdacs_event_id: string|null
    gdacs_episode_id: string|null
    ibtracs_sid: string|null
    atcf_id: string|null
    glide: string|null
    reliefweb_disaster_id: string|null
  event_time: datetime
  location: geometry|null
  affected_iso3s: list[string]
  metadata: object
```

### 2. Hazard Geometry

EPIC supports two geometry families:

- `Grid`: raster intensity surfaces, useful for ShakeMaps, flood depth, modelled wind swaths, or remote-sensing rasters.
- `Polygons`: vector bands, useful for GDACS wind radii, forecast cones, observed track buffers, flood extents, and manually drawn impact zones.

For cyclone initial impact, support both:

```yaml
hazard_geometry:
  source: gdacs|jtwc|adam|manual|model
  path_type: forecast|observed|best_track
  geometry_type: wind_radius_polygon|forecast_cone|track_buffer|raster_grid
  intensity_unit: kt|kmh|category|depth_m
  bands:
    - band_id: wind_34kt
      priority: 1
      geometry: geojson
    - band_id: wind_50kt
      priority: 2
      geometry: geojson
    - band_id: wind_64kt
      priority: 3
      geometry: geojson
```

### 3. Avoid Double Counting

EPIC sorts polygon intensity bands by priority and subtracts higher-priority areas from lower-priority bands before aggregating. This is important. A country/admin unit should not count the same population in both 34 kt and 64 kt bands unless the output is explicitly cumulative.

A-A-Tools should store both forms:

- `exclusive_population_by_band`: useful for internal band-specific exposure.
- `cumulative_population_by_threshold`: useful for operational communication.

### 4. Raster And Polygon Exposure

EPIC can:

- scan raster hazard grids pixel by pixel;
- intersect hazard polygons with admin boundaries;
- sum WorldPop population within polygons;
- sum building raster values;
- count OSM infrastructure within hazard zones;
- aggregate results by admin unit.

This is exactly the core of an initial-impact module.

### 5. Country Selection

EPIC detects affected countries from the hazard bounding box and also assigns an offshore point to the nearest country within a threshold. For A-A-Tools:

- auto-detect candidate ISO3s from hazard bbox/intersection;
- require operator selection/confirmation before downloading large COD-PS and high-resolution rasters;
- keep a `selected_for_analysis` flag so not every bbox-intersecting country triggers expensive processing.

## What Not To Copy Directly

| EPIC choice | Why not copy directly | A-A-Tools direction |
|---|---|---|
| Rust-first service implementation | Current repo and analytics are Python; user target prefers Go API plus Python data/AI workers | Use EPIC's patterns, implement in Python first; Go API can come later |
| Redis queue | User target stack says NATS | Use NATS for platform design; local MVP can use a simple task table or filesystem queue |
| GraphQL API | User target says OpenAPI | Use REST/OpenAPI for activation platform |
| Single `events` table as primary domain | A&A Cell needs activations above events | Use `activations` as primary object, with events as children |
| Direct Overpass live dependency for every job | Overpass can rate-limit or timeout during emergencies | Cache OSM/COD-PS extracts in object storage; use Overpass as one adapter |
| Risk level from simple band heuristics | Useful as a signal but not enough for humanitarian severity | Produce confidence-scored impact indicators, not just LOW/MEDIUM/HIGH |

## Database Implications

The user's proposed stack is sound:

- PostgreSQL + PostGIS for activations, events, admin areas, indicators, exposure runs, GIS metadata, and audit logs.
- Object storage for raw documents, rasters, shapefiles, PDFs, DOCX, and generated products.
- OpenSearch for document and extracted-text search.
- Qdrant for embeddings and semantic retrieval.
- NATS for ingestion/analysis/document events.

Recommended text/document storage pattern:

```text
PostgreSQL:
  documents, document_chunks, document_entities, document_tags, source_records

Object storage:
  raw files, extracted text, page images, parsed tables

OpenSearch:
  full text, metadata filters, phrase/regex search support

Qdrant:
  chunk embeddings linked by document_chunk_id
```

Do not put all long text only in PostgreSQL. Store canonical metadata and chunk records in Postgres, raw/extracted text in object storage, full-text index in OpenSearch, and embeddings in Qdrant. Keep stable IDs linking all four.

## Proposed A&A Initial Impact MVP

The first small project should be `initial-impact-python`, not the full activation API.

### Inputs

- Event details entered by user: name, hazard type, country hints, dates, source IDs if known.
- GDACS event discovery and details.
- GDACS KML/GeoJSON hazard polygons.
- JTWC/ATCF track if available.
- OCHA-DAP/ADAM/GDACS/CHD exposure estimates if available.
- COD-AB and COD-PS for operator-selected impacted countries.
- WorldPop population and building rasters.
- OSM infrastructure or cached extracts.

### Outputs

```yaml
initial_impact_result:
  activation_id: string
  event_id: string
  generated_at: datetime
  geometry_mode: forecast|observed|best_track|mixed
  selected_iso3s: list[string]
  exposure_summary:
    population_by_threshold: object
    buildings_by_threshold: object
    health_facilities_by_threshold: object
    education_facilities_by_threshold: object
    road_km_by_threshold: object
  admin_impacts:
    - admin_pcode: string
      admin_name: string
      max_intensity_band: string
      population_exposed: int
      buildings_exposed: int
      health_facilities_exposed: int
      education_facilities_exposed: int
      road_km_exposed: number
      confidence: low|medium|high
      source_flags: list[string]
  data_gaps: list[string]
  sources: list[string]
```

### First Implementation Slice

1. `event_discovery`: GDACS RSS and direct event-id lookup.
2. `hazard_geometry`: GDACS KML parser for track, cone, wind radii, and alert envelopes.
3. `country_selection`: intersect hazard bbox with ADM0 and require selected countries.
4. `cod_downloader`: download COD-AB and COD-PS only for selected countries.
5. `exposure_engine`: overlay hazard bands with admin boundaries, WorldPop, building raster, and OSM/COD-PS features.
6. `initial_impact_result`: write JSON and CSV, then later Postgres.

## Recommended Platform Boundary

Keep this repo as the research/prototype and operational analytics repo until the initial-impact module is stable. Then split into small projects:

```text
aa-cell-platform/
  services/gateway-go/
  services/activation-service-go/
  services/dataset-service-go/
  workers/initial-impact-python/
  workers/document-processing-python/
  workers/ai-analysis-python/
  database/migrations/
  schemas/openapi/
  schemas/json-schema/
  docs/
```

The first extracted worker should be:

```text
workers/initial-impact-python/
```

because it proves the hardest geospatial workflow and creates the strongest operational value.

## Specific Backlog Items For This Repo

1. Add `docs/research/epic-initial-impact-review.md` to preserve this review.
2. Extend `docs/DYNAMIC_EVENT_SYSTEM_SPEC.md` with EPIC-derived initial-impact methods.
3. Add a future `scripts/initial_impact/` package with interfaces similar to EPIC's provider traits:
   - `EventFinder`
   - `HazardDataProvider`
   - `ProductDiscovery`
   - `ExposureEngine`
4. Port the KML parsing concept to Python with tests using GDACS KML snippets.
5. Create an `initial_impact_result` JSON schema.
6. Add database migration specs for `activations`, `events`, `hazard_geometries`, `exposure_runs`, `exposure_details`, `documents`, `document_chunks`, and `ai_outputs`.

## Developer Spec Mapping

The EPIC review has been converted into implementation specs linked from the roadmap:

| EPIC area | A-A-Tools spec |
|---|---|
| Provider traits and standardized event model | `docs/modules/initial-impact/01-event-discovery-activation.md` |
| Job/progress pattern | `docs/modules/initial-impact/02-stage-runner-cli.md` |
| Product discovery and source records | `docs/modules/initial-impact/03-sdr-source-index.md` |
| GDACS KML products and parser | `docs/modules/initial-impact/04-hazard-geometry.md` |
| Country detection from hazard bbox | `docs/modules/initial-impact/05-country-selection.md` |
| HDX/COD and admin boundary overlay | `docs/modules/initial-impact/06-baseline-admin-overlay.md` |
| WorldPop and building raster exposure | `docs/modules/initial-impact/07-population-buildings.md` |
| OSM infrastructure exposure | `docs/modules/initial-impact/08-infrastructure-exposure.md` |
| Exposure result and risk/confidence output | `docs/modules/initial-impact/09-impact-products-confidence.md` |
