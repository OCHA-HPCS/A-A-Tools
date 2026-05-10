# II-08 Infrastructure Exposure Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-08.01`, `II-08.02`, `II-08.03`.

Estimate exposed operational infrastructure using COD-PS first and OSM as fallback or supplement.

## EPIC Reference

EPIC file:

- `epic_core/src/services/osm.rs`

Useful EPIC behavior:

- fetches OSM infrastructure from hazard bboxes;
- optimizes and batches bbox queries;
- retries Overpass 429/504 failures;
- deduplicates nearby named features;
- indexes infrastructure in an R-tree;
- counts features inside hazard polygons.

## Source Priority

1. COD-PS from HDX where available.
2. OSM cached extract where COD-PS is missing or incomplete.
3. Manual/government lists where provided later.

Do not silently replace COD-PS with OSM. Record source flags per indicator.

## Infrastructure Classes

Minimum classes:

- health facilities;
- education facilities;
- roads;
- airports/airstrips/heliports;
- ports where available;
- bridges;
- shelters or community facilities where available.

## COD-PS Adapter

The adapter should:

- search HDX for selected country COD-PS packages;
- download available point/line layers;
- normalize field names and geometry CRS;
- classify features into the minimum classes;
- write processed GeoPackage/GeoJSON outputs;
- update `baseline_index.json`.

## OSM Adapter

The adapter should:

- build Overpass queries from selected-country hazard bboxes;
- batch bboxes to reduce query complexity;
- retry 429 and 504 responses;
- deduplicate named point features within a configurable distance;
- cache raw Overpass JSON;
- write processed GeoJSON.

## Exposure Output

By admin unit and band:

- `health_facilities_exposed`;
- `education_facilities_exposed`;
- `road_km_exposed`;
- `airports_exposed`;
- `ports_exposed`;
- `bridges_exposed`;
- `infrastructure_source_flags`.

Roads require length by intersection with band geometry, not point counting.

## Acceptance

- COD-PS missing data is recorded as a data gap.
- OSM fallback can run without changing exposure code.
- Feature counts are grouped by admin unit and hazard band.
- Road length is reported in kilometers.
