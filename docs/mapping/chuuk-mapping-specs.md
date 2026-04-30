# Chuuk Mapping Module — Specifications & Roadmap

> **Date:** 2026-04-23  
> **Output root:** `output/sinlaku-fsm/maps/chuuk/`  
> **Script:** `scripts/generate_chuuk_analysis_maps.py` (new, replaces nothing — existing scripts untouched)  
> **Shared code:** `scripts/mapping/` (new module with reusable helpers)

---

## 1. Current State — What Exists

| Script | Maps produced | Data source | Problem |
|---|---|---|---|
| `generate_chuuk_maps.py` | 6 severity maps (overview + 5 sub-regions) | **Hardcoded** severity dict | Not connected to IDA analysis pipeline |
| `generate_sinlaku_track_map.py` | 2 track maps (regional + Chuuk zoom) | Track CSV + **hardcoded** severity dict | Severity dict duplicated & diverges from `generate_chuuk_maps.py` |
| `generate_sinlaku_maps.py` | 2 FSM regional maps | **Hardcoded** territory severity | Static, not data-driven |

### Key Issues

1. **Severity is hardcoded 3 times** — `generate_chuuk_maps.py`, `generate_sinlaku_track_map.py`, and IDA-computed `chuuk_severity.csv`. They disagree.
2. **No IDA data-driven maps** — housing damage, displacement, population data are only in Excel, never visualized as maps.
3. **No satellite damage maps** — 413 Copernicus EMS damage points exist but are only in Excel sheets.
4. **No shared helpers** — JIAF colour scale, legend, attribution, label placement are copy-pasted across 4 scripts.
5. **No basemap tiles**, scale bar, or north arrow on any map.

---

## 2. Proposed Output Structure

All choropleth suites (severity, IDA) produce **6 sub-region views** each for
large, detailed maps. The geographic clusters are:

| Slug | Filter | Description |
|---|---|---|
| `overview` | All 40 municipalities | Full state — index view |
| `lagoon` | `MAIN_OUTER == "Main"` | Namoneas & Faichuk (main lagoon islands) |
| `mortlocks` | `GROUP == "Mortlocks"` | Southern atolls |
| `nw_pattiw` | `GROUP == "Northwest"` & `SUB_GROUP == "Pattiw"` | NW Pattiw cluster |
| `nw_namonuito` | `GROUP == "Northwest"` & `SUB_GROUP == "Namonuito"` | NW Namonuito cluster |
| `nw_hall` | `GROUP == "Northwest"` & `SUB_GROUP == "Hall"` | NW Hall islands |

```
output/sinlaku-fsm/maps/chuuk/
├── severity/                           # Phase 1–5 choropleth maps (×6 views)
│   ├── chuuk_severity_overview.png
│   ├── chuuk_severity_lagoon.png
│   ├── chuuk_severity_mortlocks.png
│   ├── chuuk_severity_nw_pattiw.png
│   ├── chuuk_severity_nw_namonuito.png
│   └── chuuk_severity_nw_hall.png
│
├── ida/                                # IDA field-data maps (4 metrics × 6 views = 24)
│   ├── chuuk_coverage_{view}.png       # IDA assessment coverage
│   ├── chuuk_housing_{view}.png        # Houses destroyed/major %
│   ├── chuuk_displacement_{view}.png   # Displacement rate %
│   └── chuuk_population_{view}.png     # Assessed population (bubble)
│
├── sat-imagery/                        # Satellite damage maps
│   ├── chuuk_sat_damage_points.png     # All 413 points colour-coded by damage grade
│   ├── chuuk_sat_damage_heatmap.png    # Density/concentration of damage
│   ├── chuuk_sat_vs_ida.png           # Side-by-side IDA vs satellite destroyed
│   └── chuuk_sat_buildings.png        # OSM building footprints + Copernicus damage overlay
│
└── track/                              # Storm track maps
    ├── sinlaku_track_regional.png      # Formation → extratropical (existing)
    └── sinlaku_track_chuuk.png         # Chuuk zoom with severity (existing)
```

**Total: 36 maps** (6 severity + 24 IDA + 4 satellite + 2 track)

---

## 3. Shared Mapping Module — `scripts/mapping/`

A reusable package to eliminate code duplication across all map scripts.

```
scripts/mapping/
├── __init__.py          # Public API re-exports
├── core.py              # JIAF colours, fonts, figure defaults, CRS
├── legend.py            # JIAF phase legend, damage grade legend builders
├── labels.py            # Smart label placement (adjustText wrapper)
├── boundaries.py        # Boundary loader (ADM0/1/2, auto-CRS, Chuuk filter)
├── basemap.py           # Optional contextily tile overlay helper
└── attribution.py       # OCHA/Copernicus/JTWC attribution blocks
```

