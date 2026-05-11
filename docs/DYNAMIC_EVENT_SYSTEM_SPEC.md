# Dynamic Event System Spec

> Last updated: 10 May 2026

## Purpose

This spec defines how A-A-Tools should move from event-specific cyclone workflows to a dynamic system that can discover new tropical cyclone events, ingest exposure and impact evidence from multiple sources, harmonise those sources, update maps and analysis products, and provide structured inputs to a separate OCHA RAG-based Situation Analysis workflow.

The immediate target is tropical cyclone and typhoon events. The design should stay hazard-aware rather than cyclone-only so later hazards can reuse the same ingestion, source index, geography, SDR, and product contracts.

## Research Baseline

### OCHA CHD Storm Harmonisation

The OCHA CHD storm impact harmonisation dashboard at `https://ocha-dap.github.io/ds-storm-impact-harmonisation/` is a static client dashboard backed by two public JSON files:

- `assets/exposure_data.json`: country-level storm exposure records.
- `assets/adm1_exposure_data.json`: admin-1 storm exposure records.

As checked on 10 May 2026, the public dashboard JSON had:

| Dataset | Rows | Unique storms | Geographic coverage |
|---|---:|---:|---:|
| Country exposure | 623 | 187 | 62 ISO3 areas |
| Admin-1 exposure | 2,546 | 188 | 63 ISO3 areas |

The public dashboard fields include:

- Storm identity: `sid`, `storm_id`, `name`, `season`, `atcf_id`, `event_id`, `episode_id`, `from_date`, `genesis_basin`, `source`, `alert_level`.
- Geography: `iso3`, `country_name`, and for admin-1 `adm1_name`, `adm1_type`, `fips_admin`, `gmi_admin`.
- Exposure estimates: `pop_34kt_*`, `pop_50kt_*`, `pop_64kt_*`, where source suffixes are `adam`, `gdacs`, and `chd`.

The OCHA CHD GitHub `main` branch only exposes a minimal README and license, but the `gdacs-adam-data` branch contains the relevant pipeline design. The branch README says the workflow runs:

```text
adam_historical_exposure.py
gdacs_historical_exposure.py
join_historical_exposure.py
```

The pipeline code shows the harmonisation approach:

- ADAM source: WFP ADAM OGC API Features endpoint, `adam.adam_ts_events`, latest episode per event, population CSV URL, ADM0 and ADM1 exposure at 60/90/120 km/h converted to cumulative 34/50/64 kt-style thresholds.
- GDACS source: GDACS API `geteventlist/search`, latest episode data, `getimpact` datums for country and alert/admin exposure, 34 kt and 64 kt thresholds.
- CHD source: `adm0_ibtracs_exp_all.parquet`, joined by `sid` and `iso3`, country-level only in the public dashboard output.
- Storm identity harmonisation: ADAM/GDACS records are joined to IBTrACS storm metadata using season/name, then joined on shared metadata columns.
- Output contract: one record per storm and geography, with source-specific exposure columns rather than forcing one source to overwrite another.

The useful lesson for this repository is not the dashboard UI. It is the data contract: keep source-specific exposure estimates side by side, preserve storm IDs from GDACS/ATCF/IBTrACS, and delay source arbitration until the analysis layer.

### EPIC Initial Impact Pattern

The EPIC repository was cloned to `external_research/epic/` and reviewed for reusable initial-impact methods. A detailed review is stored in `docs/research/epic-initial-impact-review.md`.

EPIC's reusable pattern is:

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

The A-A-Tools target should adapt this pattern as:

```text
activation event
  -> cyclone identity and source registry
  -> forecast/observed hazard geometry
  -> operator-selected impacted countries
  -> COD-AB and COD-PS download for selected countries only
  -> WorldPop/building raster exposure
  -> OSM/COD-PS exposure for health, education, roads, buildings, ports, airports
  -> confidence-scored initial impact by admin unit
  -> SDR/document ingestion
  -> analysis pack and activation API output
```

Important EPIC concepts to reuse:

