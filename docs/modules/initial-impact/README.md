# Initial Impact Detailed Specs

> Last updated: 13 May 2026

These specs expand `docs/INITIAL_IMPACT_ROADMAP.md` into developer-ready work packages. Each file maps to the numbered roadmap IDs and borrows practical design patterns from the EPIC repository reviewed under `external_research/epic/`.

## Spec Index

| Spec | Roadmap IDs | Developer scope |
|---|---|---|
| `00-contracts-fixtures.md` | II-00.* | Package skeleton, schemas, fixtures, validation |
| `01-event-discovery-activation.md` | II-01.* | Provider contracts, GDACS/ReliefWeb discovery, candidate merge, activation gate |
| `02-stage-runner-cli.md` | II-02.* | Analyst CLI, stage status, rerun behavior |
| `03-sdr-source-index.md` | II-03.* | ReliefWeb SDR download, source index, manifest |
| `04-hazard-geometry.md` | II-04.* | GDACS product download, KML parsing, normalized hazard geometry |
| `05-country-selection.md` | II-05.* | ADM0 candidate detection, operator selection |
| `06-baseline-admin-overlay.md` | II-06.* | Baseline registry, HDX/COD-AB/COD-PS, admin overlay, disjoint bands |
| `07-population-buildings.md` | II-07.* | WorldPop population and building exposure |
| `08-infrastructure-exposure.md` | II-08.* | COD-PS and OSM infrastructure exposure |
| `09-impact-products-confidence.md` | II-09.* | Initial impact outputs, confidence, maps, source comparison |
| `11-database-sink.md` | II-HR6.01 | Database sink contract for activation, source, exposure, confidence, and data-gap persistence |
| `12-report-exports.md` | II-11.* | Final Markdown, Excel, and Word Initial Impact report exports |
| `13-advanced-mapping.md` | II-12.* | Advanced ESRI-basemapped map products for report embedding |
| `../../reviews/initial-impact-hardening-review-2026-05-11.md` | II-HR.* | Code review findings, testing gaps, missing-data rules, and hardening rounds |
| `14-country-specific-processing.md` | II-HR10.*, II-HR11.01-II-HR11.04 | Country-boundary integrity, per-country baselines, country-scoped reports, and map products |
| `15-six-tc-validation-regression.md` | II-HR11.05 | Regression expectations for Sinlaku, Maila, Gezani, Fung-Wong, Kalmaegi, and Melissa |
| `../../reviews/6-tc-tests-review.md` | II-HR10.*, II-HR11.* | Detailed six-event review findings and external source synthesis |

## EPIC Patterns Used

| EPIC pattern | Local adaptation |
|---|---|
| `EventFinder`, `HazardDataProvider`, `ProductDiscovery` traits | Python provider protocols for discovery, geometry, and products |
| `StandardizedEvent` | `event_candidate` plus selected `event_details.json` |
| `HazardGeometry::Grid` and `HazardGeometry::Polygons` | `hazard_geometry.json` supporting polygon bands first and raster grids later |
| `AnalysisProgress` and `analysis_jobs` | Local `stage_status.json` first, NATS/job table later |
| GDACS product/KML parser | Python GDACS downloader and KML parser with fixtures |
| HDX COD lookup and admin R-tree | Baseline registry plus processed COD-AB boundaries |
| WorldPop bbox clipping | Selected-country raster cache clipped to hazard bbox |
| OSM bbox batching/deduplication | OSM fallback adapter with cache and source flags |
| Disjoint polygon bands before aggregation | Exclusive band exposure and cumulative threshold exposure |

## Development Rule

Roadmap work packages should link to one detailed spec before implementation starts. If code needs behavior not covered here, update the spec in the same PR.
