# II-04 Hazard Geometry Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-04.01`, `II-04.02`.

Download GDACS hazard products and normalize tropical cyclone geometry for exposure analysis.

## EPIC Reference

EPIC files:

- `epic_provider_gdacs/src/lib.rs`
- `epic_provider_gdacs/src/kml.rs`
- `epic_core/src/models.rs`

EPIC's useful GDACS behavior:

- exposes product URLs for polygons, event data, KML, CAP;
- parses KML placemarks into GeoJSON;
- treats GDACS closed `LineString` features for wind radii/cones/alerts as polygons;
- filters degenerate polygons;
- preserves track points and track lines separately.

## Command

```bash
python scripts/initial_impact/cli.py fetch-geometry {slug}
```

## Raw Products

Store raw GDACS files:

```text
data/events/{slug}/sources/gdacs/
  gdacs_event_data.json
  gdacs_polygons.json
  gdacs_event.kml
  gdacs.cap
```

Add each to `source_index.json`.

## Normalized Output

```text
data/events/{slug}/impact/hazard_geometry.json
```

Required fields:

```yaml
hazard_geometry:
  event_slug: string
  source: gdacs
  path_type: forecast|observed|best_track|mixed
  geometry_type: wind_radius_polygon|forecast_cone|track_buffer|raster_grid
  source_url: string
  retrieved_at: datetime
  bbox: [min_lon, min_lat, max_lon, max_lat]
  features:
    - feature_id: string
      feature_type: track_point|track_segment|wind_field|cone|alert_envelope
      band_id: wind_34kt|wind_50kt|wind_64kt|unknown|null
      valid_time: datetime|null
      geometry_path: path
```

## KML Parser Requirements

- Parse `Point`, `LineString`, and `Polygon`.
- Convert GDACS `WindRadii`, `Cones`, `Green`, `Orange`, `Red`, and `Affected` `LineString` records to polygons when closed.
- Preserve track lines as lines.
- Preserve track points as points.
- Filter polygons with fewer than three unique coordinates.
- Normalize wind thresholds to 34 kt, 50 kt, and 64 kt when IDs or names expose the threshold.
- Write parser warnings to stage status.

## Tests

Use fixture KML snippets for:

- valid track point;
- valid track line;
- valid wind-radius polygon;
- valid cone polygon;
- degenerate wind-radius polygon;
- mixed feature sequence that proves coordinates do not bleed between placemarks.

## Acceptance

- `fetch-geometry` writes `hazard_geometry.json`.
- Raw GDACS products are indexed.
- Parser tests run without network access.
- Hazard bbox is generated from normalized features.