- Provider interfaces: event discovery, hazard details, and product discovery should be separate contracts.
- Hazard geometry should support both grids and polygons.
- Exposure by intensity band should avoid double counting by making overlapping bands disjoint before aggregation.
- WorldPop and building rasters should be clipped to hazard bbox before processing.
- COD boundaries should be loaded dynamically for impacted countries.
- OSM/COD-PS infrastructure exposure should be counted inside hazard zones.
- Long-running geospatial analysis should run as a background job with progress and retries.

## Current State

| Area | Actual implementation now | Gap |
|---|---|---|
| Event creation | Manual registration in `config/events.json` | No automatic event discovery or candidate-event queue |
| Storm tracks | GDACS/JTWC paths stored per event | No shared cyclone event source adapter |
| Historical exposure | Not a reusable module | No ADAM/GDACS/CHD-style harmonised exposure table |
| SDR | ReliefWeb downloader exists | No unified source index across ReliefWeb, manual, model, and assessment evidence |
| Assessment/IDA | Strong Sinlaku and Maila pipelines | Event-specific packages and path assumptions |
| Severity | Works for current products | Not fully policy-driven across event types and evidence sources |
| Mapping | Shared helpers plus event map scripts | New event often still needs a new script or hardcoded profile |
| Affected population | Scenario model exists | Not automatically fed from exposure, IDA, SDR, and severity evidence |
| Reports/SA | Templates and prompts exist | SA generation should move outside this repo into OCHA RAG; repo should provide structured evidence packs |

## Target State

The target system is an event intelligence pipeline:

```text
discover events
  -> register candidate event
  -> select event for monitoring or activation
  -> activate A&A Cell stage
  -> ingest source evidence
  -> harmonise storm identity, geography, exposure, and impact
  -> compute initial impact and confidence
  -> update SDR/source index
  -> run IDA/assessment modules when assessment data exists
  -> run exposure, affected population, severity, mapping, and analysis modules
  -> publish structured evidence packs for OCHA RAG SA generation
```

The repository should own structured evidence, analytics, products, and traceability. OCHA RAG should own SA drafting and narrative synthesis, consuming this repo's evidence packs.

## A&A Cell Activation Flow

The system should follow the operational sequence: event first, activation decision second, analysis stages third.

```text
A0 - Activated: Information Gathering And Monitoring
  detect or register event
  create candidate record
  monitor GDACS, ReliefWeb, and other sources
  prepare activation decision evidence

A1 - Activated: Preliminary Situation Awareness And Assessment
  create event workspace
  create activation record
  download SDR from ReliefWeb and other sources
  fetch track/hazard geometry
  select impacted countries
  prepare selected-country COD-AB/COD-PS baselines
  run initial exposure and impact estimates

A2 - Activated: Analytical And Assessment Support
  deepen multi-source analysis
  integrate IDA/assessment data
  update severity, affected-population, mapping, and analysis packs

SD - Scale-down And Transition
  finalize source index and handover pack
  archive outputs and lessons
```

Baseline datasets can be pre-cached for high-risk countries, but the default operational workflow should only download or process COD-AB, COD-PS, WorldPop, and OSM for countries selected after event review.

## Implementation Strategy

Start inside A-A-Tools and implement the first initial-impact worker in Python.

Do not start a new platform repository yet. Do not make Rust the main engine immediately just because EPIC is Rust. EPIC should be used as a reference for provider interfaces, hazard geometry, country selection, raster/vector exposure, and worker orchestration. A-A-Tools already has Python geospatial, assessment, mapping, SDR, and reporting workflows, so the fastest useful path is to prove the initial-impact output contracts here first.

Decision:

```text
Phase 1: incubate in A-A-Tools as scripts/initial_impact/
Phase 2: stabilize schemas and outputs across real cyclone cases
Phase 3: extract to workers/initial-impact-python/ in the future platform
Phase 4: evaluate Rust only for hot geospatial overlay/raster workloads if Python is too slow
```

The detailed initial-impact module spec is `docs/modules/initial-impact.md`. The implementation roadmap is `docs/INITIAL_IMPACT_ROADMAP.md`. Developer-level specs for each roadmap area are under `docs/modules/initial-impact/`.