### `core.py` — Shared Constants

```python
# Severity Phase colour scale (used by ALL maps)
SEVERITY_COLORS = {
    0: "#E0E0E0",  # Not assessed (grey)
    1: "#FFF9C4",  # Minimal impact (pale yellow)
    2: "#FFE082",  # Low impact (amber)
    3: "#FFB74D",  # Moderate impact (light orange)
    4: "#FF8A65",  # High impact (medium orange)
    5: "#E65100",  # Extreme impact (deep orange)
}

# Satellite damage grade colours (Copernicus EMS)
SAT_DAMAGE_COLORS = {
    "Destroyed":        "#800000",
    "Damaged":          "#FF0000",
    "Possibly damaged": "#FFC000",
}

# Figure defaults
DPI = 300
FIGSIZE_WIDE = (16, 10)
FIGSIZE_SQUARE = (12, 12)
OCEAN_COLOR = "#D6EAF8"
LAND_COLOR = "#F5F5F5"
```

### `boundaries.py` — Single Source of Truth for Geometry

```python
def load_chuuk_adm2() -> GeoDataFrame:
    """Load Chuuk municipalities from ADM2 shapefile, reproject to EPSG:4326."""

def load_fsm_adm1() -> GeoDataFrame:
    """Load FSM states."""

def load_fsm_adm0() -> GeoDataFrame:
    """Load FSM country boundary."""
```

---

## 4. Data Sources — Where Each Map Gets Its Data

### Severity maps → `chuuk_severity.csv`

Generated by IDA analysis pipeline (`scripts/ida/severity.py`):

```
data/events/sinlaku-fsm/severity/chuuk_severity.csv
→ columns: municipality, pcode, phase, confidence
```

**No more hardcoded dicts.** The severity CSV is the single source of truth.

### IDA maps → IDA analysis outputs

Read from the orchestrator's data structures (or a JSON/CSV sidecar written by `analyze_ida.py`):

| Map | Data needed | Source |
|---|---|---|
| Housing damage | Destroyed + Major per municipality | IDA `muni_agg` (already computed in orchestrator) |
| Displacement | Displaced pop / assessed pop rate | IDA `muni_agg` |
| Population assessed | Pop per municipality | IDA `muni_agg` |
| Coverage | Which of 40 municipalities have IDA records | IDA `muni_agg` keys vs full COD-AB list |

**Approach:** `analyze_ida.py` writes a `chuuk_ida_summary.json` sidecar alongside the Excel file. Map scripts read that instead of re-running the full pipeline.

### Satellite maps → Copernicus processed CSVs

Already available:

```
data/events/sinlaku-fsm/sat-imagery/processed/
├── copernicus_builtup_damage.csv       # 413 points (lat, lon, damage_grade, municipality)
└── copernicus_summary.json             # Aggregate stats
```

### Track maps → Track CSV

Already available:

```
data/events/sinlaku-fsm/track/sinlaku_track.csv
→ columns: lat, lon, datetime, category, wind_kt, wind_kmh
```

---

## 5. Implementation Roadmap

### Phase M1: Shared Module + Severity Maps (data-driven)

**Goal:** Replace hardcoded severity with `chuuk_severity.csv`, extract shared helpers.

| Task | Description |
|---|---|
| M1.1 | Create `scripts/mapping/__init__.py`, `core.py` (JIAF colours, fonts, fig defaults) |
| M1.2 | Create `boundaries.py` (ADM2 loader, Chuuk filter, CRS normalisation) |
| M1.3 | Create `legend.py` (JIAF phase legend builder) |
| M1.4 | Create `labels.py` (adjustText wrapper for municipality labels) |
| M1.5 | Create `attribution.py` (OCHA attribution block) |
| M1.6 | Write `generate_chuuk_analysis_maps.py` — severity sub-command: reads `chuuk_severity.csv`, produces 6 severity maps in `output/sinlaku-fsm/maps/chuuk/severity/` |
| M1.7 | Tests: verify severity CSV is read, all 40 municipalities have a phase, output PNGs are created |

**Dependencies:** geopandas, matplotlib, adjustText (already installed)

### Phase M2: IDA Analysis Maps

**Goal:** Visualise IDA field data as choropleth maps — each metric gets 6 sub-region views (overview, lagoon, mortlocks, NW pattiw, NW namonuito, NW hall) for large, detailed output.

| Task | Description |
|---|---|
| M2.1 | Add JSON sidecar export to `analyze_ida.py` (`chuuk_ida_summary.json`) |
| M2.2 | Coverage maps (×6 views) — binary has-data / no-data |
| M2.3 | Housing damage maps (×6 views) — destroyed+major % choropleth |
| M2.4 | Displacement maps (×6 views) — displacement rate choropleth |
| M2.5 | Population maps (×6 views) — assessed pop bubble maps |
| M2.6 | Tests: verify JSON sidecar, 24 output PNGs |

