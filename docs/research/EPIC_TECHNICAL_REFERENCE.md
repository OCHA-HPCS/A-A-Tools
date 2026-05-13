# EPIC & Python Mapping — Complete Technical Reference

> **Purpose**: Comprehensive technical study of `external_research/epic/` (Rust microservices platform) and the Python mapping scripts (`generate_maila_track_map.py`, `generate_maila_analysis_maps.py`, `generate_maila_maps.py`, `scripts/mapping_slb/`). Contains enough detail to build equivalent functionality.

---

## Table of Contents

1. [EPIC Directory Structure](#1-epic-directory-structure)
2. [EPIC Architecture Overview](#2-epic-architecture-overview)
3. [epic_core — Domain Models](#3-epic_core--domain-models)
4. [epic_core — Traits (Interfaces)](#4-epic_core--traits-interfaces)
5. [epic_core — Processing Pipeline](#5-epic_core--processing-pipeline)
6. [epic_core — Exposure Calculation](#6-epic_core--exposure-calculation)
7. [epic_core — Raster-to-Contour Conversion](#7-epic_core--raster-to-contour-conversion)
8. [epic_core — Services](#8-epic_core--services)
9. [epic_provider_usgs — USGS Earthquake Provider](#9-epic_provider_usgs--usgs-earthquake-provider)
10. [epic_provider_gdacs — GDACS Multi-Hazard Provider](#10-epic_provider_gdacs--gdacs-multi-hazard-provider)
11. [epic_provider_reliefweb — ReliefWeb Product Discovery](#11-epic_provider_reliefweb--reliefweb-product-discovery)
12. [epic_coordinator — Event Ingestion Service](#12-epic_coordinator--event-ingestion-service)
13. [epic_worker — Analysis Worker](#13-epic_worker--analysis-worker)
14. [epic_api — GraphQL API & Tile Server](#14-epic_api--graphql-api--tile-server)
15. [epic_publisher — Excel Report Generation](#15-epic_publisher--excel-report-generation)
16. [epic_cli — Command-Line Interface](#16-epic_cli--command-line-interface)
17. [Python: generate_maila_track_map.py](#17-python-generate_maila_track_mappy)
18. [Python: generate_maila_maps.py](#18-python-generate_maila_mapspy)
19. [Python: generate_maila_analysis_maps.py](#19-python-generate_maila_analysis_mapspy)
20. [Python: scripts/mapping_slb/](#20-python-scriptsmapping_slb)
21. [Cross-Cutting Patterns Summary](#21-cross-cutting-patterns-summary)

---

## 1. EPIC Directory Structure

```
external_research/epic/
├── Cargo.toml                  # Workspace manifest (9 member crates)
├── Dockerfile                  # Multi-stage: nightly-bookworm build → debian:bookworm-slim runtime
├── docker-compose.yml          # PostGIS 16-3.4, Redis 7-alpine, coordinator, worker, api
├── README.md                   # Getting-started guide
├── GEMINI.md                   # AI-generated architecture summary
├── QueryRoot.json              # Sample GraphQL query
├── flood.kml                   # Sample KML test data
├── .env                        # DATABASE_URL, REDIS_URL, AUTO_ANALYZE
├── .gitignore / .dockerignore
├── crates/
│   ├── epic_core/              # Shared models, traits, processing, services
│   │   └── src/
│   │       ├── lib.rs
│   │       ├── models.rs
│   │       ├── traits.rs
│   │       ├── db.rs
│   │       ├── processing/
│   │       │   ├── mod.rs
│   │       │   ├── pipeline.rs
│   │       │   ├── exposure.rs
│   │       │   └── raster.rs
│   │       ├── services/
│   │       │   ├── mod.rs
│   │       │   ├── worldpop.rs
│   │       │   ├── cod.rs
│   │       │   ├── osm.rs
│   │       │   ├── hdx.rs
│   │       │   ├── geo_lookup.rs
│   │       │   └── vulnerability.rs
│   │       └── provisioning.rs
│   ├── epic_api/               # Axum GraphQL API + tile endpoints
│   │   └── src/
│   │       ├── main.rs
│   │       ├── schema.rs
│   │       ├── tiles.rs
│   │       ├── publishing.rs
│   │       └── db.rs
│   ├── epic_coordinator/       # Event polling + job dispatch
│   │   └── src/
│   │       ├── main.rs
│   │       ├── db.rs
│   │       └── queue.rs
│   ├── epic_worker/            # Analysis job consumer
│   │   └── src/
│   │       ├── main.rs
│   │       └── db.rs
│   ├── epic_cli/               # CLI tool (analysis, import, backfill, migrate, purge)
│   │   └── src/
│   │       ├── main.rs
│   │       └── logging.rs
│   ├── epic_publisher/         # Excel report generation
│   │   ├── src/
│   │   │   ├── lib.rs
│   │   │   └── models.rs
│   │   └── fonts/CascadiaMono-VariableFont_wght.ttf
│   ├── epic_provider_usgs/     # USGS earthquake feed adapter
│   │   └── src/
│   │       ├── lib.rs
│   │       ├── models.rs
│   │       ├── estimation.rs
│   │       └── shakemap.rs
│   ├── epic_provider_gdacs/    # GDACS multi-hazard feed adapter
│   │   └── src/
│   │       ├── lib.rs
│   │       └── kml.rs
│   └── epic_provider_reliefweb/ # ReliefWeb product discovery
│       └── src/
│           └── lib.rs
├── migrations/                 # 7 SQL migration files (20251118–20251209)
├── k8s/                        # 13 Kubernetes deployment YAMLs + README
├── .github/workflows/docker-build.yml
└── .sqlx/                      # 41 cached sqlx query JSON files
```

### Key Dependencies (from Cargo.toml)

| Dependency | Version | Purpose |
|---|---|---|
| `tokio` | 1.48.0 | Async runtime |
| `axum` | 0.8 | HTTP framework |
| `async-graphql` | 7 | GraphQL server |
| `sqlx` | 0.8.6 | Postgres driver (compile-time checked queries) |
| `serde` | 1.0.228 | Serialization |
| `geojson` | 0.24.2 | GeoJSON parsing |
| `geo` | 0.31.0 | Geometric operations |
| `gdal` | 0.18 | Raster/vector data access (GeoTIFF, KML) |
| `rayon` | 1.10 | Parallel computation |
| `rstar` | 0.12.2 | R-tree spatial index |
| `contour` | 0.13.1 | Raster-to-polygon contouring |
| `image` | 0.25 | PNG tile generation |
| `redis` | 0.30 | Job queue |
| `rust_xlsxwriter` | 0.84 | Excel report generation |
| `reqwest` | 0.12 | HTTP client |
| `clap` | 4 | CLI argument parsing |

---

## 2. EPIC Architecture Overview

```
┌─────────────────┐     ┌──────────────┐     ┌────────────────┐
│  USGS Feed      │     │  GDACS RSS   │     │ ReliefWeb API  │
│ (4.5_day.geojson)│     │ (rss.xml)    │     │ (reports/v2)   │
└────────┬────────┘     └──────┬───────┘     └───────┬────────┘
         │                     │                     │
         └─────────┬───────────┘                     │
                   ▼                                 │
         ┌─────────────────┐                         │
         │  COORDINATOR    │ polls every 120s         │
         │  (epic_coordinator)                       │
         │  • finds new events                       │
         │  • enriches with ISO3                     │
         │  • persists to DB                         │
         │  • discovers products ◄───────────────────┘
         │  • pushes jobs to Redis (if AUTO_ANALYZE)
         └────────┬────────┘
                  │ RPUSH "epic_jobs" <job_record_id>
                  ▼
         ┌─────────────────┐
         │  REDIS QUEUE    │  "epic_jobs" list
         └────────┬────────┘
                  │ BLPOP (blocking wait)
                  ▼
         ┌─────────────────┐
         │  WORKER         │
         │  (epic_worker)  │
         │  • fetches hazard geometry
         │  • loads WorldPop raster
         │  • loads admin boundaries (HDX/geoBoundaries)
         │  • calculates exposure (rayon parallel)
         │  • saves results to DB
         │  • publishes progress via Redis PubSub
         │  • retries up to 3x on failure
         └────────┬────────┘
                  │
                  ▼
         ┌─────────────────┐
         │  POSTGRESQL     │  PostGIS-enabled
         │  (PostGIS 16)   │
         │  • events table
         │  • event_folders
         │  • exposure_runs
         │  • exposure_details
         │  • analysis_jobs
         │  • products
         │  • adm_boundaries_global
         │  • adm2_boundaries_global
         └────────┬────────┘
                  │
                  ▼
         ┌─────────────────┐
         │  API SERVER     │  Port 3000
         │  (epic_api)     │
         │  • GraphQL (queries + mutations + subscriptions)
         │  • /tiles/{z}/{x}/{y}           → MVT (events)
         │  • /tiles/population/{z}/{x}/{y} → PNG (heatmap)
         │  • /tiles/admin2/{z}/{x}/{y}    → MVT (boundaries)
         │  • /report/{id}                 → Excel download
         │  • GraphiQL IDE at /
         └─────────────────┘
```

---

## 3. epic_core — Domain Models

**File**: `crates/epic_core/src/models.rs`

### HazardType (enum)
```rust
pub enum HazardType {
    Earthquake,
    TropicalCyclone,
    Flood,
}
```

### StandardizedEvent (struct)
The universal event representation across all providers:
```rust
pub struct StandardizedEvent {
    pub provider_event_id: String,   // e.g. "us6000rnwe" or "1001268"
    pub provider_name: String,       // "usgs" or "gdacs"
    pub hazard_type: HazardType,
    pub timestamp: i64,              // Unix epoch seconds
    pub location: geojson::Geometry, // Point, MultiPoint, or Polygon
    pub event_name: String,          // e.g. "M 7.2 - 45km NE of Nuku'alofa"
    pub metadata: serde_json::Value, // Provider-specific fields
}
```

### HazardGeometry (enum)
```rust
pub enum HazardGeometry {
    Grid {
        values: Vec<f32>,      // Row-major intensity values
        width: usize,
        height: usize,
        transform: [f64; 6],   // GDAL GeoTransform [origin_x, pixel_w, 0, origin_y, 0, pixel_h]
    },
    Polygons {
        features: geojson::FeatureCollection,  // Contour polygons with intensity bands
    },
}
```

### PopulationExposure (struct)
```rust
pub struct PopulationExposure {
    pub admin_level: u32,
    pub admin_name: String,
    pub admin_pcode: Option<String>,
    pub total_population: u32,
    pub population_by_band: HashMap<String, u32>,        // e.g. {"MMI_7": 5200, "MMI_8": 1100}
    pub infrastructure_by_band: HashMap<String, HashMap<String, u32>>,
    pub buildings_by_band: HashMap<String, u32>,
    pub extended_metrics: HashMap<String, f64>,
}
```

### ExposureResult (struct)
```rust
pub struct ExposureResult {
    pub exposures: Vec<PopulationExposure>,
    pub affected_iso3s: Vec<String>,
    pub risk_level: RiskLevel,
    pub proxied: bool,
    pub sources: Vec<String>,
    pub infrastructure: Option<geojson::FeatureCollection>,
    pub bbox: Option<geojson::Geometry>,
}
```

### RiskLevel (enum)
```rust
pub enum RiskLevel { None, Low, Medium, High }
```

### AnalysisExtension (enum)
```rust
pub enum AnalysisExtension { RWI, Nightlights, HealthcareAccess }
```

### AnalysisJob / AnalysisJobRecord / JobStatus
```rust
pub struct AnalysisJob {
    pub job_id: String,
    pub event: StandardizedEvent,
    pub event_uuid: String,
    pub extensions: Vec<AnalysisExtension>,
}

pub struct AnalysisJobRecord {
    pub id: Uuid,
    pub event_id: Uuid,
    pub status: JobStatus,
    pub payload: serde_json::Value,
    pub retries: i32,
    pub error: Option<String>,
    pub logs: Option<String>,
    pub created_at: OffsetDateTime,
    pub updated_at: OffsetDateTime,
}

pub enum JobStatus { Pending, Processing, Completed, Failed }
```

### AnalysisProgress / AnalysisStatus
```rust
pub struct AnalysisProgress {
    pub event_id: String,
    pub status: AnalysisStatus,
    pub message: String,
    pub current_step: u32,
    pub total_steps: u32,
}

pub enum AnalysisStatus { Pending, InProgress, Completed, Failed }
```

### Product (struct)
```rust
pub struct Product {
    pub title: String,
    pub issuer_name: String,
    pub external_id: String,
    pub product_type: String,
    pub product_category: String,
    pub filename: String,
    pub url: String,
    pub date_created: chrono::DateTime<chrono::Utc>,
}
```

---

## 4. epic_core — Traits (Interfaces)

**File**: `crates/epic_core/src/traits.rs`

### EventFinder
```rust
#[async_trait]
pub trait EventFinder {
    fn provider_name(&self) -> &'static str;
    async fn find_new_events(&self) -> Result<Vec<StandardizedEvent>>;
    async fn find_event_by_id(&self, event_id: &str, metadata: Option<Value>) -> Result<Option<StandardizedEvent>>;
    async fn find_events_by_date_range(&self, start: OffsetDateTime, end: OffsetDateTime) -> Result<Vec<StandardizedEvent>>;
}
```

### HazardDataProvider
```rust
#[async_trait]
pub trait HazardDataProvider {
    async fn fetch_hazard_details(&self, event: &StandardizedEvent) -> Result<HazardMap>;
}
```

### ProductDiscovery
```rust
#[async_trait]
pub trait ProductDiscovery {
    async fn discover_products(&self, event: &StandardizedEvent) -> Result<Vec<Product>>;
}
```

---

## 5. epic_core — Processing Pipeline

**File**: `crates/epic_core/src/processing/pipeline.rs`

### `run_analysis_pipeline()`
The main orchestrator function. Steps:

```rust
pub async fn run_analysis_pipeline(
    event: &StandardizedEvent,
    hazard_provider: Arc<dyn HazardDataProvider>,
    country_lookup: Arc<CountryLookupService>,
    world_pop: Arc<WorldPopService>,
    hdx_client: Arc<HdxClient>,
    extensions: Vec<AnalysisExtension>,
    progress_reporter: Option<Arc<ProgressReporter>>,
) -> Result<ExposureResult>
```

**Pipeline steps**:
1. Report progress: "Fetching hazard data"
2. `hazard_provider.fetch_hazard_details(event)` → `HazardMap`
3. Determine affected ISO3 codes from bbox intersection with country boundaries
4. For each affected country:
   a. Load WorldPop raster (1km global or 100m per-country)
   b. Load admin boundaries from HDX (COD-AB) or geoBoundaries fallback
   c. `calculate_exposure()` in `spawn_blocking` (CPU-intensive, parallel via rayon)
5. Merge results from all countries
6. Determine overall `RiskLevel`
7. Return `ExposureResult`

---

## 6. epic_core — Exposure Calculation

**File**: `crates/epic_core/src/processing/exposure.rs`

### `calculate_exposure()`
Dispatches to grid-based or polygon-based calculation:

```rust
pub fn calculate_exposure(
    hazard: &HazardMap,
    admin_boundaries: &AdminBoundaryService,
    world_pop: &WorldPopService,
    extensions: &[AnalysisExtension],
) -> Result<Vec<PopulationExposure>>
```

### Grid-based Exposure (`calculate_grid_exposure`)
- Iterates every pixel in the hazard grid using **rayon parallel iteration**
- **Intensity threshold**: `>= 3.0` (below is ignored)
- For each qualifying pixel:
  - Converts pixel position to lon/lat via GeoTransform
  - Looks up population from WorldPop raster
  - Maps intensity to band via `map_intensity_to_band()`
  - Finds containing admin unit via R-tree spatial index
- Uses `Aggregator` type: `HashMap<String, (AdminUnitInfo, BandMap, MetricsMap)>`
- `merge_aggregators()` combines parallel chunk results

### Polygon-based Exposure (`calculate_polygon_exposure`)
- Used for GDACS cyclone/flood polygons
- Computes disjoint zones via Boolean geometry operations
- Assigns highest-priority band to each disjoint zone
- Calculates zonal population sums

### `map_intensity_to_band()`
| Intensity | Band |
|---|---|
| 1.0–1.9 | `MMI_1` |
| 2.0–2.9 | `MMI_2` |
| 3.0–3.9 | `MMI_3` |
| 4.0–4.9 | `MMI_4` |
| 5.0–5.9 | `MMI_5` |
| 6.0–6.9 | `MMI_6` |
| 7.0–7.9 | `MMI_7` |
| 8.0–8.9 | `MMI_8` |
| 9.0–9.9 | `MMI_9` |
| ≥ 10.0 | `MMI_10+` |
| (For cyclones, Saffir-Simpson categories: TD, TS, CAT_1–CAT_5) |

### Risk Level Determination
- **High**: Band name contains `MMI_7`, `MMI_8`, `MMI_9`, `MMI_10`, `CAT_3`, `CAT_4`, `CAT_5`
- **Medium**: Band contains `MMI_5`, `MMI_6`, `TS`, `CAT_1`, `CAT_2`
- **Low**: Any other band with population > 0
- **None**: No affected population

---

## 7. epic_core — Raster-to-Contour Conversion

**File**: `crates/epic_core/src/processing/raster.rs`

### `raster_to_contours()`
Converts a grid of intensity values into GeoJSON polygon contour features.

```rust
pub fn raster_to_contours(
    values: &[f32],
    width: usize,
    height: usize,
    transform: &[f64; 6],
) -> FeatureCollection
```

**Algorithm**:
1. Flip values vertically (GDAL convention: top-left origin)
2. Pad grid by 1 pixel on each side (ensures closed contours)
3. Apply `contour` crate with thresholds: `[2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]`
4. Convert contour coordinates to geographic using the GeoTransform
5. Generate GeoJSON Features with properties: `{ "value": <threshold>, "band": "MMI_X" }`

---

## 8. epic_core — Services

### 8.1 WorldPopService
**File**: `crates/epic_core/src/services/worldpop.rs`

```rust
impl WorldPopService {
    pub async fn new_global_1km(cache_dir: Option<&str>) -> Result<Self>;
    pub async fn new_country_100m(iso3: &str, cache_dir: Option<&str>) -> Result<Self>;
}
```

- Loads GeoTIFF population rasters via GDAL
- Global 1km URL: `https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/0_Mosaicked/ppp_2020_1km_Aggregated.tif`
- Country 100m URL pattern: `https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/{ISO3}_100m_Population/ppp_2020_100m_{iso3}.tif`
- Building rasters also loaded similarly
- Supports optional bbox windowing for memory optimization

**Traits implemented**:
- `PopulationService`: `get_population_at_point(&Point)`, `get_population_in_polygon(&Polygon)` (rayon zonal sum), `get_population_in_bbox(&Rect)`
- `BuildingService`: Same interface for building count rasters

### 8.2 AdminBoundaryService (COD)
**File**: `crates/epic_core/src/services/cod.rs`

```rust
impl AdminBoundaryService {
    pub async fn load(iso3: &str, hdx_client: &HdxClient) -> Result<Self>;
}
```

- Downloads from HDX COD-AB (CKAN API at `data.humdata.org`)
- Falls back to geoBoundaries API: `https://www.geoboundaries.org/api/current/gbOpen/{ISO3}/ADM2/`
- Auto-discovers pcode/name fields from attribute names
- Transforms all geometries to WGS84 (EPSG:4326)
- Simplifies geometries with tolerance `1e-4`
- Builds R-tree spatial index (`rstar`)
- Pre-calculates total population per admin unit via raster zonal aggregation

### 8.3 OsmInfrastructureService
**File**: `crates/epic_core/src/services/osm.rs`

```rust
impl OsmInfrastructureService {
    pub async fn fetch_infrastructure(bbox: &Rect<f64>) -> Result<FeatureCollection>;
}
```

Queries **Overpass API** for:
- Hospitals, Clinics, Schools, Airports, Bridges, Tunnels, Railways, Community Centers

Features:
- R-tree spatial index for fast querying
- Bbox optimization/merging for large areas
- Deduplication by name + proximity (1km threshold)
- Retry with exponential backoff

### 8.4 CountryLookupService
**File**: `crates/epic_core/src/services/geo_lookup.rs`

```rust
impl CountryLookupService {
    pub async fn new(pool: PgPool) -> Result<Self>;
    pub async fn get_iso3_at_point(&self, point: &Point<f64>) -> Option<String>;
    pub async fn get_iso3s_in_bbox(&self, bbox: &Rect<f64>) -> Vec<String>;
}
```

Uses PostGIS queries: `ST_Contains` / `ST_DWithin` on `adm_boundaries_global` table.

### 8.5 HdxClient
**File**: `crates/epic_core/src/services/hdx.rs`

```rust
impl HdxClient {
    pub fn new() -> Self;
    pub async fn search_cod_ab(&self, iso3: &str) -> Result<Option<HdxDataset>>;
    pub async fn download_resource(&self, url: &str, dest: &Path) -> Result<()>;
}
```

Searches CKAN API at `https://data.humdata.org` for COD-AB datasets.

### 8.6 VulnerabilityService
**File**: `crates/epic_core/src/services/vulnerability.rs`

```rust
impl VulnerabilityService {
    pub fn load(path: &str) -> Result<Self>;
    pub fn get_value_at_point(&self, point: &Point<f64>) -> Option<f64>;
    pub fn get_mean_in_geometry(&self, geom: &Geometry<f64>) -> Option<f64>;
}
```

Loads GeoTIFF raster; provides point queries and zonal statistics (mean).

---

## 9. epic_provider_usgs — USGS Earthquake Provider

**File**: `crates/epic_provider_usgs/src/lib.rs`

### Data Source
- Feed URL: `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson`
- Individual event: `https://earthquake.usgs.gov/earthquakes/feed/v1.0/detail/{id}.geojson`

### EventFinder Implementation
- `find_new_events()`: Fetches the 4.5+ magnitude feed (past day), parses GeoJSON FeatureCollection
- `find_event_by_id()`: Constructs detail URL from event ID
- `find_events_by_date_range()`: Uses USGS `query` API with `starttime`/`endtime`

### HazardDataProvider Implementation
- `fetch_hazard_details()`: Tries ShakeMap grid.xml first; falls back to radial GMPE estimation
  1. **ShakeMap path**: Downloads `grid.xml` from `https://earthquake.usgs.gov/.../{id}/download/grid.xml`
  2. **GMPE fallback**: If no ShakeMap available, uses `simple_gmpe()` to estimate MMI on a synthetic grid

### GMPE Estimation
**File**: `crates/epic_provider_usgs/src/estimation.rs`

```rust
pub fn simple_gmpe(magnitude: f64, distance_km: f64) -> f64 {
    // MMI = 1.2 * M - 3.5 * log10(D) + 1.0
    1.2 * magnitude - 3.5 * distance_km.log10() + 1.0
}
```

- Generates a synthetic grid centered on epicenter
- Grid spans ±5° at 0.05° resolution (200×200 pixels)
- Calculates MMI at each grid cell center using the distance formula

### ShakeMap Loading
**File**: `crates/epic_provider_usgs/src/shakemap.rs`

- Downloads `grid.xml` (ShakeMap XML format)
- Loads via GDAL's `/vsimem/` virtual filesystem (in-memory)
- Extracts GeoTransform and grid values
- Returns `HazardGeometry::Grid`

---

## 10. epic_provider_gdacs — GDACS Multi-Hazard Provider

**File**: `crates/epic_provider_gdacs/src/lib.rs`

### Data Source
- RSS Feed: `https://www.gdacs.org/xml/rss.xml`
- KML hazard data: Per-event URLs from GDACS API

### EventFinder Implementation
- `find_new_events()`: Fetches RSS feed, parses `<item>` elements
- Extracts event type from `<gdacs:eventtype>` (TC, FL, EQ)
- Geographic location from `<georss:point>`
- Metadata includes: `gdacs_event_id`, `severity`, `population`, `gdacs_iso3`, `glide`

### HazardDataProvider Implementation
- `fetch_hazard_details()`: Downloads KML file, parses into `HazardGeometry::Polygons`

### KML Parser
**File**: `crates/epic_provider_gdacs/src/kml.rs`

Parses GDACS KML documents with complex structure:

```rust
pub fn parse_gdacs_kml(kml_text: &str) -> Result<HazardMap>
```

**Extracted features**:
- **Wind radii → Polygons**: Converts radius values (R34, R50, R64) to circular polygons
- **Forecast cones → Polygons**: Uncertainty cone geometries
- **Track points**: Individual advisory positions with timestamps
- **Track segments**: LineString connecting all positions
- **Alert envelopes**: Severity zone polygons

**Wind speed extraction**: Regex on KML name fields:
```rust
// Pattern: "64kt wind radius" or "Category 3 (96-112 kt)"
// Extracted via: r"(\d+)\s*kt"
```

**Filtering**: Removes degenerate polygons (< 4 coordinates or zero area).

---

## 11. epic_provider_reliefweb — ReliefWeb Product Discovery

**File**: `crates/epic_provider_reliefweb/src/lib.rs`

### Data Source
- Reports API: `https://api.reliefweb.int/v2/reports`
- Disasters API: `https://api.reliefweb.int/v2/disasters`

### Discovery Strategy (3-tier)
1. **GLIDE number**: If event metadata has `glide` or `gdacs:glide`, search by GLIDE code
2. **Disaster ID**: Search disasters API by hazard type + ISO3 + date → get disaster ID → fetch linked reports
3. **Fallback**: Direct report search by hazard type + country + recent date (last 7 days)

### EventFinder (stub)
- `find_new_events()` → empty (not an event source)
- `find_event_by_id()` → None

### ProductDiscovery Implementation
- Returns `Vec<Product>` with title, URL, type, category, issuer
- Limit: 50 reports per query
- Sorted by date descending

---

## 12. epic_coordinator — Event Ingestion Service

**File**: `crates/epic_coordinator/src/main.rs`

### Main Loop
```
loop {
    for each provider in [USGS, GDACS]:
        events = provider.find_new_events()
        for each event:
            1. Enrich with ISO3 (PostGIS point-in-polygon)
            2. insert_event_if_new() (ON CONFLICT DO NOTHING)
            3. Discover products from source provider
            4. Discover products from secondary providers (ReliefWeb)
            5. If AUTO_ANALYZE: create AnalysisJob → insert to DB → push ID to Redis
    sleep(120 seconds)
}
```

### Event Grouping (coordinator/db.rs)
New events are automatically grouped with nearby similar events:
- **Criteria**: Same hazard type + within 5° (~500km) + within 5 days
- If a match has a folder: add new event to same folder
- If a match has no folder: create new `event_folders` entry, link both events

### Job Queue (coordinator/queue.rs)
```rust
pub struct JobQueue { client: redis::Client }
impl JobQueue {
    pub async fn push_job_id(&self, job_id: Uuid) -> Result<()>;
    // Uses RPUSH to "epic_jobs" list
}
```

---

## 13. epic_worker — Analysis Worker

**File**: `crates/epic_worker/src/main.rs`

### Job Processing Loop
```
loop {
    job_record_id = BLPOP("epic_jobs", timeout=0)  // Block indefinitely
    job_record = get_job_record(db, id)

    if status != Pending: skip

    update_job_status(Processing)

    provider = match event.provider_name {
        "usgs" => UsgsProvider,
        "gdacs" => GdacsProvider,
    }

    result = run_analysis_pipeline(event, provider, ...)

    match result {
        Ok(exposure) =>
            save_exposure_result(db, exposure)
            update_job_status(Completed)
        Err(e) =>
            retries += 1
            if retries < 3: status = Pending, re-push to Redis
            else: status = Failed
    }
}
```

### Progress Reporting
- Publishes to Redis PubSub channel `epic:analysis:{event_uuid}`
- JSON payload: `{ event_id, status, message, current_step, total_steps }`

### Exposure Result Persistence (worker/db.rs)
```rust
pub async fn save_exposure_result(pool, result, provider_event_id, affected_iso3s)
```
- Creates `exposure_runs` record with status=SUCCESS
- Inserts all `exposure_details` rows (admin name, pcode, population_by_band, etc.)
- Updates `events` table: `infrastructure_geometry`, `bbox`, `risk_level`, `affected_iso3s`
- All within a single database transaction

---

## 14. epic_api — GraphQL API & Tile Server

**File**: `crates/epic_api/src/main.rs`

### Server Configuration
- Framework: Axum
- Port: 3000
- CORS: Allow all origins/methods/headers
- WebSocket endpoint for GraphQL subscriptions

### Routes
| Route | Handler | Description |
|---|---|---|
| `GET /` | `graphiql()` | GraphiQL IDE |
| `POST /` | `graphql_handler()` | GraphQL queries/mutations |
| `GET /ws` | WebSocket | GraphQL subscriptions |
| `GET /tiles/{z}/{x}/{y}` | `get_events_tile()` | MVT vector tiles for events |
| `GET /tiles/population/{z}/{x}/{y}` | `get_population_tile()` | PNG population heatmap tiles |
| `GET /tiles/admin2/{z}/{x}/{y}` | `get_admin2_tile()` | MVT vector tiles for ADM2 |
| `GET /report/{id}` | `get_event_report()` | Excel report download |

### GraphQL Schema (schema.rs)

**Queries**:
- `events() → [Event]` — Latest 50 events, ordered by time DESC
- `event(id: UUID) → Event` — Single event by ID
- `eventFolders() → [EventFolder]` — All event groups
- `eventFolder(id: UUID) → EventFolder` — Single folder with filtered events
- `exposureRuns(eventId: UUID) → [ExposureRun]` — Exposure analysis runs
- `productOptions() → ProductMetadataOptions` — Distinct categories/types/issuers

**EventFolder.events() filters**:
- `hazardTypes: [String]`
- `riskLevels: [RiskLevel]`
- `minRichter` / `maxRichter: Float`
- `affectedCountries: [String]`
- `maxAgeHours: Int`

**Mutations**:
- `createEventFolder(name, description) → EventFolder`
- (Analysis trigger mutations also present)

**Event complex fields**:
- `geometry()` — Lazily fetches hazard geometry if not cached; saves to DB after fetch
- `infrastructure()` — Returns infrastructure GeoJSON if present
- `products(productType, productCategory, issuerName)` — Filtered products
- `folder()` — Parent EventFolder

### Tile Generation (tiles.rs)

**Event tiles** (`get_events_tile`):
- PostGIS ST_AsMVT for vector tiles
- Filters: `risk_level NOT IN ('NONE', 'UNKNOWN')`
- 4096 extent, 256 buffer

**Population heatmap tiles** (`get_population_tile`):
- 256×256 PNG per tile
- Per-pixel WorldPop query via `tile_pixel_to_lonlat()` → `get_population_at_point()`
- **Color scale** (log-scaled alpha):

| Population | Color |
|---|---|
| ≤ 0 | Transparent |
| 0–1 | Blue (0, 0, 255) |
| 1–10 | Green (0, 255, 0) |
| 10–100 | Yellow (255, 255, 0) |
| 100+ | Red (255, 0, 0) |
| Alpha | `ln(pop) * 20`, capped at 255 |

**ADM2 tiles** (`get_admin2_tile`):
- Two layers in one MVT: `boundaries` (polygons) and `labels` (points via ST_PointOnSurface)
- Properties: `admin_name`, `admin_pcode`, `iso3`

### Tile Coordinate Conversion
```rust
fn tile_to_bbox(z, x, y) -> BBox;            // Tile → Web Mercator EPSG:3857 bbox
fn tile_pixel_to_lonlat(z, x, y, px, py);    // Tile pixel → WGS84 lon/lat
```

### Report Generation (publishing.rs)
- Fetches event + latest exposure_run + exposure_details from DB
- Sorts exposures by total affected population (descending)
- Calls `publisher.compile_excel_report(contents)`
- Returns as `.xlsx` download with filename `{event_name}_report.xlsx`

---

## 15. epic_publisher — Excel Report Generation

**File**: `crates/epic_publisher/src/lib.rs`

### ExcelReportContents (model)
```rust
pub struct ExcelReportContents {
    pub title: String,
    pub event_type: String,
    pub date: String,
    pub exposures: Vec<ExcelExposure>,
}

pub struct ExcelExposure {
    pub admin_name: String,
    pub admin_pcode: Option<String>,
    pub total_population: i32,
    pub population_by_band: HashMap<String, u32>,
    pub infrastructure_by_band: HashMap<String, HashMap<String, u32>>,
}
```

### Report Structure
Uses `rust_xlsxwriter` to generate two tabs:

**Tab 1: "Population"**
| Admin Name | P-Code | Total Population | MMI_3 | MMI_4 | ... |
|---|---|---|---|---|---|

**Tab 2: "Infrastructure"**
| Admin Name | P-Code | hospitals | schools | bridges | ... |
|---|---|---|---|---|---|

Infrastructure counts are aggregated across all bands per admin unit.

---

## 16. epic_cli — Command-Line Interface

**File**: `crates/epic_cli/src/main.rs`

### Commands (clap subcommands)

| Command | Arguments | Description |
|---|---|---|
| `analysis` | `--provider usgs\|gdacs`, `--event-id` (optional) | Run analysis for specific or latest event from current feed |
| `import-event` | `--provider`, `--event-id`, `--gdacs-type` (optional) | Import specific event by ID from provider API |
| `backfill` | `--provider`, `--start` (ISO8601), `--end` (ISO8601) | Import+analyze events in date range |
| `import-adm-data` | — | Import global ADM0/ADM2 boundaries from geoBoundaries to Postgres |
| `migrate` | — | Run sqlx database migrations |
| `purge` | — | Delete ALL events, exposure data, and folders (destructive) |

### Provider Factory
```rust
fn get_provider(t: ProviderType) -> (Arc<dyn EventFinder>, Arc<dyn HazardDataProvider>) {
    match t {
        Usgs => { let p = Arc::new(UsgsProvider::new()); (p.clone(), p) }
        Gdacs => { let p = Arc::new(GdacsProvider::new()); (p.clone(), p) }
    }
}
```

### Logging (logging.rs)
```rust
pub fn init_logging() {
    let filter = EnvFilter::try_from_default_env().unwrap_or("info");
    tracing_subscriber::fmt().with_env_filter(filter).with_target(true).init();
}
```

---

## 17. Python: generate_maila_track_map.py

**File**: `scripts/generate_maila_track_map.py`

### Purpose
Generates two storm track maps for TC Maila using GDACS/JTWC best-track data.

### Constants & Paths
```python
BASE_DIR = Path(__file__).resolve().parent.parent
TRACK_CSV = BASE_DIR / "data" / "events" / "maila-slb" / "track" / "maila_track.csv"
OUTPUT_DIR = BASE_DIR / "output" / "maila-slb" / "maps" / "slb" / "track"

SLB_ADM0 = BOUNDARY_DIR / "slb" / "adm0" / "slb_admbnda_adm0.shp"
SLB_ADM1 = BOUNDARY_DIR / "slb" / "adm1" / "slb_admbnda_adm1.shp"
PNG_ADM0 = BOUNDARY_DIR / "png" / "png_admin0.shp"
```

### Saffir-Simpson Color Palette
```python
SS_COLORS = {
    "TD": "#5B9BD5",    # Tropical Depression — blue
    "TS": "#00B050",    # Tropical Storm — green
    "C1": "#FFFF00",    # Category 1 — yellow
    "C2": "#FFC000",    # Category 2 — amber
    "C3": "#FF6600",    # Category 3 — orange
    "C4": "#FF0000",    # Category 4 — red
    "C5": "#CC00CC",    # Category 5 — purple
    "EX": "#808080",    # Extratropical — grey
}

SS_LABELS = {
    "TD": "Tropical Depression",
    "TS": "Tropical Storm",
    "C1": "Category 1", "C2": "Category 2",
    "C3": "Category 3", "C4": "Category 4",
    "C5": "Category 5", "EX": "Extratropical",
}
```

### Functions

#### `build_track_gdf() → GeoDataFrame`
- Reads `maila_track.csv` with columns: `lat`, `lon`, `datetime`, `wind_kt`, `wind_kmh`, `category`, `r34_ne`, `r34_se`, `r34_sw`, `r34_nw`
- Creates Point geometries, CRS EPSG:4326

#### `plot_regional_track(track_gdf) → Path`
**Map 1: Regional track view** — `maila_storm_track.png`

- **Figure**: 16×10 inches, white background
- **Ocean**: `#D6EAF8` (light blue)
- **Land colors**: PNG = `#D7CCC8`, SLB = `#E8DCC8`
- **Track rendering**:
  - Line segments colored by category (SS_COLORS)
  - Line width: 3.5, solid_capstyle="round"
  - Points: 60px at 00Z positions, 18px otherwise
  - Black edge on all points (0.5px)
- **Date labels**: At 00Z positions, format "MM-DD", 7pt bold, white stroke outline
- **Peak intensity**: Star marker (★) at `wind_kt.idxmax()`, annotated with wind speed
- **Hurricane-force wind radius**: Dashed red circle, radius 1.5°
- **Country labels**: Bold, brown (#5D4037), white path effect stroke
- **Key location annotations**: Honiara, Choiseul, Western Province
- **Extent**: lon 150–160, lat -11.5 to -5.5
- **Grid**: 0.3px, #999999, alpha 0.5
- **Legend**: Saffir-Simpson scale + peak intensity marker
- **Attribution**: GLIDE number, GDACS reference, JTWC source, OCHA COD-AB, CRS note
- **DPI**: 200

#### `plot_affected_area_track(track_gdf) → Path`
**Map 2: Affected provinces zoom** — `maila_track_affected.png`

- **Affected provinces**: `{"Choiseul", "Western", "Rennell-Bell"}` highlighted in `#FFCDD2` (light red)
- **Non-affected**: `#F5F5F5` (light grey)
- **Wind radius visualization**: TS-force (34kt) radius circles at 00Z positions
  - Radius: average of R34 quadrants, converted from nm to degrees (÷60)
  - Fill: `#00B050`, alpha 0.08 (very faint green)
- **Province labels**: Red (#B71C1C) from centroid of affected polygons
- **Extent**: lon 150–159, lat -11.5 to -5.5
- **DPI**: 200

### Missing Data Handling
- Checks `TRACK_CSV.exists()` before proceeding
- Boundary files checked with `.exists()` — skips layer if absent
- Wind radius: `r34_avg > 0` check before drawing circle

---

## 18. Python: generate_maila_maps.py

**File**: `scripts/generate_maila_maps.py`

### Purpose
Generates province-level severity choropleth maps for PNG and Solomon Islands.

### Severity Color Scale (OCHA JIAF-based)
```python
SEVERITY_COLORS = {
    0: "#E0E0E0",   # Not affected (grey)
    1: "#FFF9C4",   # Phase 1 – Minimal impact (pale yellow)
    2: "#FFE082",   # Phase 2 – Low impact (amber)
    3: "#FFB74D",   # Phase 3 – Moderate impact (light orange)
    4: "#FF8A65",   # Phase 4 – High impact (medium orange)
    5: "#E65100",   # Phase 5 – Extreme impact (deep orange)
}

SEVERITY_LABELS = {
    0: "Not affected",
    1: "Phase 1 – Minimal impact / adequate conditions",
    2: "Phase 2 – Low impact",
    3: "Phase 3 – Moderate impact",
    4: "Phase 4 – High impact",
    5: "Phase 5 – Extreme impact / critical conditions",
}
```

### Hardcoded Severity Assignments
```python
PNG_SEVERITY = {
    "East New Britain Province": 3,
    "Autonomous Region of Bougainville": 4,
    "Milne Bay Province": 4,
    "West New Britain Province": 2,
    "Morobe Province": 2,
    "Northern (Oro) Province": 2,
    "New Ireland Province": 2,
}

SLB_SEVERITY = {
    "Western": 3,
    "Choiseul": 3,
    "Isabel": 2,
    "Guadalcanal": 2,
}
```

### Functions

#### `load_data() → (png_gdf, slb_gdf)`
- Loads PNG admin1 and SLB admin1 shapefiles
- Maps severity from dicts above; fills NaN with 0
- Adds `label` column (strips " Province" from names)
- Ensures CRS = EPSG:4326

#### `plot_regional_overview(png, slb)` → `maila_regional_overview.png`
- **Figure**: 18×10 inches
- Both countries plotted, colored by severity
- Province annotations for severity ≥ 1 (using `representative_point()`)
- Label style: bold, white rounded bbox with 85% alpha
- **Extent**: lon 145–165, lat -12 to -2
- Grid: alpha 0.2
- Legend: Full 6-phase severity scale
- **DPI**: 300

#### `plot_png_detail(png)` → `maila_png_detail.png`
- **Figure**: 14×10 inches
- PNG only, extent: lon 145–158, lat -12 to -2
- Same labeling/legend pattern
- **DPI**: 300

#### `plot_slb_detail(slb)` → `maila_si_detail.png`
- **Figure**: 14×8 inches
- SLB only
- **DPI**: 300

#### `add_legend(fig, used_phases=None)`
- Always shows full severity scale
- Positioned at lower center, ncol up to 6
- frameon=True, fancybox=True

#### `add_attribution(fig)`
- Text: "OCHA RAG / OCHA HPCS Geneva"
- Position: (0.99, 0.99), right-aligned, top, grey

#### `annotate_provinces(ax, gdf, min_severity=1, fontsize=9)`
- Labels placed at `representative_point()` (not centroid — handles non-convex shapes)
- White rounded background box

---

## 19. Python: generate_maila_analysis_maps.py

**File**: `scripts/generate_maila_analysis_maps.py`

### Purpose
Advanced analysis maps using IDA assessment data — severity, IDA points, housing damage, population.

### Dependencies
- Imports from `mapping_slb.core`: all constants/colors
- Imports from `mapping_slb.boundaries`: boundary loaders
- Optional import of `mapping.basemap`: `add_basemap`, `add_scalebar`, `add_north_arrow`
- Imports from `ida_maila.core`: `load_ida`, `aggregate_by_ward`

### Configuration
```python
_USE_BASEMAP = True   # Set False to skip tile fetching (faster)
_MAP_DPI = 150        # Lower for dev; 300 for production
```

### Functions

#### `map_severity_overview()` → `severity/severity_overview.png`
Province-level choropleth of severity phase.
- Colors provinces by severity using `merge_severity_to_provinces()` (max ward phase per province)
- Optional ESRI basemap overlay (CartoDB.Positron, alpha=0.3)
- Labels with phase number for affected provinces
- **Extent**: lon 155–162, lat -10 to -5.5
- Severity legend at bottom

#### `map_severity_ward()` → `severity/severity_ward.png`
Ward-level dot map from IDA assessment GPS centroids.
- Calculates mean lat/lon per ward from IDA GPS records
- Dot size proportional to `population_assessed` (÷50, clamped 30–300)
- Dot color from severity phase
- Labels show ward name + "Ph{phase}"
- **Extent**: lon 155.5–161, lat -9.5 to -6

#### `map_ida_points()` → `ida/ida_points.png`
Individual GPS point locations from IDA assessments.
- Province color coding:
  ```python
  {"Choiseul": "#1E88E5", "Western": "#E53935", "Rennell-Bell": "#43A047"}
  ```
- Point size: 28px, alpha 0.85, black edge
- Extent auto-calculated from point bounds + 0.3° padding
- SLB bounding box filter: lon 150–172, lat -13 to -4

#### `map_housing_damage()` → `housing/housing_damage.png`
Ward centroid bubble map sized by total damaged houses, colored by damage percentage.
- **Damage color scale**:
  ```python
  {0: "#C6E0B4",  # < 5% damaged (green)
   1: "#FFE082",  # 5-25% damaged (amber)
   2: "#FFB74D",  # 25-50% damaged (orange)
   3: "#FF8A65",  # 50-80% damaged (dark orange)
   4: "#E65100"}  # > 80% damaged (deep orange)
  ```
- Bubble size: `max(40, min(400, total_damaged * 2))`
- Label shows ward name + damaged count

#### `map_population_assessed()` → `population/population_assessed.png`
Ward centroid bubble map sized by population assessed, colored by severity phase.
- Bubble size: `max(40, min(500, pop / 30))`
- Label shows ward name + population with comma formatting

#### `generate_all_maps() → dict`
Orchestrator that calls all 5 map functions. Returns dict of `map_name → Path`.

#### `_load_ida_points() → GeoDataFrame | None`
- Loads IDA records, filters to SLB bounding box
- Returns GeoDataFrame with columns: geometry, ward, province, h_damage_level, severity

#### `_add_severity_legend(fig, used_phases=None)`
- Severity color patches at bottom center
- ncol up to 6

#### `_add_attribution(fig)`
- "OCHA HPCS/A&A Cell" at (0.99, 0.99)

### CLI Arguments
```
--suite {all, severity, ida, housing, population}
```

---

## 20. Python: scripts/mapping_slb/

### 20.1 `__init__.py`
Module docstring only:
> "Solomon Islands mapping module — generates severity and IDA maps. Uses the shared mapping infrastructure adapted for the SLB administrative hierarchy (Province/Constituency/Ward)."

### 20.2 `core.py`

**Constants & Paths**:
```python
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent  # workspace root

BOUNDARIES_DIR = PROJECT_ROOT / "data" / "boundaries" / "slb"
ADM1_SHP = BOUNDARIES_DIR / "adm1" / "slb_admbnda_adm1.shp"
ADM2_SHP = BOUNDARIES_DIR / "adm2" / "slb_admbnda_adm2.shp"
ADM3_SHP = BOUNDARIES_DIR / "adm3" / "slb_admbnda_adm3.shp"
ADM0_SHP = BOUNDARIES_DIR / "adm0" / "slb_admbnda_adm0.shp"

EVENTS_DIR = PROJECT_ROOT / "data" / "events" / "maila-slb"
SEVERITY_CSV = EVENTS_DIR / "severity" / "maila_severity.csv"

OUTPUT_ROOT = PROJECT_ROOT / "output" / "maila-slb" / "maps" / "slb"
```

**Severity Color Scale** (differs slightly from generate_maila_maps.py):
```python
SEVERITY_COLORS = {
    0: "#E0E0E0",   # No Data (grey)
    1: "#C6E0B4",   # Phase 1 - Minimal (light green)
    2: "#A4C639",   # Phase 2 - Low impact (green-yellow)
    3: "#FFF67A",   # Phase 3 - Moderate (yellow)
    4: "#F4811F",   # Phase 4 - High impact (orange)
    5: "#C80000",   # Phase 5 - Extreme (dark red)
}

SEVERITY_LABELS = {
    0: "No Data",
    1: "Phase 1 - Minimal impact",
    2: "Phase 2 - Low impact",
    3: "Phase 3 - Moderate impact",
    4: "Phase 4 - High impact",
    5: "Phase 5 - Extreme impact",
}
```

**Figure Defaults**:
```python
DPI = 300
FIGSIZE_WIDE = (16, 10)
FIGSIZE_PORTRAIT = (10, 14)
OCEAN_COLOR = "#D6EAF8"
LAND_COLOR = "#F5F5F5"
BORDER_COLOR = "#333333"
LABEL_FONT_SIZE = 8
TITLE_FONT_SIZE = 14
```

**ESRI Basemap Tile Sources**:
```python
TILES_LIGHT = "CartoDB.Positron"
TILES_OCEAN = "Esri.OceanBasemap"
TILES_SAT = "Esri.WorldImagery"
TILES_TERRAIN = "Esri.WorldShadedRelief"
```

**Ward → Province Mapping** (by numeric prefix):
```python
WARD_PROVINCE = {
    "101": "Choiseul", "102": "Choiseul", ..., "107": "Choiseul",
    "201": "Western", "202": "Western", ..., "210": "Western",
    "502": "Rennell-Bell",
}
```

**`get_province_for_ward(ward_name: str) → str`**:
Extracts 3-digit prefix from ward name to look up province.

### 20.3 `boundaries.py`

**Boundary Loaders**:
```python
def load_adm1() -> gpd.GeoDataFrame:    # 10 provinces
def load_adm2() -> gpd.GeoDataFrame:    # 50 constituencies
def load_adm3() -> gpd.GeoDataFrame:    # 183 wards
def load_adm0() -> gpd.GeoDataFrame:    # Country outline
```
All loaders:
- Read from shapefile paths defined in `core.py`
- Auto-reproject to EPSG:4326 if needed

**`load_severity() → pd.DataFrame`**:
- Reads `maila_severity.csv`
- Expected columns: `ward`, `province`, `constituency`, `severity_phase`, `severity_label`, `confidence`, `population_assessed`
- Coerces `severity_phase` to int, fills NaN with 0
- Returns empty DataFrame if CSV doesn't exist

**`merge_severity_to_provinces(gdf, sev) → gpd.GeoDataFrame`**:
- Groups severity by province, takes **max** phase
- Left-joins onto ADM1 boundaries via `ADM1_NAME` ↔ `province`
- Fills unmatched provinces with phase 0

---

## 21. Cross-Cutting Patterns Summary

### Data Loading & Transformation

| Pattern | EPIC (Rust) | Python Scripts |
|---|---|---|
| Raster loading | GDAL via `gdal::Dataset::open()` or `/vsimem/` | Not used (shapefile-only) |
| Vector loading | GDAL/OGR for GDB/SHP, auto-discover fields | GeoPandas `gpd.read_file()` |
| CRS handling | Transform to WGS84 via GDAL | `gdf.to_crs("EPSG:4326")` |
| Spatial indexing | `rstar::RTree` | GeoPandas built-in (via shapely) |
| Data source | WorldPop GeoTIFF, USGS API, GDACS RSS/KML | Local shapefiles, CSV files |

### Rendering / Plotting Logic

| Aspect | Python Implementation |
|---|---|
| Figure creation | `plt.subplots(figsize=...)`, white facecolor |
| Ocean/water | `ax.set_facecolor("#D6EAF8")` |
| Land polygons | `gdf.plot(ax=ax, color=..., edgecolor=..., linewidth=...)` |
| Color mapping | Dict lookup by severity/category → hex color |
| Basemap tiles | `add_basemap(ax, source="CartoDB.Positron", alpha=0.3)` (optional) |
| Province labels | `ax.annotate()` at `representative_point()` with white bbox |
| Track lines | Segment-by-segment `ax.plot()` colored by category |
| Track points | `ax.scatter()` with size variation (00Z = large) |
| Date labels | `ax.annotate()` with offset points + white path effect stroke |
| Peak marker | Star marker (★) with arrow annotation |
| Scale bar | `add_scalebar(ax)` from mapping.basemap module |
| North arrow | `add_north_arrow(ax)` from mapping.basemap module |

### Legend / Annotation / Attribution

| Pattern | Implementation |
|---|---|
| Severity legend | `mpatches.Patch()` → `fig.legend(loc="lower center", ncol=6)` |
| Track legend | `Line2D()` handles with marker/color → `ax.legend(loc="upper right")` |
| OCHA attribution | `fig.text(0.99, 0.99, "OCHA HPCS/A&A Cell", fontsize=8, color="#888888")` |
| Source citation | `fig.text(0.5, 0.005, "GLIDE: ... | GDACS ... | Prepared: ...", fontsize=6)` |
| Label strokes | `matplotlib.patheffects.withStroke(linewidth=2, foreground="white")` |
| Label boxes | `bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.85)` |

### Map Extent / Bounds Management

| Map | Longitude | Latitude |
|---|---|---|
| Regional track | 150–160 | -11.5 to -5.5 |
| Affected track | 150–159 | -11.5 to -5.5 |
| Regional overview | 145–165 | -12 to -2 |
| PNG detail | 145–158 | -12 to -2 |
| Severity overview | 155–162 | -10 to -5.5 |
| Ward severity | 155.5–161 | -9.5 to -6 |
| IDA points | Auto from bounds + 0.3° pad | Auto from bounds + 0.3° pad |
| Housing damage | 155.5–161 | -9.5 to -6 |
| Population assessed | 155.5–161 | -9.5 to -6 |

### Missing Data / Graceful Degradation

| Scenario | Handling |
|---|---|
| Track CSV missing | Error message + early return |
| Boundary shapefile missing | `.exists()` check → skip layer |
| No GPS points in IDA | Returns `None`, prints "skipping" |
| No severity data | Returns empty DataFrame, functions print "skipping" |
| Basemap tiles unavailable | `try/except` → falls back to solid ocean color |
| Ward has no GPS records | Skipped in bubble maps |
| Population is 0 or NaN | Coerced to 0, minimum bubble size enforced |
| EPIC: ShakeMap unavailable | Falls back to GMPE synthetic grid estimation |
| EPIC: HDX COD-AB unavailable | Falls back to geoBoundaries API |
| EPIC: OSM Overpass fails | Exponential backoff retry |
| EPIC: Redis connection lost | 5s sleep + retry loop |
| EPIC: Analysis job fails | Retries up to 3x, then marks Failed |

---

*Generated: comprehensive technical reference covering all function signatures, constants, color palettes, rendering logic, data loading, legends/annotations/attribution, map bounds, and missing data patterns.*