## Target Module Architecture

| Module | Responsibility | Key outputs |
|---|---|---|
| `event_discovery` | Poll GDACS, ReliefWeb, WFP ADAM, IBTrACS/ATCF/JTWC candidate sources and identify new or changed events | Candidate event records, updates to registry |
| `activation` | Promote a selected event into A0/A1/A2/SD workflow and enable stage checklist | `activation.json`, stage status |
| `source_ingestion` | Download and index source documents and datasets | `source_index.json`, raw files, checksums |
| `storm_harmonisation` | Normalize storm IDs and event metadata across GDACS, ADAM, CHD, IBTrACS, ATCF, JTWC, GLIDE | `storm_identity.json`, event registry updates |
| `baseline` | Prepare selected-country reference data from HDX COD-AB, HDX COD-PS, WorldPop, OSM, and future sources | `data/baseline/{ISO3}/baseline_index.json`, processed baseline layers |
| `exposure` | Harmonise country/admin exposure by wind threshold and source | `exposure_adm0.parquet`, `exposure_adm1.parquet`, QA report |
| `impact` | Merge direct impacts from SDR, IDA, satellite, government, ReliefWeb, GDACS, EMDAT-like sources where licensed | `impact_observations.parquet`, initial impact score |
| `sdr` | Build the Situation Document Repository and source index for every event | PDFs, HTML/text extracts, manifest, citations |
| `assessment` | Process KoBo/ODK/IDA forms through form mappings | Assessment workbook, GIS export, quality/dedup outputs |
| `severity` | Apply policy-driven severity scoring and confidence rules | Admin severity table, evidence trace |
| `affected_population` | Run scenario-based affected-population estimates | Scenario workbook, structured JSON, methodology |
| `mapping` | Generate event maps from reusable map profiles | Track, exposure, severity, impact, coverage maps |
| `analysis` | Produce structured analytical summaries for RAG and reports | `analysis_pack.json`, tables, charts |

## Event Discovery Spec

The event discovery module should create or update events without manual copy/paste.

### Candidate Sources

| Source | Use | Required identifiers |
|---|---|---|
| GDACS API | Active and historical tropical cyclone alerts, episodes, impact links | `event_id`, `episode_id`, `event_type`, alert level |
| WFP ADAM | Active and historical exposure events | `event_id`, `episode_id`, `uid`, `population_csv_url` |
| IBTrACS | Canonical historical storm identifier and track metadata | `sid`, `season`, `name`, `basin`, `atcf_id` |
| JTWC/ATCF | Best track and advisory data where available | `atcf_id`, advisory time, wind, pressure, radii |
| ReliefWeb | Disaster pages, reports, maps, updates | `disaster_id`, `glide`, report URLs |
| GLIDE | Disaster identifier where available | `glide` |
| National/RSMC advisories | Official/local warnings and named-storm context | Provider-specific ID, advisory time, country/basin |

### Provider Roles

Event discovery must be multi-source. GDACS is the first complete adapter because it can provide both event metadata and hazard products, but it is not the only event source.

| Provider | Discovery | Geometry | Exposure | Documents | First-build role |
|---|---:|---:|---:|---:|---|
| GDACS | Yes | Yes | Coarse | Yes | Required first event and geometry provider |
| ReliefWeb | Yes | No | No | Yes | Required second event/source-document provider |
| WFP ADAM | Yes | Partial/source-dependent | Yes | Sometimes | Exposure confirmation and comparison |
| JTWC/ATCF | Yes | Yes | No | Advisories | Best-track/advisory geometry after GDACS |
| IBTrACS | Historical/backfill | Historical track | No | No | Stable SID and historical analogues |
| National/RSMC feeds | Yes | Sometimes | No | Advisories | Later source-specific adapters |

### Candidate Event Contract

