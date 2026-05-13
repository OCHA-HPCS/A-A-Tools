# Analysis Workflow Guide — Initial Impact Pipeline

This document describes the end-to-end workflow for running the Initial Impact
analysis module offline, from raw track data to polished analyst-ready reports.

## Quick Start

```bash
# Run a single event
python -m scripts.initial_impact.run_pipeline --event sinlaku-fsm

# Run all configured events
python -m scripts.initial_impact.run_pipeline --all

# Available events: sinlaku-fsm, maila-slb
```

## Pipeline Stages

The pipeline executes the following stages sequentially:

| Stage | Purpose | Output |
|-------|---------|--------|
| 1. Seed workspace | Create event directories and identity files | `data/events/{slug}/identity/`, `impact/`, `sources/` |
| 2. Build hazard geometry | Convert track CSV to wind-radii polygons | `data/events/{slug}/impact/hazard_geometry.json` |
| 3. Setup baseline | Link/convert admin boundaries to COD-AB GeoJSON | `data/baseline/{ISO3}/cod-ab/*.geojson` |
| 4. Overlay | Intersect hazard bands with admin boundaries | `exposure_admin.csv`, `exposure_admin.geojson` |
| 5. Exposure | Population + infrastructure + building estimates | `initial_impact.json`, `exposure_full.csv` |
| 6. Maps | Generate overview and track PNG maps | `output/{slug}/maps/initial_impact.png` |
| 7. Reports | Export Markdown, Excel, Word reports | `output/{slug}/reports/Initial Impact/` |

## Input Requirements

### Track Data

Track CSV files are stored in `data/events/{slug}/track/` with columns:

- **Required:** `datetime`, `lat`, `lon`, `wind_kt`, `category`
- **Optional (quadrant radii):** `r34_ne`, `r34_se`, `r34_sw`, `r34_nw`, `r50_*`, `r64_*`

If quadrant radii columns are present, the pipeline uses actual wind extent data.
If absent, circular radii are synthesized from peak wind speed using Knaff-Zehr
empirical relationships.

### Admin Boundaries

Boundaries are sourced from:
- **GeoJSON** (preferred): `data/boundaries/{iso3_lower}/` — must be WGS84 (EPSG:4326)
- **Shapefile**: `data/boundaries/{iso3_lower}/adm{N}/` — automatically reprojected to WGS84

Supported field naming conventions:
- COD-AB: `ADM1_EN`, `ADM1_PCODE`, `ADM0_PCODE`
- OCHA: `ADM1_NAME`, `ADM1_PCODE`
- geoBoundaries: `shapeName`, `shapeISO`, `shapeGroup`

### Population (Optional)

WorldPop constrained population rasters in `data/baseline/{ISO3}/worldpop/`.
When unavailable, the pipeline falls back to proportional area-based estimates
using known country population totals.

## Output Products

### Reports (`output/{slug}/reports/Initial Impact/`)

| Format | File | Purpose |
|--------|------|---------|
| Markdown | `initial_impact_{slug}.md` | Git-friendly narrative, easy to review |
| Excel | `initial_impact_{slug}.xlsx` | Multi-sheet workbook (Summary, Admin Exposure, Infrastructure, Sources, Data Gaps, Methodology) |
| Word | `initial_impact_{slug}.docx` | Formatted document for external sharing |

### Maps (`output/{slug}/maps/`)

- `initial_impact.png` — Overview map with wind bands and admin boundaries
- Advanced maps (when basemap tiles available): overview, track, exposure, infrastructure

### Data (`data/events/{slug}/impact/`)

- `initial_impact.json` — Structured impact assessment with all exposure layers
- `hazard_geometry.json` — Wind radii polygons in GeoJSON-compatible format
- `exposure_admin.csv` — Per-admin-unit area exposure by wind band
- `exposure_full.csv` — Full exposure table with population + infrastructure

## Adding a New Event

1. **Create track CSV** in `data/events/{new-slug}/track/{name}_track.csv`
2. **Ensure boundaries exist** in `data/boundaries/{iso3_lower}/`
3. **Add event config** to `EVENTS` dict in `scripts/initial_impact/run_pipeline.py`:

```python
"new-slug": {
    "event_name": "Event Name",
    "hazard_type": "TC",
    "iso3_list": ["ISO"],
    "event_date": "YYYY-MM-DD",
    "gdacs_event_id": 12345,
    "glide": "TC-YYYY-NNNNNN-ISO",
    "activation_level": "A2",
    "track_csv": ROOT / "data" / "events" / "new-slug" / "track" / "name_track.csv",
    "admin_shapefile": ROOT / "data" / "boundaries" / "iso" / "adm1" / "iso_admbnda_adm1.shp",
    "admin_geojson": None,  # or path to GeoJSON
    "admin_level": 1,
    "peak_wind_kt": 100,
    "storm_name": "Name",
    "basin": "WP",
}
```

4. **Run:** `python -m scripts.initial_impact.run_pipeline --event new-slug`

## Confidence Assessment

Each report includes an automated confidence score (0–1) based on:

| Factor | Weight | Notes |
|--------|--------|-------|
| Geometry type | 25% | Observed > best_track > forecast |
| Population data | 25% | WorldPop + COD-PS > WorldPop > proportional |
| Admin boundaries | 20% | COD-AB present and valid |
| Infrastructure | 15% | OSM data availability |
| COD-PS adjustment | 15% | Dasymetric correction applied |

## Data Gaps and Limitations

The pipeline automatically identifies and reports data gaps:

- **WorldPop unavailable**: Falls back to proportional estimates (lower confidence)
- **OSM unavailable**: No infrastructure exposure reported
- **COD-PS unavailable**: Population may be undercounted in rural SIDS
- **Forecast geometry**: Higher uncertainty than observed/best-track geometry

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| 0 exposure records | Boundaries don't intersect hazard | Check CRS (must be WGS84), verify lat/lon overlap |
| 0 population | No WorldPop raster available | Pipeline uses proportional fallback automatically |
| Map generation fails | Missing matplotlib/basemap | Overview map still works; advanced maps may fail |
| Permission denied on reports | Directory exists as file or is locked | Close open files, check directory permissions |
| Unicode errors in terminal | Windows cp1252 encoding | Set `$env:PYTHONIOENCODING = "utf-8"` before running |

## Module Architecture

```
scripts/initial_impact/
├── run_pipeline.py      # Full offline pipeline runner (this workflow)
├── cli.py               # CLI entry point for individual stages
├── paths.py             # Canonical path helpers
├── schemas.py           # Dataclasses + JSON I/O
├── overlay.py           # Hazard/admin intersection
├── population.py        # WorldPop population analysis
├── confidence.py        # Automated confidence scoring
├── impact_writer.py     # Consolidated output writer
├── report_model.py      # Report data model builder
├── export_markdown.py   # Markdown report exporter
├── export_excel.py      # Excel workbook exporter
├── export_word.py       # Word document exporter
├── map_output.py        # Map generation
└── map_products.py      # Advanced map products
```
