# II-10: Historical Exposure Collection & A&A Cell Exposure Model

> Feasibility assessment and specification for building the A&A Cell's own exposure estimation model using WorldPop HD population data and historical validation from external sources.

## 1. Objective

Build an independent **A&A Cell exposure estimate** for tropical cyclones that:

1. Uses **WorldPop constrained 100m** population rasters as the base population layer.
2. Calculates population within JTWC/GDACS wind radii bands (34/50/64 kt) using zonal statistics.
3. Can be validated against historical exposure estimates from GDACS, JTWC, NASA GPM, and (where accessible) PDC and ADAM.
4. Produces the A&A Cell's own branded estimate, not a repackaging of another system's output.

## 2. Research Findings

### 2.1 WorldPop High-Definition Population (PRIMARY DATA SOURCE)

**Feasibility: CONFIRMED — ready to use**

| Property | Detail |
|---|---|
| Resolution | **100m** (constrained, top-down) |
| Coverage | Every country worldwide, including Pacific Islands |
| Year | 2020 UN-adjusted (latest constrained release) |
| Format | GeoTIFF, one file per country |
| Access | Direct HTTP download from `data.worldpop.org`, REST API at `worldpop.org/rest/data` |
| License | CC-BY 4.0 |
| Update cycle | Periodic (2015-2030 projections available for top-down unconstrained) |

**Key URLs:**
- Constrained 100m per country: `https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/{ISO3}/v1/1km_ua/constrained/{iso3_lower}_pop_2025_CN_1km_R2025A_UA_v1.tif`
- Building count 100m per country: `https://data.worldpop.org/GIS/Covariates/Global_2015_2030/{ISO3}/buildings/gl/PIB/v1_1/{iso3_lower}_buildings_count_PIB_gl_100m_v1_1.tif`
- REST API: `https://www.worldpop.org/rest/data/pop/wpgp?iso3={ISO3}`

**Pacific Island coverage confirmed** via the hub listing (id=79): constrained 100m datasets exist for all countries.

**Note:** EPIC (reference implementation) already uses these exact WorldPop URLs and rasters. The A&A Cell module should follow the same pattern but in Python using `rasterio` instead of GDAL/Rust.

### 2.2 GDACS (Global Disaster Alerting Coordination System)

**Feasibility: CONFIRMED — excellent historical data and API**

| Property | Detail |
|---|---|
| API | Public, no auth required |
| Event list | `https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventtype=TC&fromdate=YYYY-MM-DD&todate=YYYY-MM-DD` |
| Event data | `https://www.gdacs.org/gdacsapi/api/events/geteventdata?eventtype=TC&eventid={id}` |
| Episode data | `https://www.gdacs.org/gdacsapi/api/events/getepisodedata?eventtype=TC&eventid={id}&episodeid={eid}` |
| Impact export | `https://www.gdacs.org/gdacsapi/api/export/getimpact?id={id}` (population in 39/74 km/h buffers) |
| Timeline | `https://www.gdacs.org/gdacsapi/api/export/gettimeline?id={id}` |
| GeoJSON geometry | `https://www.gdacs.org/datareport/resources/TC/{eventid}/geojson_{eventid}_{episodeid}.geojson` |
| Wind radii | 34/50/64 kt polygons included as GeoJSON features per episode |
| Track data | 6-hourly positions with windspeed, gusts, pressure, storm status |
| Alert levels | Green/Orange/Red with severity scoring |
| Source | Uses **JTWC** as primary source for TC track/intensity |
| Historical depth | Full archive of events |

**Key finding from SINLAKU-26 (eventid=1001270):**
- 44 episodes tracked (09 Apr - 19 Apr 2026)
- Complete GeoJSON with wind radii polygons at 34/50/64 kt thresholds per episode
- Track points with 6-hourly positions, windspeed (km/h), storm status
- Impact resources include buffer-based population estimates
- Storm surge modelling from ECMWF, GFS, HWRF models
- Affected countries list with ISO3 codes

GDACS provides **both** the hazard geometry we need (wind radii polygons) and their own impact estimates for validation comparison.

### 2.3 JTWC (Joint Typhoon Warning Center)

**Feasibility: CONFIRMED — best-track data available**