```yaml
candidate_event:
  candidate_id: string
  hazard_type: tropical_cyclone
  names: list[string]
  season: int
  basin: string|null
  start_date: date|null
  end_date: date|null
  identifiers:
    gdacs_event_id: string|null
    gdacs_episode_id: string|null
    reliefweb_disaster_id: string|null
    adam_event_id: string|null
    ibtracs_sid: string|null
    atcf_id: string|null
    glide: string|null
    rsmc_event_id: string|null
  affected_iso3: list[string]
  provider_records:
    - provider: gdacs|reliefweb|adam|jtwc|atcf|ibtracs|rsmc|manual
      provider_event_id: string|null
      url: string|null
      observed_at: datetime|null
      confidence: low|medium|high
  source_hits:
    gdacs: bool
    adam: bool
    reliefweb: bool
    ibtracs: bool
    jtwc_atcf: bool
    rsmc: bool
  status: candidate|registered|ignored|merged
  confidence: high|medium|low
```

### Registration Rules

1. Create a candidate when any event provider reports a likely tropical cyclone or relevant disaster record.
2. Merge candidate records when any of these match with high confidence: GLIDE, `gdacs_event_id`, `ibtracs_sid`, `atcf_id` plus season, or a confirmed ReliefWeb disaster linkage.
3. Treat ReliefWeb as activation/source-document confirmation, not as the sole storm identity source unless no meteorological provider is available.
4. Use name/date/basin/country fuzzy matching only as medium confidence until a stable ID or operator confirmation exists.
5. Preserve provider provenance in `provider_records`; do not collapse sources into a single hidden record.
6. Do not automatically overwrite manually curated fields in `config/events.json`; write proposed changes to a candidate queue first.
7. Promote a candidate to a registered event when it has event dates, affected ISO3 list or country hints, and at least one ingestible evidence source. Geometry can arrive later from GDACS/JTWC/ATCF/manual/model sources.

## Exposure Harmonisation Spec

Exposure records should follow the OCHA CHD pattern: source-specific values remain separate, and the analysis layer chooses how to interpret them.

### Exposure Record

```yaml
exposure_record:
  event_slug: string
  storm:
    sid: string|null
    gdacs_event_id: string|null
    gdacs_episode_id: string|null
    atcf_id: string|null
    name: string
    season: int
    basin: string|null
    from_date: datetime|null
  geography:
    iso3: string
    admin_level: ADM0|ADM1|ADM2
    admin_name: string
    admin_pcode: string|null
    parent_pcode: string|null
  exposure:
    pop_34kt_adam: int|null
    pop_50kt_adam: int|null
    pop_64kt_adam: int|null
    pop_34kt_gdacs: int|null
    pop_50kt_gdacs: int|null
    pop_64kt_gdacs: int|null
    pop_34kt_chd: int|null
    pop_50kt_chd: int|null
    pop_64kt_chd: int|null
  metadata:
    source_availability: list[adam|gdacs|chd]
    retrieved_at: datetime
    source_records: list[string]
    notes: list[string]
```

### Harmonisation Rules

1. Store ADAM, GDACS, and CHD estimates in separate columns.
2. Preserve all source identifiers used to produce the estimate.
3. Convert ADAM wind bands to cumulative thresholds before comparing with GDACS/CHD.
4. Track threshold semantics explicitly: 34 kt, 50 kt, and 64 kt.
5. Use admin PCodes where possible; preserve source admin names and match confidence.
6. Never silently impute missing exposure values. If a zero-fill policy is used, record the policy name, allowlist, and reason.
7. Produce a QA report for each event showing source disagreement by threshold and admin unit.

## Initial Impact System Module

The initial impact module should run as soon as a candidate event has track or exposure data. Its job is to provide a fast, traceable, low-confidence estimate before IDA and field reports mature.

### Inputs

- Harmonised exposure records.
- Track and wind radii.
- Admin boundaries and population baselines.
- GDACS alert and impact metadata.
- ReliefWeb/SDR first reports.
- Satellite or model products when available.
- Historical analogues from the exposure database.
- COD-AB boundaries for selected impacted countries.
- COD-PS, OSM, or cached infrastructure layers for health, education, roads, ports, airports, shelters, bridges, and other operational assets.
- WorldPop population rasters and available building-count rasters clipped to the hazard bbox.

### EPIC-Derived Processing Flow

