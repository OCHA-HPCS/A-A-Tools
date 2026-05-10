# II-06 Baseline And Admin Overlay Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-06.01` to `II-06.04`.

Prepare selected-country baselines and overlay hazard bands with admin boundaries.

## EPIC Reference

EPIC files:

- `epic_core/src/services/hdx.rs`
- `epic_core/src/services/cod.rs`
- `epic_core/src/processing/exposure.rs`

EPIC searches HDX for COD-AB, opens geospatial files with GDAL, detects name/P-code fields, builds an R-tree, and filters admin units by hazard bbox. A-A-Tools should reuse that design in Python with a baseline registry.

## Commands

```bash
python scripts/initial_impact/cli.py prepare-baseline --event {slug} --cod-ab --cod-ps
python scripts/initial_impact/cli.py check-baseline --event {slug}
```

Optional pre-cache:

```bash
python scripts/initial_impact/cli.py prepare-baseline --iso3 FSM --cod-ab --cod-ps
```

## Baseline Registry

Path:

```text
data/baseline/{ISO3}/baseline_index.json
```

The registry is the only interface exposure code should use. Raw download paths are implementation details.

## HDX Search

COD-AB search:

```text
name:cod-ab-{iso3_lower}
```

Preferred resources:

1. GeoPackage/GPKG;
2. Geodatabase/GDB;
3. Shapefile/SHP;
4. GeoJSON if available.

COD-PS search should use HDX package metadata and tags for operational datasets. It should record missing data explicitly.

## Admin Processing

Processed boundary output should normalize:

- `iso3`;
- `admin_level`;
- `admin_name`;
- `admin_pcode`;
- `parent_pcode`;
- geometry in EPSG:4326;
- source URL and HDX dataset/resource IDs.

## Overlay Rules

Use hazard bands from `hazard_geometry.json`.

1. Sort bands by intensity priority: 64 kt, 50 kt, 34 kt.
2. Build disjoint polygons by subtracting higher-intensity masks from lower-intensity masks.
3. Intersect selected admin units with disjoint bands.
4. Store exclusive band exposure geometry metrics.
5. Store cumulative thresholds separately later.

## Output

```text
data/events/{slug}/impact/exposure_admin.csv
data/events/{slug}/impact/exposure_admin.geojson
```

Minimum CSV columns:

- `event_slug`;
- `iso3`;
- `admin_level`;
- `admin_name`;
- `admin_pcode`;
- `parent_pcode`;
- `max_band`;
- `area_km2_by_band`;
- `source_flags`;
- `confidence`.

## Acceptance

- COD-AB can be prepared for selected countries.
- Missing COD-PS is recorded as `missing` or `manual_required`.
- Admin overlay does not double count overlapping bands.
- `exposure_admin.csv` includes only selected countries.