| Property | Detail |
|---|---|
| Data | Best-track archive: 6-hourly positions, max sustained wind, pressure, wind radii |
| Coverage | Western North Pacific (1945-2024), Southern Hemisphere (1945-2024), North Indian Ocean (1945-2024) |
| Format | Text files (.txt), compressed archives (.zip) |
| Access | Public download from `metoc.navy.mil/jtwc/jtwc.html?best-tracks` |
| Update | Annual archive updates (currently through 2024) |
| Auth | None |

**Important:** GDACS already ingests JTWC data as its primary TC source. For the A&A Cell model, we can use **GDACS GeoJSON** (which includes JTWC-sourced wind radii) rather than parsing raw JTWC best-track files directly. This is simpler and gives us pre-computed wind radii polygons.

### 2.4 NASA GPM/IMERG (Precipitation)

**Feasibility: CONFIRMED — complementary rainfall data**

| Property | Detail |
|---|---|
| Product | IMERG (Integrated Multi-satellitE Retrievals for GPM) |
| Resolution | 0.1° x 0.1° (~10km) |
| Temporal | 30-minute, daily, monthly |
| Coverage | Global, 1998-present |
| Variants | Early (4h latency), Late (14h), Final (3.5 month, research quality) |
| Format | HDF5/NetCDF4 |
| Access | `disc.gsfc.nasa.gov` via HTTPS (requires free Earthdata registration) |
| License | Free for research and operational use |

**Use case for A&A Cell:** Rainfall accumulation during TC events as a **secondary hazard overlay**. Not directly an exposure source, but useful for:
- Identifying rainfall-induced flood exposure zones
- Validating TC impact areas beyond wind-only models
- Future flood exposure extension

**Not needed for initial model**, but should be planned as an extension.

### 2.5 PDC DisasterAWARE

**Feasibility: NOT FEASIBLE — no public API access**

| Property | Detail |
|---|---|
| API | Returns HTTP 403 on all tested endpoints |
| Access | Restricted to authorized partners (government agencies, NGOs with agreements) |
| Tested URLs | `pdc.org/partners/data-sharing`, `emops.pdc.org`, `disasteraware.pdc.org`, `developer.pdc.org` |

PDC's exposure data is not programmatically accessible without a formal data-sharing agreement. **Exclude from automated collection.** If A&A Cell obtains partner access in the future, an adapter can be added.

### 2.6 WFP ADAM (Automatic Disaster Analysis & Mapping)

**Feasibility: UNCERTAIN — web platform not API-accessible**

| Property | Detail |
|---|---|
| Platform | `adam.wfp.org` — JavaScript-heavy SPA, content not extractable via standard fetch |
| API | No documented public API found |
| Documentation | WFP documents return 404 or are PDF-only without programmatic access |

ADAM is WFP's internal tool for automated disaster impact analysis. It likely calculates population exposure similar to GDACS but for WFP's operational needs. **Not feasible for automated historical collection without WFP partnership.** Can be added later if API access is obtained.

### 2.7 EPIC (Exposure & Population Impact Console) — Reference Implementation

**Feasibility: CONFIRMED — full methodology documented in codebase**

EPIC is a Rust-based microservices platform in `external_research/epic/` that implements exactly the exposure model we want to build. Key findings:

**Architecture:**
- Event-driven: Coordinator polls GDACS/USGS → Redis queue → Worker analyzes → API serves
- PostgreSQL/PostGIS for storage, Redis for job queue
- GraphQL API with PDF report generation

**Exposure Methodology (from `epic_core/processing/`):**
1. **Population source:** WorldPop constrained rasters (1km global + 100m per-country)
   - Global 1km: `global_pop_2020_CN_1km_R2025A_UA_v1.tif`
   - Per-country 100m: `{iso3}_pop_2025_CN_1km_R2025A_UA_v1.tif`
   - Building counts: `{iso3}_buildings_count_PIB_gl_100m_v1_1.tif`
