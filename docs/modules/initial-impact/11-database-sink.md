# 11 — Database Sink Specification

> Roadmap ID: II-HR6.01  
> Status: draft  
> Priority: P2 — specification only, no implementation yet  
> Depends on: II-HR4.02, II-HR5.01

## Purpose

Define the PostGIS-ready schema for persisting initial impact activations,
exposure results, and confidence metadata. This enables:

1. Multi-event querying and comparison dashboards.
2. Temporal tracking of estimate evolution during an event lifecycle.
3. Geospatial queries against exposure polygons.
4. Integration with downstream A&A Cell activation workflows.

## Design Constraints

- Schema must accommodate the existing JSON output contracts without loss.
- All geometry columns use EPSG:4326 (WGS84).
- Tables are append-friendly: new events insert, updates create new versions.
- No deletion of historical records — use `superseded_by` versioning.
- Must work with PostgreSQL 15+ and PostGIS 3.4+.

## Schema Overview

```
┌──────────────────┐     ┌──────────────────────┐
│   activation     │────▶│   exposure_record     │
└──────────────────┘     └──────────────────────┘
        │                         │
        │                         ▼
        │                ┌──────────────────────┐
        │                │  population_exposure  │
        │                └──────────────────────┘
        │                         │
        │                         ▼
        │                ┌──────────────────────┐
        │                │  infra_exposure       │
        │                └──────────────────────┘
        │
        ▼
┌──────────────────┐     ┌──────────────────────┐
│   confidence     │────▶│   data_gap            │
└──────────────────┘     └──────────────────────┘
```

## Table Definitions

### `activation`

Stores the A&A Cell activation decision and event metadata.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `event_slug` | TEXT NOT NULL | Canonical event identifier |
| `event_name` | TEXT | Human-readable event name |
| `hazard_type` | TEXT | TC, EQ, FL, etc. |
| `activation_level` | TEXT | A1, A2, A3 |
| `selected_countries` | TEXT[] | ISO3 array |
| `candidate_countries` | TEXT[] | All candidate ISO3s |
| `activated_at` | TIMESTAMPTZ | When activation was created |
| `geometry_source` | TEXT | gdacs, ibtracs, jtwc, manual |
| `geometry_type` | TEXT | observed, best_track, forecast |
| `bbox` | geometry(Polygon, 4326) | Event bounding box |
| `source_event_ids` | JSONB | {gdacs_id, reliefweb_id, ...} |
| `metadata` | JSONB | Full activation.json content |
| `version` | INTEGER DEFAULT 1 | Increments on re-activation |
| `superseded_by` | UUID NULL | Points to newer version |
| `created_at` | TIMESTAMPTZ DEFAULT NOW() | |

**Indexes:** `event_slug`, `hazard_type`, `activated_at`, GIST on `bbox`.

### `exposure_record`

One row per admin unit × event, storing the overlay result.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `activation_id` | UUID NOT NULL | FK → activation.id |
| `event_slug` | TEXT NOT NULL | Denormalized for fast queries |
| `iso3` | TEXT NOT NULL | Country |
| `admin_level` | INTEGER | 0, 1, 2 |
| `admin_name` | TEXT | |
| `admin_pcode` | TEXT | COD-AB p-code |
| `parent_pcode` | TEXT | |
| `max_band` | TEXT | wind_64kt, wind_50kt, wind_34kt |
| `area_km2_wind_64kt` | NUMERIC(12,2) | |
| `area_km2_wind_50kt` | NUMERIC(12,2) | |
| `area_km2_wind_34kt` | NUMERIC(12,2) | |
| `area_km2_total` | NUMERIC(12,2) | |
| `intersection_geom` | geometry(MultiPolygon, 4326) | Union of band intersections |
| `source_flags` | TEXT | |
| `created_at` | TIMESTAMPTZ DEFAULT NOW() | |

**Indexes:** `activation_id`, `event_slug`, `iso3`, `admin_pcode`, GIST on `intersection_geom`.

### `population_exposure`

Population estimates per admin unit × band.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `exposure_record_id` | UUID NOT NULL | FK → exposure_record.id |
| `band_id` | TEXT NOT NULL | wind_64kt, wind_50kt, wind_34kt |
| `population` | INTEGER | Exposed population in this band |
| `population_cumulative` | INTEGER | Cumulative from highest band |
| `raster_source` | TEXT | e.g., worldpop_constrained_2023 |
| `raster_year` | INTEGER | |
| `codps_applied` | BOOLEAN DEFAULT FALSE | |
| `codps_scale_factor` | NUMERIC(6,4) NULL | If applied |
| `created_at` | TIMESTAMPTZ DEFAULT NOW() | |