```text
1. Resolve event identity and source IDs.
2. Activate the A&A Cell stage before operational analysis starts.
3. Fetch hazard geometry from GDACS/JTWC/ATCF/manual/model source.
4. Normalize geometry into forecast, observed, or best-track mode.
5. Detect candidate affected countries from bbox/intersection.
6. Let operator select which countries require COD-AB/COD-PS and high-resolution exposure processing.
7. Download/cache selected country COD-AB and COD-PS.
8. Load WorldPop population and building rasters clipped to the hazard bbox.
9. Load OSM/COD-PS infrastructure layers for selected countries.
10. Build disjoint hazard bands to avoid double counting.
11. Aggregate exposed population, buildings, infrastructure counts, and road kilometers by admin unit and intensity band.
12. Merge source-specific ADAM/GDACS/CHD exposure estimates as comparison and validation signals.
13. Produce an initial impact result with confidence, source disagreement, and data gaps.
```

### Hazard Geometry Contract

```yaml
hazard_geometry:
  event_slug: string
  source: gdacs|jtwc|atcf|adam|manual|model
  path_type: forecast|observed|best_track
  geometry_type: wind_radius_polygon|forecast_cone|track_buffer|raster_grid
  source_url: string|null
  generated_at: datetime|null
  bands:
    - band_id: wind_34kt
      label: 34 kt winds
      priority: 1
      unit: kt
      threshold_min: 34
      geometry_path: path
    - band_id: wind_50kt
      label: 50 kt winds
      priority: 2
      unit: kt
      threshold_min: 50
      geometry_path: path
    - band_id: wind_64kt
      label: 64 kt winds
      priority: 3
      unit: kt
      threshold_min: 64
      geometry_path: path
```

### Country Selection Contract

Not every country touched by a wide bbox should trigger large downloads. The system should produce candidates, then store operator or rule-based selection.

```yaml
country_selection:
  event_slug: string
  candidates:
    - iso3: string
      reason: bbox_intersection|hazard_intersection|track_distance|gdacs_metadata|manual
      selected_for_analysis: bool
      selected_by: auto|operator
      analysis_admin_level: ADM1|ADM2|ADM3
      download_cod_ab: bool
      download_cod_ps: bool
      download_worldpop: bool
      download_osm: bool
```

### Output Contract

```yaml
initial_impact:
  event_slug: string
  generated_at: datetime
  confidence: low|medium|high
  affected_iso3: list[string]
  priority_admin_units:
    - admin_name: string
      admin_pcode: string|null
      max_wind_threshold: 34kt|50kt|64kt|null
      exposed_population_range:
        low: int|null
        central: int|null
        high: int|null
      buildings_exposed: int|null
      health_facilities_exposed: int|null
      education_facilities_exposed: int|null
      road_km_exposed: number|null
      likely_severity: 1|2|3|4|5|null
      drivers: list[string]
      evidence: list[string]
  event_summary:
    exposed_population_34kt: int|null
    exposed_population_50kt: int|null
    exposed_population_64kt: int|null
    countries_with_exposure: int
    source_disagreement: low|medium|high|unknown
  infrastructure_summary:
    buildings_exposed: int|null
    health_facilities_exposed: int|null
    education_facilities_exposed: int|null
    road_km_exposed: number|null
```

### Initial Impact Logic

1. Use exposure threshold and source agreement as the first signal.
2. Use distance to track and wind radii as a second signal where exposure is missing.
3. Use historical analogues by basin, category, exposure threshold, and country.
4. Down-rank confidence where source estimates diverge strongly or only one source is available.
5. Do not convert exposure directly into affected population; exposure is the envelope. Affected population comes from the affected population module with explicit assumptions.
6. Store both exclusive band exposure and cumulative threshold exposure. Exclusive bands support internal analysis; cumulative thresholds support operational communication.
7. Treat forecast-path outputs as provisional and re-run when observed/best-track geometry arrives.
8. Compare modelled exposure against ADAM/GDACS/CHD estimates and flag disagreements instead of hiding them.

### Initial Impact MVP

