# II-00 Contracts And Fixtures Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-00.01`, `II-00.02`, `II-00.03`.

Create the package skeleton, core contracts, validation helpers, and small fixtures needed by all later work.

## EPIC Reference

EPIC centralizes shared contracts in:

- `external_research/epic/crates/epic_core/src/models.rs`
- `external_research/epic/crates/epic_core/src/traits.rs`

Key ideas to reuse:

- standardized event object before analysis;
- hazard geometry abstraction that supports both polygons and grids;
- exposure result object with affected ISO3s, sources, and risk/confidence-style fields;
- explicit analysis progress object.

## Package Skeleton

```text
scripts/initial_impact/
  __init__.py
  cli.py
  schemas.py
  paths.py
  stages.py
  providers/
  baseline/
```

## Core Schemas

Use Python dataclasses or Pydantic models. Pydantic is preferred if already acceptable in repo dependencies; otherwise use dataclasses plus JSON Schema files.

Required models:

- `EventCandidate`
- `ProviderRecord`
- `SelectedEvent`
- `ActivationRecord`
- `StageStatus`
- `SourceRecord`
- `HazardGeometry`
- `CountrySelection`
- `BaselineIndex`
- `AdminExposure`
- `InitialImpactResult`

## Canonical Paths

Path helpers must generate, not hardcode, these directories:

```text
data/events/_registry/
data/events/{slug}/identity/
data/events/{slug}/impact/
data/events/{slug}/sources/
data/events/{slug}/sources/extracted_text/
data/sdr/{slug}/
data/baseline/{ISO3}/
output/{slug}/maps/
```

## Fixtures

Create small fixtures under:

```text
tests/fixtures/initial_impact/
  gdacs/
  reliefweb/
  hdx/
  geometry/
  baseline/
```

Required fixture types:

- GDACS RSS item for one TC.
- GDACS event GeoJSON response.
- GDACS KML snippet with point, track line, cone, 34 kt, 50 kt, and 64 kt wind radii where available.
- ReliefWeb disaster/report search response.
- HDX COD-AB search response.
- Minimal ADM0/ADM1 GeoJSON for geometry tests.

Large source files should not be committed. Store instructions and URLs in fixture README files when files are too large.

## Validation

Each JSON output should have:

- writer function;
- reader function;
- schema validation function;
- fixture test proving round-trip read/write.

## Acceptance

- `scripts/initial_impact/` imports successfully.
- Path helpers can create event, SDR, baseline, and output folders.
- Core schemas can serialize and validate fixture records.
- Tests do not require network access.