2. **Hazard geometry:** GDACS GeoJSON polygons (wind radii) or USGS ShakeMaps (grid)
3. **Admin boundaries:** HDX COD-AB downloaded dynamically
4. **Infrastructure:** OSM via Overpass API
5. **Zonal stats:** Parallel pixel-level scan using rayon (Rust), GDAL raster read
6. **Overlay logic:**
   - For grid hazards: scan each pixel, check intensity threshold, look up admin unit, accumulate population
   - For polygon hazards: intersect admin boundaries with hazard polygons, scan pixels within intersection
7. **Band classification:** Maps intensity values to named bands (MMI for earthquakes, wind speed categories for TCs)
8. **Per-country processing:** Loads WorldPop raster per affected ISO3, clips to hazard bbox
9. **Extensions:** Relative Wealth Index, Nighttime Lights, Healthcare Access (optional raster overlays)

**What A&A Cell should adopt from EPIC:**
- WorldPop 100m constrained as primary population source ✓
- Per-country raster loading with bbox clipping ✓
- GDACS as primary hazard geometry source ✓
- HDX COD-AB for admin boundaries ✓
- OSM for infrastructure ✓
- Band-based exposure accumulation ✓

**What A&A Cell should do differently:**
- Python (rasterio) instead of Rust (GDAL) — matches existing codebase
- File-based output instead of PostgreSQL — matches A&A-Tools architecture
- No Redis/microservices — single CLI pipeline
- Add JTWC best-track as alternative/validation source
- Add confidence scoring (not in EPIC)
- Add historical validation framework (not in EPIC)

## 3. Feasibility Assessment

### Overall Verdict: **FEASIBLE**

| Source | Access | Exposure Data | Historical Depth | Use |
|---|---|---|---|---|
| WorldPop 100m | ✅ Public HTTP | Population rasters | 2020 (constrained) | **PRIMARY** — base population layer |
| GDACS API | ✅ Public, no auth | Wind radii + impact estimates | Full archive | **PRIMARY** — hazard geometry + validation |
| JTWC | ✅ Public download | Best-track (wind, position) | 1945-2024 | **SECONDARY** — via GDACS ingestion |
| NASA IMERG | ✅ Free registration | Precipitation accumulation | 1998-present | **FUTURE** — rainfall/flood extension |
| PDC | ❌ 403 / partner-only | N/A | N/A | **EXCLUDED** |
| ADAM (WFP) | ❌ No public API | N/A | N/A | **EXCLUDED** (revisit if partnership) |
| EPIC | ✅ In `external_research/` | Reference methodology | N/A | **REFERENCE** — methodology guide |

### What We Can Build Now

1. **A&A Cell Wind-Based Exposure Model:**
   - Input: GDACS wind radii polygons (34/50/64 kt) per TC event
   - Population: WorldPop 100m constrained rasters (zonal statistics)
   - Admin: HDX COD-AB boundaries
   - Infrastructure: COD-PS + OSM fallback
   - Output: Population exposed by wind band by admin unit = **A&A Cell estimate**

2. **Historical Validation Dataset:**
   - Collect GDACS impact estimates for all Pacific TC events in past 12 months
   - Run A&A Cell model on same events using WorldPop 100m
   - Compare A&A Cell estimate vs GDACS estimate
   - Build confidence calibration from the comparison

### What Requires Future Partnership

- PDC comparison (needs data-sharing agreement)
- ADAM comparison (needs WFP API access)
- NASA IMERG rainfall overlay (needs Earthdata account + storage for large rasters)

## 4. Implementation Plan

### Phase 1: WorldPop 100m Integration — COMPLETED (Sprint 5)

**II-07.04** — WorldPop R2025A with smart resolution selection

- `baseline/worldpop.py` upgraded with R2025A 100m and 1km URL templates
- SIDS auto-selection: 100m for FSM/MHL/PLW/GUM/MNP/etc., 1km for PHL/JPN/CHN
- 3-step fallback chain: 100m constrained → 1km constrained → unconstrained
- CLI override: `--worldpop-resolution auto|100m|1km`

**II-07.05** — COD-PS dasymetric population adjustment

- `population.py` upgraded with two-pass census-calibrated adjustment
- Census registry in `validation/cod_ps.py` for FSM, GUM, MNP, MHL, PLW
- Factor clamping [0.5, 10.0] prevents extreme corrections
- CLI option: `--no-codps` to disable