The first practical build should be a Python worker, not the full activation platform.

```text
scripts/initial_impact/
  providers/                # GDACS, ReliefWeb, ADAM, JTWC/ATCF, IBTrACS, RSMC adapters
  baseline/                 # HDX COD-AB, HDX COD-PS, WorldPop, OSM adapters
  stages.py                 # A0/A1/A2/SD stage definitions and status
  event_finder.py          # multi-source discovery and candidate merge
  gdacs_geometry.py        # KML/GeoJSON parser
  country_selection.py     # candidate country detection and operator selection file
  raster_exposure.py       # WorldPop/building raster overlay
  infrastructure.py        # OSM/COD-PS health, education, roads, buildings
  engine.py                # initial impact orchestration
  schemas.py               # contracts/results
```

MVP outputs:

- `data/events/{slug}/impact/hazard_geometry.json`
- `data/events/{slug}/impact/country_selection.json`
- `data/events/{slug}/impact/initial_impact.json`
- `data/events/{slug}/impact/initial_impact_admin.csv`
- `output/{slug}/maps/initial_impact.png`

## SDR Module

The SDR module should become the evidence backbone for automated analysis and RAG.

### Current

`scripts/download_sdr.py` downloads ReliefWeb reports into `data/sdr/{event}`. Some manual evidence exists outside the same index.

### Target

Every document and dataset should have a `source_record` in:

```text
data/events/{slug}/sources/source_index.json
```

For operational continuity with Sinlaku and Maila, ReliefWeb SDR files should still be downloaded to:

```text
data/sdr/{slug}/
```

The source index should reference those local files. This preserves the existing event workflow while making the document set queryable by future document-processing and RAG workers.

Add extracted text and document metadata:

```yaml
source_record:
  source_id: string
  event_slug: string
  source_type: reliefweb|government|un|ngo|media|kobo|satellite|track|exposure|manual
  title: string
  publisher: string|null
  published_at: date|null
  retrieved_at: datetime
  url: string|null
  local_path: path
  text_path: path|null
  file_type: pdf|html|md|txt|csv|xlsx|geojson|shp|json|png|docx|parquet
  geography: list[string]
  language: string|null
  reliability: primary|secondary|unverified|unknown
  relevance: high|medium|low|archive
  checksum: string
  citation: string|null
```

The SDR module should support:

- ReliefWeb disaster-page polling.
- Automatic SDR bootstrap when a candidate event is selected for analysis.
- Download to `data/sdr/{slug}/` with a manifest, matching the current Sinlaku/Maila convention.
- URL ingestion for government and local source pages.
- Manual file indexing.
- Text extraction for PDFs and DOCX.
- Dataset indexing for exposure, assessment, satellite, and boundaries.
- Evidence packs for OCHA RAG.

## Assessment And IDA Module

The repo already has strong IDA logic. The target is to make it event-dynamic.

Required updates:

1. Move form-specific header mapping to `config/forms/{form_name}.yaml`.
2. Add an assessment profile to the event config:

```yaml
assessments:
  - name: iom_ida
    form_mapping: config/forms/iom_ida_2026.yaml
    source: kobo
    analysis_unit: ADM2
    output_profile: ida_standard
```

3. Make `scripts/analyze_ida.py` and `scripts/analyze_ida_maila.py` compatibility wrappers around a common assessment runner.
4. Emit structured assessment results for downstream severity, affected population, mapping, and analysis modules.
5. Keep raw records, quality flags, duplicate decisions, and P-code match confidence traceable.

## Analysis Module

The analysis module should not write final SA prose. It should create structured evidence and analytical outputs for users and for OCHA RAG.

### Analysis Pack

```yaml
analysis_pack:
  event_slug: string
  generated_at: datetime
  event_identity: object
  source_summary: object
  exposure_summary: object
  initial_impact: object
  assessment_summary: object|null
  severity_summary: object|null
  affected_population_summary: object|null
  map_products: list[object]
  key_findings:
    - finding: string
      confidence: low|medium|high
      evidence: list[string]
  data_gaps:
    - gap: string
      operational_effect: string
      suggested_action: string
```