**Indexes:** `exposure_record_id`, `band_id`.

### `infra_exposure`

Infrastructure exposure per admin unit × band.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `exposure_record_id` | UUID NOT NULL | FK → exposure_record.id |
| `band_id` | TEXT NOT NULL | |
| `health_facilities` | INTEGER DEFAULT 0 | |
| `education_facilities` | INTEGER DEFAULT 0 | |
| `airports` | INTEGER DEFAULT 0 | |
| `ports` | INTEGER DEFAULT 0 | |
| `bridges` | INTEGER DEFAULT 0 | |
| `road_km` | NUMERIC(10,2) DEFAULT 0 | |
| `source` | TEXT | osm, cod_ps, manual |
| `query_timestamp` | TIMESTAMPTZ | When OSM/source was queried |
| `created_at` | TIMESTAMPTZ DEFAULT NOW() | |

**Indexes:** `exposure_record_id`, `band_id`.

### `confidence`

Confidence assessment per activation version.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `activation_id` | UUID NOT NULL | FK → activation.id |
| `overall` | TEXT NOT NULL | high, medium, low |
| `score` | NUMERIC(4,2) | 0.00–1.00 |
| `source_disagreement` | TEXT | matched, no_external_estimate, conflict, etc. |
| `factors` | JSONB | Full factor breakdown |
| `evidence` | JSONB | EvidenceMetadata as JSON |
| `computed_at` | TIMESTAMPTZ DEFAULT NOW() | |

**Indexes:** `activation_id`, `overall`.

### `data_gap`

Structured data gap records for traceability.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `confidence_id` | UUID NOT NULL | FK → confidence.id |
| `source` | TEXT NOT NULL | worldpop, cod_ps, osm, etc. |
| `status` | TEXT NOT NULL | unavailable, timeout, stale, etc. |
| `message` | TEXT | Analyst-readable explanation |
| `iso3` | TEXT NULL | Country-specific gap |
| `confidence_penalty` | NUMERIC(4,2) | Score reduction |
| `fallback_used` | TEXT NULL | What was used instead |
| `retry_attempted` | BOOLEAN DEFAULT FALSE | |
| `created_at` | TIMESTAMPTZ DEFAULT NOW() | |

**Indexes:** `confidence_id`, `source`.

## Migration Strategy

1. **Phase 1 (current):** JSON file outputs remain primary. No database dependency.
2. **Phase 2:** Add optional `--sink postgres` flag to `run-exposure`. Writes to database after JSON output. Database is write-only; reads still use JSON.
3. **Phase 3:** Dashboard and comparison queries read from database. JSON remains the source-of-truth for the analyst CLI.
4. **Phase 4:** Database becomes primary store; JSON export is generated from database on demand.

## Write Path

```python
# Pseudocode for database sink
def write_to_database(slug: str, result: InitialImpactResult, confidence: ConfidenceResult):
    with get_connection() as conn:
        activation_id = upsert_activation(conn, slug, result)
        for record in result.exposure_records:
            record_id = insert_exposure_record(conn, activation_id, record)
            insert_population_exposure(conn, record_id, record.pop_results)
            insert_infra_exposure(conn, record_id, record.infra_results)
        confidence_id = insert_confidence(conn, activation_id, confidence)
        for gap in confidence.structured_gaps:
            insert_data_gap(conn, confidence_id, gap)
```

## Connection Configuration

```yaml
# config/database.yaml (not committed — use .env or secrets manager)
database:
  host: ${DB_HOST:-localhost}
  port: ${DB_PORT:-5432}
  name: ${DB_NAME:-aa_tools}
  user: ${DB_USER:-aa_tools}
  schema: initial_impact
  ssl_mode: require
  pool_size: 5
```

## Acceptance Criteria

1. Schema DDL can be applied to a fresh PostgreSQL 15 + PostGIS 3.4 instance without errors.
2. A complete `initial_impact.json` output can be round-tripped: written to database and read back with no data loss.
3. Spatial queries work: "find all activations where bbox intersects a given country geometry."
4. Version tracking works: re-running exposure for the same event creates a new version without deleting the old one.
5. Data gaps from confidence scoring are individually queryable.

## Open Questions

- Should building exposure get its own table or merge into `infra_exposure`?
- Should SDR manifest/source index have a database representation?
- What retention policy for superseded versions?
- Should the database schema version be tracked in the same database or externally?

## Not In Scope

- Alembic migration scripts (deferred to implementation phase).
- Connection pooling configuration (depends on deployment target).
- Read API / REST endpoints (future A&A Cell Activation API concern).
- Real-time streaming ingestion (future NATS worker concern).
