# II-07 Population And Buildings Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-07.01`, `II-07.02`, `II-07.03`.

Estimate population and building exposure by selected admin unit and hazard band.

## EPIC Reference

EPIC file:

- `epic_core/src/services/worldpop.rs`

Useful EPIC behavior:

- constructs WorldPop URLs from ISO3;
- clips raster reads to hazard bbox;
- keeps raster values, width, height, transform, and inverse transform in memory;
- performs polygon zonal sums by checking pixel centers;
- reuses the same raster service interface for population and building counts.

## Inputs

- `country_selection.json`;
- `hazard_geometry.json`;
- selected-country `baseline_index.json`;
- processed COD-AB boundaries;
- WorldPop population raster;
- optional building-count raster.

## WorldPop Baseline

Store:

```text
data/baseline/{ISO3}/worldpop/raw/
data/baseline/{ISO3}/worldpop/processed/
```

Registry fields must include:

- year;
- resolution;
- constrained/unconstrained flag where known;
- source URL;
- local path;
- clip bbox;
- checksum;
- no-data policy.

## Exposure Calculation

For each selected admin unit and disjoint band:

1. Intersect admin geometry with band geometry.
2. Convert intersection bbox to raster pixel window.
3. Sum positive population values where pixel center falls inside intersection geometry.
4. Repeat for building raster when available.
5. Round final values, but preserve processing notes.

## Output Columns

Add to `initial_impact_admin.csv`:

- `population_wind_34kt_exclusive`;
- `population_wind_50kt_exclusive`;
- `population_wind_64kt_exclusive`;
- `population_wind_34kt_cumulative`;
- `population_wind_50kt_cumulative`;
- `population_wind_64kt_cumulative`;
- `buildings_wind_34kt_exclusive`;
- `buildings_wind_50kt_exclusive`;
- `buildings_wind_64kt_exclusive`.

## Acceptance

- Raster clipping uses selected event bbox, not full global rasters.
- Population exposure is computed for selected countries only.
- Missing building raster does not fail population exposure.
- Source URL and raster year are recorded in source index or baseline index.