The pack should be stored at:

```text
data/events/{slug}/analysis/analysis_pack.json
```

## Activation API Platform Alignment

The long-term A&A Cell platform should be activation-centric, with events under activations. This repository should prove the analytics first, then split stable pieces into services.

Recommended boundaries:

| Component | Recommended implementation | Role |
|---|---|---|
| Activation/API services | Go | Activation lifecycle, auth, partner APIs, OpenAPI, routing |
| Initial impact worker | Python | GDACS/JTWC geometry, COD/WorldPop/OSM exposure, impact estimates |
| Document processing worker | Python | PDF/DOCX/HTML parsing, chunking, metadata extraction |
| AI analysis worker | Python | Summaries, needs extraction, severity evidence, RAG outputs |
| Database | PostgreSQL + PostGIS | Activations, events, geospatial data, indicators, document metadata |
| Message bus | NATS | `activation.created`, `event.detected`, `dataset.uploaded`, `impact.requested`, `document.parsed` |
| Object storage | Azure Blob/S3 | Raw files, rasters, shapefiles, generated products |
| Search | OpenSearch | Long-text search, metadata filters, phrase/regex search |
| Vector store | Qdrant | Embeddings for document chunks and analytical retrieval |

For text and long-document information, use a four-part storage model:

```text
PostgreSQL:
  canonical metadata, source records, document chunks, tags, entities, AI outputs

Object storage:
  raw files, extracted text, page images, parsed tables

OpenSearch:
  full-text index with metadata filters and regex/phrase search

Qdrant:
  embeddings keyed by document_chunk_id
```

This avoids overloading PostgreSQL with raw long text while keeping all evidence traceable through stable IDs.

## Mapping Updates

Map generation should be profile-driven:

```yaml
map_profile:
  name: cyclone_initial_impact
  event_slug: string
  templates:
    - cyclone_track
    - exposure_adm1
    - initial_impact_priority
    - severity_admin
    - affected_population
  output_dir: output/{slug}/maps
```

Required map products for a new dynamic event:

| Map | Trigger | Inputs |
|---|---|---|
| Track and affected countries | Storm registered | Track, ADM0 boundaries |
| Exposure by threshold | Exposure available | Exposure table, ADM0/ADM1 boundaries |
| Initial impact priority | Initial impact generated | Priority admin units, exposure, boundaries |
| Assessment coverage | IDA available | Assessment records, boundaries |
| Severity | Severity computed | Severity table, boundaries |
| Affected population | Scenarios computed | Affected-pop output, boundaries |

## Data Storage Targets

```text
data/events/{slug}/
  activation.json
  identity/
    storm_identity.json
  sources/
    source_index.json
    reliefweb/
    manual/
    extracted_text/
  track/
    track_points.parquet
    track_points.csv
  exposure/
    exposure_adm0.parquet
    exposure_adm1.parquet
    exposure_qa.json
  impact/
    hazard_geometry.json
    country_selection.json
    initial_impact.json
    initial_impact_admin.csv
    impact_observations.parquet
  needs-assessment/
    raw/
    processed/
    quality/
  severity/
    severity_admin.csv
    severity_evidence.json
  affected-population/
    scenarios.json
    methodology.md
  analysis/
    analysis_pack.json

data/sdr/{slug}/
  manifest.json
  *.pdf
  *.html

data/baseline/{ISO3}/
  baseline_index.json
  cod_ab/
  cod_ps/
  worldpop/
  osm/
```

## Event Config Additions

Extend `config/events.json` toward this shape:

```json
{
  "events": {
    "example-storm-iso3": {
      "hazard_type": "tropical_cyclone",
      "status": "active",
      "identifiers": {
        "gdacs_event_id": "1000000",
        "gdacs_episode_id": "1",
        "ibtracs_sid": null,
        "atcf_id": null,
        "glide": null,
        "reliefweb_disaster_id": null
      },
      "analysis_units": [
        {
          "country_iso3": "SLB",
          "admin_level": "ADM1",
          "boundary_layer": "slb_adm1",
          "population_field": "population"
        }
      ],
      "enabled_modules": [
        "sdr",
        "track",
        "exposure",
        "initial_impact",
        "assessment",
        "severity",
        "affected_population",
        "mapping",
        "analysis_pack"
      ],
      "products": {
        "maps": ["track", "exposure", "initial_impact", "severity"],
        "workbooks": ["assessment", "affected_population"],
        "rag_pack": true
      }
    }
  }
}
```

