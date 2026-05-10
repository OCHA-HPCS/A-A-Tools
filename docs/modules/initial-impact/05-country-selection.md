# II-05 Country Selection Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-05.01`, `II-05.02`.

Detect candidate impacted countries and let the operator select which countries enter detailed analysis.

## EPIC Reference

EPIC's pipeline:

- uses hazard geometry bbox to identify affected ISO3s;
- enriches events with ISO3 from point lookup;
- processes each affected ISO3.

A-A-Tools must add an operator selection gate so broad cyclone bboxes do not trigger unnecessary downloads.

## Command

```bash
python scripts/initial_impact/cli.py select-countries {slug} --iso3 FSM,GUM,MNP --admin-level ADM2
```

## Candidate Generation

Inputs:

- `hazard_geometry.json`;
- GDACS `gdacs_iso3` metadata;
- event country hints;
- ADM0 boundaries from local cache or lightweight public source.

Candidate reasons:

- `bbox_intersection`;
- `hazard_intersection`;
- `track_distance`;
- `gdacs_metadata`;
- `reliefweb_country`;
- `manual`.

## Output

```text
data/events/{slug}/impact/country_selection.json
```

Record:

```yaml
country_selection:
  event_slug: string
  generated_at: datetime
  candidates:
    - iso3: string
      country_name: string|null
      reason: list[string]
      selected_for_analysis: bool
      selected_by: auto|operator
      analysis_admin_level: ADM1|ADM2|ADM3
      download_cod_ab: bool
      download_cod_ps: bool
      download_worldpop: bool
      download_osm: bool
      notes: string|null
```

## Rules

1. Auto-detection proposes countries; it does not force detailed processing.
2. Operator selection controls expensive baseline downloads.
3. Country selection can be updated and downstream stages rerun.
4. Every unselected candidate should preserve the reason it was proposed.

## Acceptance

- Candidates are generated from hazard geometry.
- Manual `--iso3` selection updates the selected flags.
- Unselected countries do not trigger COD, WorldPop, or OSM downloads.
- Selection file is valid JSON and easy to edit by hand if needed.
