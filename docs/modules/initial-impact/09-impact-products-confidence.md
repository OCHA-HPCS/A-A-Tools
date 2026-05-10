# II-09 Impact Products And Confidence Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-09.01` to `II-09.04`.

Create final initial-impact outputs, confidence scoring, data gaps, maps, and source comparison.

## EPIC Reference

EPIC writes `ExposureResult` with:

- affected ISO3s;
- admin exposure records;
- infrastructure;
- risk level;
- bbox;
- source list.

A-A-Tools should produce a richer humanitarian output with confidence and data gaps rather than a single simple risk level.

## Commands

```bash
python scripts/initial_impact/cli.py run-exposure {slug}
python scripts/initial_impact/cli.py make-map {slug}
```

## Outputs

```text
data/events/{slug}/impact/initial_impact.json
data/events/{slug}/impact/initial_impact_admin.csv
data/events/{slug}/impact/initial_impact_sources.json
output/{slug}/maps/initial_impact.png
```

## Initial Impact JSON

Minimum structure:

```yaml
initial_impact_result:
  event_slug: string
  generated_at: datetime
  activation_level: A0|A1|A2|SD
  geometry_mode: forecast|observed|best_track|mixed
  selected_iso3s: list[string]
  summary:
    population_exposed_34kt: int|null
    population_exposed_50kt: int|null
    population_exposed_64kt: int|null
    buildings_exposed: int|null
    health_facilities_exposed: int|null
    education_facilities_exposed: int|null
    road_km_exposed: number|null
    source_disagreement: low|medium|high|unknown
    overall_confidence: low|medium|high
  priority_admin_units: list[object]
  data_gaps: list[string]
  sources: list[string]
```

## Confidence Rules

Confidence is evidence quality, not humanitarian severity.

High confidence:

- observed or best-track geometry;
- COD-AB available for selected countries;
- WorldPop loaded;
- infrastructure loaded or documented as unavailable;
- source estimates broadly agree.

Medium confidence:

- forecast geometry;
- COD-AB and WorldPop loaded;
- partial infrastructure;
- limited comparison sources.

Low confidence:

- forecast-only geometry;
- missing COD-AB or population raster;
- only coarse provider estimate;
- major source disagreement.

## Source Comparison

Where available, compare against:

- GDACS provider exposure;
- OCHA-DAP public harmonised JSON;
- WFP ADAM;
- CHD/IBTrACS historical exposure.

Store source-specific values side by side. Do not overwrite modelled exposure with external estimates.

## Map

The first map should show:

- selected countries;
- cyclone track or hazard geometry;
- admin units symbolized by exposed population or max wind band;
- source date and provisional/observed label.

## Acceptance

- JSON validates against schema.
- Admin CSV and JSON totals reconcile.
- Data gaps are explicit.
- Map is generated from structured outputs, not a separate manual script.