**Validated findings:**
- WorldPop 100m alone still undercounts Chuuk by 31% (22,664 vs census 33,885)
- COD-PS factor of 1.459 corrects to 33,074 — within 2.4% of census
- SIDS boundary simplification at 0.0001° preserves atoll geometry
- `all_touched=True` and footprint clipping added to RasterReader

### Phase 1.5: Model Validation — COMPLETED (Sprint 5)

**II-10.02** — Validation against GDACS for two TC events

| Event | A&A Cell | GDACS | Ratio | Assessment |
|---|---:|---:|---:|---|
| SINLAKU-26 | 245,354 | 272,944 | 0.899 | Within 10% — excellent |
| FUNG-WONG-25 | 66,107,463 | 192,819,582 | 0.343 | Expected — GDACS uses circular buffer |

Full results: `docs/VALIDATION_RESULTS.md`

### Phase 2: Historical Exposure Collection (Sprint 6 — Planned)

**II-10.01** — GDACS historical event collector

- Query GDACS API for TC events in Pacific region (May 2025 - May 2026)
- Download event data, episode data, and GeoJSON geometry for each
- Store in `data/events/_historical/` as reference dataset
- Extract GDACS impact estimates (population in 39/74 km/h buffers)

### Phase 3: Confidence & Comparison (Sprint 6 — Planned)

**II-09.02** — Confidence and data-gap scoring

- Score based on:
  - Population data recency and resolution
  - COD-PS availability (adjustment applied or not)
  - Wind radii source (forecast vs observed/best-track)
  - Admin boundary quality (COD-AB vs geoBoundaries)
  - Historical comparison ratio where available

**II-09.04** — GDACS exposure comparison adapter

- Port `validation/compare.py` patterns into production module
- Fetch GDACS impact estimates and compare against A&A Cell calculations
- Produce `source_comparison.json` alongside `initial_impact.json`

### Phase 4: Model Calibration (Sprint 7 — Planned)

**II-10.03** — Confidence calibration from historical comparison

- Analyze systematic biases across historical event dataset
- Develop calibrated confidence scoring
- Integrate confidence scores into `initial_impact.json`

## 5. Data Architecture

```
data/
  baseline/
    {ISO3}/
      worldpop/
        raw/
          {iso3}_ppp_{year}_constrained_100m.tif   # SIDS countries
          {iso3}_ppp_{year}_constrained_1km.tif    # Large countries
      cod-ab/
        ...
  validation/
    worldpop_cache/                                 # Validation raster cache
      {iso3}_pop_{year}_CN_100m_R2025A_v1.tif
      {iso3}_pop_{year}_CN_1km_R2025A_UA_v1.tif
    boundary_cache/                                 # Validation boundary cache
      {iso3}_adm1.geojson
    {gdacs_event_id}/
      comparison.json                               # Per-event validation result
  events/
    _historical/
      gdacs_tc_pacific_2025_2026.json               # Historical event index
      {event_slug}/
        gdacs_event.json                            # GDACS event data
        gdacs_geometry.geojson                      # Wind radii polygons
        gdacs_impact.json                           # GDACS population estimates
        aa_cell_exposure.json                       # A&A Cell estimate
        validation_comparison.json                  # Side-by-side comparison
```

## 6. Key Decisions

1. **WorldPop 100m constrained** is the population layer for SIDS; **1km constrained** for large countries (not LandScan, GPW, or WorldPop unconstrained).
2. **COD-PS dasymetric adjustment** is required for accurate SIDS exposure — 100m resolution alone is insufficient (31% undercount on Chuuk).
3. **GDACS wind radii polygons** are the primary hazard geometry (not raw JTWC text files).
4. **A&A Cell estimate** is the branded output — independent calculation, not a copy of GDACS.
5. **GDACS circular-buffer estimates are systematically higher** than wind-radii-based estimates — this is expected, not a bug.
6. **File-based storage** — no database for historical data, consistent with A-A-Tools architecture.
7. **Python/rasterio** — consistent with existing codebase, EPIC methodology as reference only.
8. **PDC and ADAM excluded** from automated collection until partnership access is obtained.
9. **SIDS boundary simplification** at 0.0001° (not 0.001°) — preserves atoll geometry that matters for population estimates.