## Implementation Roadmap

### Phase 1 - Contracts And Adapters

- Add candidate event queue file under `data/events/_registry/candidates.json`.
- Add selected-event activation record under `data/events/{slug}/activation.json`.
- Add source index writer for existing `data/sdr` and manual files.
- Add exposure data contracts and parser for public OCHA CHD dashboard JSON.
- Add tests for exposure schema and event identity merge logic.

### Phase 2 - Dynamic Source Ingestion

- Build GDACS discovery adapter.
- Build ReliefWeb disaster/report polling adapter.
- Build candidate merge/provenance model so event discovery is not GDACS-only.
- Add activation gate and stage checklist before downstream analysis runs.
- Add selected-event SDR bootstrap that downloads ReliefWeb documents to `data/sdr/{slug}/` and writes `source_index.json`.
- Build ADAM exposure adapter where access is available.
- Build CHD/IBTrACS import adapter where data is available and licensed.
- Build JTWC/ATCF and national/RSMC adapters after the first GDACS/ReliefWeb path works.
- Produce `storm_identity.json` and exposure tables per event.

### Phase 3 - Initial Impact System

- Port EPIC's provider/geometry/exposure concepts into a Python MVP.
- Add GDACS KML/GeoJSON geometry parsing for forecast and observed cyclone paths.
- Add country candidate detection and operator country selection.
- Add modular baseline adapters for COD-AB/COD-PS download and cache for selected countries only.
- Add WorldPop, building-raster, OSM/COD-PS exposure aggregation by admin unit and hazard band.
- Implement source agreement scoring.
- Generate `initial_impact.json`.
- Add historical analogue queries against stored exposure events.
- Add initial impact map profile.

### Phase 4 - Assessment, SDR, And Severity Integration

- Externalize form mappings.
- Move IDA pipelines toward a common runner.
- Feed assessment outputs into severity and affected-population modules.
- Make SDR/source index the citation backbone for all generated outputs.

### Phase 5 - Analysis Pack And OCHA RAG Interface

- Generate `analysis_pack.json`.
- Define RAG export bundles with source text, structured tables, citations, maps, and data gaps.
- Keep final SA generation outside this repo.

## Acceptance Criteria

The dynamic system is ready when:

1. A new tropical cyclone can be detected from at least two event sources, initially GDACS and ReliefWeb, and added as a candidate without editing Python.
2. A selected event can be promoted to an A&A Cell activation stage before downstream analysis starts.
3. A registered event can run SDR, track, baseline, exposure, initial impact, mapping, and analysis-pack products from config.
4. Exposure tables preserve ADAM, GDACS, and CHD estimates side by side.
5. Source indexes list every document and dataset used by products.
6. IDA/assessment processing can be configured with a form mapping file.
7. Severity and affected-population outputs cite the evidence and policy version used.
8. Map generation does not require a new event-specific script for standard cyclone products.
9. OCHA RAG can consume `analysis_pack.json`, source text, and citation metadata without scraping generated reports.

## Risks And Open Questions

| Risk | Mitigation |
|---|---|
| ADAM and CHD source access may not be fully public | Support public dashboard JSON import first; add authenticated adapters only when credentials/data rights are available |
| Source estimates disagree materially | Keep source-specific fields and add disagreement/confidence scoring |
| Event identity matching by name can be wrong | Require stable IDs before auto-registration; keep fuzzy matches as candidates |
| Admin names differ by source | Use P-code service with match confidence and source-name preservation |
| Emergency outputs need speed | Keep existing event-specific scripts as compatibility wrappers during migration |
| RAG-generated SA may need narrative context | Provide structured findings, source text, citations, and data gaps from this repo; keep narrative generation separate |