### Phase M3: Satellite Imagery Maps

**Goal:** Visualise Copernicus EMS damage points on municipality map with OSM building footprint context.

| Task | Description |
|---|---|
| M3.0 | Download OSM building footprints for Chuuk Lagoon via Overpass API → `data/events/sinlaku-fsm/sat-imagery/osm/chuuk_buildings.geojson` |
| M3.1 | Point map — 413 damage points colour-coded by grade on ADM2 basemap |
| M3.2 | Heatmap / density — kernel density or hex-bin of damage concentration |
| M3.3 | IDA vs Satellite comparison map — dual-panel or bivariate choropleth showing destroyed counts from both sources |
| M3.4 | Building footprint map — OSM building polygons with Copernicus damage points overlaid (spatial join: which buildings are near damage points) |
| M3.5 | Tests: verify point counts, building footprint load, output PNGs |

#### OSM Building Footprints

**Source:** OpenStreetMap via Overpass API  
**Script:** `scripts/download_osm_buildings.py`  
**Output:** `data/events/sinlaku-fsm/sat-imagery/osm/chuuk_buildings.geojson`  
**Bbox:** Chuuk Lagoon (lat 7.29–7.50, lon 151.75–151.95) — matches Copernicus coverage  
**Query:** `way["building"](bbox); relation["building"](bbox);`  
**Usage:** Background layer for satellite damage maps — shows building density context and enables spatial matching of Copernicus damage points to actual structures.

### Phase M4: Track Map Integration

**Goal:** Bring track maps into the shared module (keep existing output paths working).

| Task | Description |
|---|---|
| M4.1 | Refactor `generate_sinlaku_track_map.py` to use `mapping.core` colours and `mapping.boundaries` loaders |
| M4.2 | Replace hardcoded severity dict with `chuuk_severity.csv` read |
| M4.3 | Copy track outputs into `output/sinlaku-fsm/maps/chuuk/track/` alongside existing `output/sinlaku-fsm/maps/track/` |

### Phase M5 (Optional Enhancements)

| Task | Description |
|---|---|
| M5.1 | Add `contextily` basemap tiles to all maps (ocean/terrain) |
| M5.2 | Add scale bar and north arrow to all maps |
| M5.3 | SVG export alongside PNG for vector quality |
| M5.4 | Interactive Folium HTML versions for web |
| M5.5 | Event-generic CLI: `python scripts/generate_maps.py --event sinlaku-fsm --suite all` |

---

## 6. Script Interface

### New script: `scripts/generate_chuuk_analysis_maps.py`

```
Usage:
  python scripts/generate_chuuk_analysis_maps.py                # all suites
  python scripts/generate_chuuk_analysis_maps.py --suite severity
  python scripts/generate_chuuk_analysis_maps.py --suite ida
  python scripts/generate_chuuk_analysis_maps.py --suite satellite
  python scripts/generate_chuuk_analysis_maps.py --suite track

Output: output/sinlaku-fsm/maps/chuuk/{suite}/*.png
```

Each `--suite` can be run independently. Running with no arguments generates all 4 suites.

---

## 7. Dependencies

| Package | Used for | Status |
|---|---|---|
| `geopandas` | Boundary loading, spatial operations | Already installed |
| `matplotlib` | Static map rendering | Already installed |
| `shapely` | Geometry operations | Already installed (with geopandas) |
| `adjustText` | Label collision avoidance | Already installed |
| `numpy` | Numeric operations | Already installed |
| `requests` | OSM Overpass API building footprint download | Already installed |
| `contextily` | Basemap tiles (Phase M5 only) | **Not installed** — optional |

No new required dependencies.

---

## 8. Testing Strategy

```
scripts/test_mapping.py
├── test_core_jiaf_colors_complete()       # All phases 0–5 have colours
├── test_boundaries_load_chuuk_adm2()      # 40 municipalities loaded
├── test_severity_csv_read()               # CSV parsed, phases 1–5
├── test_severity_maps_generated()         # 6 PNGs created in severity/
├── test_ida_maps_generated()              # 4 PNGs created in ida/
├── test_sat_maps_generated()              # 4 PNGs created in sat-imagery/
└── test_no_hardcoded_severity()           # Grep: no MUNICIPALITY_SEVERITY dict
```

---

## 9. Naming Conventions

Following project conventions from `docs/SPECS.md`:

- Script: `generate_chuuk_analysis_maps.py` (territory-specific, `generate_` prefix)
- Module: `scripts/mapping/` (reusable, not event-specific)
- Output: `output/{slug}/maps/chuuk/{suite}/{filename}.png`
- No deprecated patterns (no `output/maps/cyclone-*`)
