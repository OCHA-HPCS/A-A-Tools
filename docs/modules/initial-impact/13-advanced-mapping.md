# II-12 Advanced Mapping for Initial Impact Reports

> Roadmap IDs: II-12.01 to II-12.08  
> Status: not-started  
> Last updated: 11 May 2026

## Scope

Upgrade the Initial Impact map output (`map_output.py`) from a basic vector-only PNG to a suite of professional, ESRI-basemapped map products suitable for:

- embedding in Word reports (DOCX) and Excel workbooks;
- referencing from Markdown reports;
- standalone print-quality coordination briefing products (A4/Letter, 300 DPI);
- operational handoff to MapAction, OCHA, and partner GIS teams.

The current `map_output.py` (II-09.03) produces a single flat vector map with no basemap tiles, no scale bar, no north arrow, and no professional attribution. The Sinlaku and Maila event mapping modules (`scripts/mapping/`, `scripts/mapping_slb/`) already have reusable infrastructure for ESRI basemaps, scale bars, attribution, and label placement. This spec consolidates those capabilities into the Initial Impact pipeline and adds new map types.

## Design Principles

1. **Reuse existing mapping infrastructure.** The `scripts/mapping/` package already has `basemap.py`, `labels.py`, `legend.py`, `attribution.py`. The Initial Impact map generator should import from those modules rather than duplicate code.
2. **ESRI basemaps via contextily.** Already proven in the project. No API key required for the four standard providers (OceanBasemap, WorldImagery, WorldShadedRelief, CartoDB.Positron).
3. **Graceful degradation.** If contextily is unavailable (offline analyst), maps must still render with a clean fallback background. This pattern already exists in `scripts/mapping/basemap.py`.
4. **One report model, multiple map products.** The II-11 report data model feeds both the report exports and the map generator. Maps read from `initial_impact.json`, `hazard_geometry.json`, `exposure_admin.geojson`, and track data.
5. **Print quality.** All maps must render at 300 DPI for report insertion. Current default is 150 DPI.

## Research Summary

### Existing Codebase Capabilities

| Module | Capability | Reusable? |
|---|---|---|
| `scripts/mapping/basemap.py` | contextily tile overlay (ESRI Ocean, Imagery, Terrain, CartoDB), graceful degradation | Yes — import directly |
| `scripts/mapping/labels.py` | adjustText smart label placement with white halo | Yes — import directly |
| `scripts/mapping/legend.py` | Saffir-Simpson, severity, satellite damage legends | Yes — extend for wind band legend |
| `scripts/mapping/attribution.py` | MapAction-style footer with data sources, disclaimer | Yes — parameterize for Initial Impact |
| `scripts/mapping/core.py` | JIAF severity colors, Saffir-Simpson track colors, figure defaults | Yes — import constants |
| `scripts/mapping/boundaries.py` | COD-AB boundary loader with severity join | Partially — needs generalization for any event |
| `scripts/mapping_slb/core.py` | SLB-specific tile providers, province colors | Constants only |
| `generate_sinlaku_track_map.py` | TC track with Saffir-Simpson colors, wind radii circles, date labels | Pattern to replicate |
| `generate_maila_track_map.py` | TC track with wind radii, peak intensity star, province labels | Pattern to replicate |
| `generate_chuuk_analysis_maps.py` | ESRI basemap with auto-zoom, MapAction footer, inset location map | Pattern to replicate |
| `scripts/initial_impact/map_output.py` | Basic wind radii + track + admin units (no basemap, no scale bar) | Upgrade target |

### External Libraries Evaluated

| Library | Purpose | Decision |
|---|---|---|
| **contextily** (already used) | XYZ tile basemaps from 524+ providers including ESRI | **Use** — add to `requirements.txt` as optional |
| **matplotlib-scalebar** (already used) | Scale bar for geographic maps | **Use** — add to `requirements.txt` as optional |
| **cartopy** | Map projections, coastlines, borders | **Evaluate** — provides PlateCarree/Mercator projections, natural earth features. Heavier dependency but professional cartographic output |
| **tropycal** | TC track data from HURDAT2/IBTrACS, storm plotting with cartopy | **Reference only** — too heavy a dependency; we already have track data from GDACS/IBTrACS. Borrow plotting patterns |
| **folium** | Interactive HTML maps (Leaflet.js) | **Defer** — for future web dashboard, not for report embedding |
| **plotly + kaleido** | Interactive maps with static export | **Defer** — adds heavy dependency for marginal benefit over matplotlib |

