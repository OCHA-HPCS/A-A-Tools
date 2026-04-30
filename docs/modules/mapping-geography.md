# Mapping And Geography Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `scripts/mapping/`
- `scripts/generate_*_maps.py`
- Boundary data in `data/boundaries/`
- P-code matching
- Spatial joins
- GIS export support

## Current Responsibilities

Mapping and geography code currently:

- Loads ADM0/ADM1/ADM2 boundaries.
- Loads population and severity CSVs.
- Merges severity into boundaries.
- Generates static PNG maps.
- Adds basemaps, legends, labels, scale bars, north arrows, attribution, and inset maps.
- Supports satellite spatial joins through related modules.

## Current Shared Mapping Package

| Module | Current responsibility | Future target |
|---|---|---|
| `mapping/core.py` | Paths, severity colors/labels, satellite colors, track colors, figure defaults, name normalization | Remove event hardcoding; turn into map style config |
| `mapping/boundaries.py` | Load ADM boundaries, severity, population, merge severity | Move boundary loading to geography package |
| `mapping/basemap.py` | Basemap provider resolution, basemap, scale bar, north arrow, inset map | Keep as map rendering utility |
| `mapping/attribution.py` | Attribution and footer text | Keep as map metadata utility |
| `mapping/labels.py` | Label placement | Keep as map rendering utility |
| `mapping/legend.py` | Severity, satellite, and storm-track legends | Keep as map rendering utility |

## Current Event Map Scripts

| Script | Current role | Future target |
|---|---|---|
| `generate_sinlaku_track_map.py` | Storm track maps | `products/maps.py --template cyclone_track` |
| `generate_sinlaku_maps.py` | FSM regional severity maps | `products/maps.py --template admin_severity` |
| `generate_chuuk_maps.py` | Chuuk severity maps | `products/maps.py --template admin_severity_detail` |
| `generate_chuuk_analysis_maps.py` | Chuuk analysis maps | Configured analytical map profile |
| `generate_maila_maps.py` | Maila PNG/SLB maps | Configured admin map profile |

## Geography Contract

Future geography objects should expose:

```yaml
admin_unit:
  event_slug: string
  country_iso3: string
  admin_level: ADM0|ADM1|ADM2|ADM3|custom
  name: string
  pcode: string
  parent_name: string|null
  parent_pcode: string|null
  population: int|null
  geometry: geometry|null
  centroid_lat: float|null
  centroid_lon: float|null
```

## Boundary Registry Contract

Boundaries should be declared in event config or a boundary registry:

```yaml
boundaries:
  fsm_adm2:
    country_iso3: FSM
    admin_level: ADM2
    path: data/boundaries/fsm/adm2/fsm_admbnda_adm2.shp
    name_field: ADM2NAME
    pcode_field: ADM2_PCODE
    parent_name_field: ADM1NAME
    crs: EPSG:4326
```

## Map Product Contract

Every map product should declare:

```yaml
map:
  event_slug: string
  template: admin_severity|cyclone_track|satellite_damage|affected_population
  output_path: path
  boundary_layer: string
  data_layer: path
  join_key_boundary: string
  join_key_data: string
  title: string
  subtitle: string|null
  sources: list[string]
  generated_at: datetime
```

## Required Map Templates

| Template | Purpose | Required data |
|---|---|---|
| `admin_severity` | Choropleth by admin unit | Boundaries, severity phase |
| `admin_sector_score` | Sector/pillar score maps | Boundaries, pillar score |
| `cyclone_track` | Storm track and intensity | Track points, affected boundaries |
| `satellite_damage` | Copernicus/WFP damage points/polygons | Satellite layers, boundaries |
| `affected_population` | Estimated affected population | Scenario output, boundaries |
| `coverage` | Assessment coverage | Assessment admin units, boundaries |

## P-Code Matching Spec

P-code matching should be a geography service:

1. Exact normalized name match.
2. Alias match.
3. Parent-aware fuzzy match.
4. Optional coordinate-in-polygon match.
5. Confidence score and match method.

Output:

```yaml
pcode_match:
  input_name: string
  matched_name: string|null
  pcode: string|null
  method: exact|alias|fuzzy|coordinate|none
  confidence: high|medium|low|none
  notes: list[string]
```

## Refactoring Plan

1. Extract boundary loading and P-code matching into `geography/`.
2. Move hardcoded `sinlaku-fsm` paths out of `mapping/core.py`.
3. Create map profile configs.
4. Convert one event map script at a time to map profiles.
5. Add visual smoke tests that confirm maps are non-empty and contain expected layers.

## Acceptance Criteria

- Existing maps can still be regenerated.
- Boundaries are loaded from config, not hardcoded paths.
- P-code matching is shared by assessment, mapping, and reports.
- Map outputs include source attribution and generated timestamp.
- New event map generation requires config, not new Python scripts.

