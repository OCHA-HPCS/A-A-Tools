# A-A-Tools - Restructuring Roadmap

> Last updated: 28 April 2026

## Goal

Turn the current cyclone emergency toolkit into a reusable disaster-analysis platform while preserving the working Sinlaku and Maila pipelines.

The target system should support tropical cyclones, floods, earthquakes, volcanic eruptions, drought, landslides, epidemics, and conflict-related displacement.

Detailed module-by-module restructuring specs are maintained in `docs/modules/`:

- `docs/modules/assessment-pipelines.md`
- `docs/modules/severity-quality-dedup.md`
- `docs/modules/reporting-products.md`
- `docs/modules/mapping-geography.md`
- `docs/modules/source-ingestion.md`
- `docs/modules/affected-population.md`
- `docs/modules/configuration-data-contracts.md`
- `docs/modules/target-package-design.md`

## Principles

1. Keep emergency speed.
2. Move event-specific knowledge into configuration.
3. Make pipelines composable.
4. Preserve source traceability.
5. Treat confidence and quality flags as product features.
6. Avoid a full rewrite.

## Proposed Package Shape

```text
sa/
  core/
    config.py
    paths.py
    registry.py
    io.py
  events/
    schema.py
    loader.py
    scaffolder.py
  sources/
    reliefweb.py
    gdacs.py
    kobo.py
    satellite.py
    documents.py
  geography/
    boundaries.py
    pcodes.py
    joins.py
  assessments/
    forms/
    loader.py
    mapper.py
    quality.py
    dedup.py
    aggregate.py
  severity/
    policies/
    scoring.py
    confidence.py
    merge.py
  products/
    workbook.py
    gis_export.py
    affected_population.py
    maps.py
    analytical_report.py
    situation_analysis.py
  cli.py
```

## Target Event Schema

```yaml
slug: sinlaku-fsm
name: Typhoon Sinlaku
hazard_type: tropical_cyclone
glide: TC-2026-000050-FSM
date_start: 2026-04-09
date_end: 2026-04-17
primary_country: FSM
affected_countries: [FSM, GUM, MNP]

external_ids:
  reliefweb_disaster_id: tc-2026-000050-fsm
  gdacs_event_id: 1001270
  gdacs_episode_id: 16

analysis_units:
  - name: chuuk_municipality
    admin_level: ADM2
    boundary: data/boundaries/fsm/adm2/fsm_admbnda_adm2.shp
    pcode_field: ADM2_PCODE
    name_field: ADM2NAME

assessments:
  - name: iom_ida
    form_mapping: config/forms/sinlaku_ida.yaml
    raw_dir: data/events/sinlaku-fsm/needs-assessment
    analysis_unit: chuuk_municipality

severity:
  policy: config/severity/tropical_cyclone_ida.yaml
  baseline: data/events/sinlaku-fsm/severity/chuuk_severity.csv

products:
  workbook: true
  gis_export: true
  affected_population: true
  maps: true
  analytical_report: true
  situation_analysis: true
```

## Target Form Mapping Spec

```yaml
name: iom_ida_maila
format: csv
delimiter: ";"
filters:
  - field: affected
    op: equals
    value: "Yes"

fields:
  province:
    header_contains: "Q3.1"
    canonical: geography.adm1_name
  ward:
    header_contains: "Q3.3"
    canonical: geography.adm3_name
  total_population:
    header_contains: "Q6"
    canonical: demographics.population_total
  destroyed_houses:
    header_contains: "Completely Destroyed"
    canonical: shelter.houses_destroyed
```

## Migration Phases

### Phase 0 - Stabilize Current Response

- Do not rename active data folders while products are being delivered.
- Keep current Sinlaku and Maila commands working.
- Record manual assumptions in event docs.
- Archive generated outputs.

### Phase 1 - Inventory And Documentation

- Document every production pipeline and command.
- Classify scripts as production, diagnostic, test, deprecated, or one-off.
- Document current data contracts for IDA, severity, GIS exports, affected population, and reports.
- Record known path inconsistencies before changing them.

### Phase 2 - Normalize Config And Paths

- Add schema validation for `config/events.json`.
- Standardize future events on `needs-assessment`.
- Standardize future source repositories on one SDR path.
- Move hardcoded event paths into config lookups.
- Add shared path helpers.

### Phase 3 - Extract Shared Assessment Core

- Extract common helpers from `scripts/ida/` and `scripts/ida_maila/`.
- Create form mapping loaders.
- Generalize quality flags and deduplication.
- Keep Sinlaku and Maila as adapters until outputs match.

### Phase 4 - Centralize Severity Policy

- Move pillar weights and thresholds into policy files.
- Support hazard-specific policy templates.
- Separate baseline, assessment-derived, satellite-derived, and merged severity.
- Show policy name/version in workbooks and reports.

### Phase 5 - Generalize Products

- Create product runners for workbook, GIS export, maps, affected population, analytical report, and situation analysis.
- Replace report-generator duplication with shared report components and adapters.
- Standardize chart output folders and metadata.

### Phase 6 - Add CLI

Target commands:

```bash
python -m sa validate event sinlaku-fsm
python -m sa scaffold event new-event-slug
python -m sa download sources sinlaku-fsm
python -m sa run assessment sinlaku-fsm iom_ida
python -m sa run product sinlaku-fsm workbook
python -m sa run product sinlaku-fsm analytical_report
python -m sa run all sinlaku-fsm
```

## Disaster-Type Adaptation

| Disaster type | Reuse | Add or adjust |
|---|---|---|
| Tropical cyclone | Current GDACS/JTWC, IDA, maps, reports | More generic wind/rain/flood exposure |
| Flood | Assessments, P-codes, reports, maps | Flood extent and depth indicators |
| Earthquake | Assessments, reports, source repository | USGS/shakemap and building damage classes |
| Volcano | Assessments, reports, maps | Ashfall, lahar, exclusion-zone layers |
| Drought | Source repository, severity, reports | Slow-onset time series and food-security indicators |
| Epidemic | Source repository, severity, reports | Case/death time series and health capacity |
| Conflict displacement | Assessments, P-codes, protection, reports | Movement, security, and access constraints |

## Definition Of Done

The restructure is complete when:

- A non-cyclone event can be scaffolded from config.
- An assessment form can be mapped without Python code edits.
- Severity policy is selected by event or hazard.
- Workbooks, GIS exports, maps, affected-population scenarios, and reports run through a common command surface.
- Sinlaku and Maila remain reproducible through compatibility wrappers.
- Documentation explains data sources, assumptions, commands, and outputs.