### ESRI Basemap Providers (via contextily/xyzservices)

| Provider | Best For | Already Used? |
|---|---|---|
| `Esri.OceanBasemap` | Ocean/reef/lagoon context (primary for Pacific SIDS) | Yes |
| `Esri.WorldImagery` | Satellite imagery for damage/infrastructure context | Yes |
| `Esri.WorldShadedRelief` | Terrain/topography for wind exposure context | Yes |
| `Esri.WorldTopoMap` | Topographic with labels (good for infrastructure maps) | New |
| `Esri.WorldGrayCanvas` | Minimal gray canvas for clean data overlay | New |
| `Esri.NatGeoWorldMap` | National Geographic style (print-quality aesthetics) | New |
| `CartoDB.Positron` | Light roads + labels (humanitarian reference) | Yes |
| `CartoDB.DarkMatter` | Dark theme for contrast with bright data overlays | New |
| `OpenStreetMap.HOT` | Humanitarian OpenStreetMap (OCHA standard) | New |

No API key is required for any of the above providers. All are free for non-commercial/humanitarian use.

### Relevant GitHub Repositories Reviewed

| Repository | Stars | Relevance | Takeaway |
|---|---|---|---|
| [tropycal/tropycal](https://github.com/tropycal/tropycal) | 173 | TC track visualization, HURDAT2/IBTrACS, cartopy | Saffir-Simpson color-coded tracks, wind radii quadrant plotting, forecast cone generation. Borrow patterns, not the library |
| [GeoscienceAustralia/tcrm](https://github.com/GeoscienceAustralia/tcrm) | ~200 | Statistical TC wind hazard model | Wind field parametric models. Too specialized for our needs |
| [unicef-drp/TC-ECMWF-Forecast-Pipeline](https://github.com/unicef-drp/TC-ECMWF-Forecast-Pipeline) | 4 | ECMWF TC forecast pipeline with Dash visualization | Wind threshold envelope polygons (WKT), ensemble track visualization. Good pattern for wind contour overlay |
| [miniufo/besttracks](https://github.com/miniufo/besttracks) | ~40 | Unified IBTrACS best-track interface | Track data normalization. We already have this via our IBTrACS provider |
| [HuSophia/TC-Viz](https://github.com/HuSophia/TC-Viz) | ~5 | IBTrACS track visualization | Basic track plotting. Our existing track map scripts are more sophisticated |
| [Track-Gen/TrackGen](https://github.com/Track-Gen/TrackGen) | ~10 | Simple TC track map generator (JavaScript) | Web-based. Not applicable to our Python/matplotlib stack |

## Map Products

### Map Suite for Initial Impact Reports

| Map ID | Name | Basemap | Content | Output | Report Embed |
|---|---|---|---|---|---|
| `M01` | Regional overview | Esri.OceanBasemap | TC track + wind radii + affected countries highlighted | `initial_impact_overview.png` | Word (full page), Markdown (reference) |
| `M02` | Exposure choropleth | Esri.OceanBasemap | Admin units colored by population exposure band | `initial_impact_exposure.png` | Word (full page), Excel (Summary sheet) |
| `M03` | Track detail | Esri.WorldGrayCanvas | Saffir-Simpson color-coded track, 6-hourly positions, date labels, peak intensity, wind radii at key positions | `initial_impact_track.png` | Word (section), Markdown (reference) |
| `M04` | Infrastructure overlay | Esri.WorldTopoMap | Health, education, road exposure on admin boundaries | `initial_impact_infrastructure.png` | Word (section), Excel (Infrastructure sheet) |
| `M05` | Confidence/data gaps | CartoDB.Positron | Admin units colored by confidence level, data gap indicators | `initial_impact_confidence.png` | Word (appendix) |
| `M06` | Inset location map | Esri.NatGeoWorldMap or Natural Earth | Small regional context map showing affected area in wider geography | Embedded in M01/M02 | Word (inset in overview) |

### Map Product Properties

All maps share:

| Property | Value |
|---|---|
| DPI | 300 (print quality) |
| Format | PNG (primary), SVG (optional vector) |
| CRS | EPSG:4326 (WGS84) — consistent with all existing maps |
| Scale bar | Yes — via `matplotlib-scalebar` (optional graceful degradation) |
| North arrow | Yes — via matplotlib annotation (already in `basemap.py`) |
| Attribution | MapAction-style footer with data sources, generation timestamp, provisional caveat |
| Legend | Wind band, Saffir-Simpson, exposure level as appropriate per map |
| Label placement | adjustText collision avoidance for admin unit names |
| Auto-zoom | 10% padding around data extent (existing pattern) |
| Fallback | Plain ocean-blue background if contextily unavailable |

## Architecture

### Module Structure

```
scripts/initial_impact/
├── map_output.py          # Existing — upgrade to orchestrator
├── map_products.py        # NEW — individual map product generators
└── map_config.py          # NEW — map style configuration and defaults
```

### Import from Existing Mapping Modules

```python
# map_output.py will import shared infrastructure:
from scripts.mapping.basemap import add_basemap, add_scalebar, add_north_arrow
from scripts.mapping.labels import add_smart_labels
from scripts.mapping.legend import build_saffir_simpson_legend
from scripts.mapping.attribution import add_attribution_footer
from scripts.mapping.core import SAFFIR_SIMPSON_COLORS, SEVERITY_COLORS
```

This avoids duplicating the contextily integration, scale bar logic, and label collision avoidance already built and tested in the Sinlaku/Maila mapping modules.

### Map Config

```python
# map_config.py — centralized style configuration
MAP_PROFILES = {
    "overview": {
        "basemap": "Esri.OceanBasemap",
        "basemap_alpha": 0.35,
        "figsize": (12, 9),
        "dpi": 300,
        "include_track": True,
        "include_wind_radii": True,
        "include_admin_exposure": True,
        "include_inset": True,
        "include_scale_bar": True,
        "include_north_arrow": True,
        "include_attribution": True,
    },
    "exposure": {
        "basemap": "Esri.OceanBasemap",
        "basemap_alpha": 0.30,
        "figsize": (12, 9),
        "dpi": 300,
        "include_track": False,
        "include_wind_radii": True,
        "include_admin_exposure": True,
        "admin_color_by": "population_total",
        "include_scale_bar": True,
    },
    "track": {
        "basemap": "Esri.WorldGrayCanvas",
        "basemap_alpha": 0.40,
        "figsize": (14, 8),
        "dpi": 300,
        "include_track": True,
        "track_color_by": "saffir_simpson",
        "include_wind_radii": True,
        "wind_radii_positions": "6hourly",
        "include_date_labels": True,
        "include_peak_marker": True,
    },
    "infrastructure": {
        "basemap": "Esri.WorldTopoMap",
        "basemap_alpha": 0.30,
        "figsize": (12, 9),
        "dpi": 300,
        "include_admin_exposure": True,
        "admin_color_by": "max_band",
        "include_infrastructure_points": True,
    },
    "confidence": {
        "basemap": "CartoDB.Positron",
        "basemap_alpha": 0.40,
        "figsize": (12, 9),
        "dpi": 300,
        "include_admin_exposure": True,
        "admin_color_by": "confidence",
    },
}
```

## CLI Integration

Extend `make-map` command:

```bash
# Generate all map products (default)
python scripts/initial_impact/cli.py make-map sinlaku-fsm

# Generate specific map products
python scripts/initial_impact/cli.py make-map sinlaku-fsm --products overview,track,exposure

# Override DPI
python scripts/initial_impact/cli.py make-map sinlaku-fsm --dpi 300

# Override basemap provider
python scripts/initial_impact/cli.py make-map sinlaku-fsm --basemap Esri.WorldImagery
```

Options:

| Option | Purpose |
|---|---|
| `--products` | Comma-separated list of map product IDs to generate (default: all) |
| `--dpi` | Output DPI override (default: 300) |
| `--basemap` | Override basemap provider for all maps |
| `--no-basemap` | Disable basemap tiles (offline mode) |
| `--format` | Output format: `png` (default), `svg`, `both` |

## Report Integration

### Word Report (II-11.04)

- M01 (overview) → full-page image after key messages section
- M02 (exposure) → full-page image in exposure summary section
- M03 (track) → half-page image in methodology/context section
- M04 (infrastructure) → half-page image in infrastructure section
- M05 (confidence) → appendix page
- All inserted via `python-docx` `add_picture()` with fixed width (6.5 inches for full-page, 3.25 for half-page)

### Excel Workbook (II-11.03)

- M02 (exposure) → embedded image in Summary sheet header area
- M04 (infrastructure) → embedded image in Infrastructure sheet
- Inserted via `openpyxl` `add_image()` with appropriate sizing

### Markdown Report (II-11.02)

- All maps referenced via relative path: `![Overview Map](../../output/{slug}/maps/initial_impact_overview.png)`
- Markdown is the narrative source; maps are produced separately and linked

## Output Paths

```text
output/{slug}/maps/
├── initial_impact_overview.png        # M01
├── initial_impact_exposure.png        # M02
├── initial_impact_track.png           # M03
├── initial_impact_infrastructure.png  # M04
├── initial_impact_confidence.png      # M05
├── initial_impact.png                 # Legacy single map (backward compat)
└── map_manifest.json                  # Map generation metadata
```

## Dependencies

### Required (already in requirements.txt)

- `matplotlib >= 3.8`
- `geopandas >= 0.14`
- `shapely >= 2.0`
- `adjustText >= 1.2`

### Optional (add to requirements.txt with comment)

```
# Map basemap tiles (optional — maps render without it)
contextily>=1.6
# Scale bar for geographic maps (optional)
matplotlib-scalebar>=0.8
```

### Evaluated but Not Required

- `cartopy` — powerful but heavy install (requires GEOS/PROJ C libraries). Defer unless projection support beyond EPSG:4326 is needed.
- `tropycal` — too heavy; borrow patterns for Saffir-Simpson coloring and wind radii rendering.
- `folium` — for future interactive dashboard, not report embedding.

## Work Packages

| ID | Priority | Work package | Depends on | Main output | Status |
|---|---|---|---|---|---|
| II-12.01 | P1 | Map config and style profiles | II-09.03 | `map_config.py` with profile definitions | not-started |
| II-12.02 | P1 | Integrate contextily basemaps into Initial Impact maps | II-12.01, mapping.basemap | ESRI-basemapped overview map | not-started |
| II-12.03 | P1 | Saffir-Simpson track detail map | II-12.02 | Color-coded track with wind radii and date labels | not-started |
| II-12.04 | P1 | Population exposure choropleth map | II-12.02 | Admin units colored by exposure level | not-started |
| II-12.05 | P2 | Infrastructure overlay map | II-12.02, II-08.03 | Health/education/road point overlay | not-started |
| II-12.06 | P2 | Confidence/data gap visualization map | II-12.02, II-09.02 | Admin units colored by confidence | not-started |
| II-12.07 | P2 | Inset location map generator | II-12.02 | Regional context inset for overview maps | not-started |
| II-12.08 | P1 | Map manifest and report embed helpers | II-12.02, II-11.01 | `map_manifest.json`, DOCX/Excel image insertion helpers | not-started |

## Acceptance

- `make-map` produces at minimum M01 (overview) and M02 (exposure) with ESRI basemaps.
- Maps render at 300 DPI with scale bar, north arrow, and attribution footer.
- Maps render without error when contextily is not installed (graceful degradation).
- Word report embeds overview and exposure maps.
- Excel workbook embeds exposure map in Summary sheet.
- Markdown report references map paths correctly.
- Map manifest records which maps were generated and their file paths.
- Existing `initial_impact.png` backward compatibility is preserved.
- All new map products use the shared `scripts/mapping/` infrastructure (no duplicated basemap/label/legend code).

## Tests

- Fixture-based test: map config profiles load correctly.
- Fixture-based test: map generator runs with mock data (no tile fetch).
- Offline test: maps render without contextily installed.
- Integration test: `make-map` produces expected files in `output/{slug}/maps/`.
- Report integration test: Word/Excel embed maps without error.
