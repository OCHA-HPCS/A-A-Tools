# Target Package Design Spec

> Last updated: 28 April 2026

## Purpose

This spec defines the desired future package boundaries after the current emergency response cycles. It should guide restructuring but should not force a disruptive rewrite.

## Proposed Package

```text
sa/
  core/
  events/
  sources/
  geography/
  assessments/
  severity/
  products/
  cli.py
```

## Package Responsibilities

| Package | Owns | Does not own |
|---|---|---|
| `sa.core` | Paths, config loading, logging, common IO, timestamps | Event-specific business logic |
| `sa.events` | Event schema, registry, scaffolding, validation | Source downloads or product generation |
| `sa.sources` | ReliefWeb, KoBo, GDACS, satellite, boundary acquisition | Analysis logic |
| `sa.geography` | Boundaries, P-codes, admin units, spatial joins | Workbook/report rendering |
| `sa.assessments` | Form mapping, record loading, quality, dedup, aggregation | Severity policy definitions |
| `sa.severity` | Policy loading, pillar scoring, confidence, merge | Raw source download |
| `sa.products` | Workbook, GIS, maps, reports, affected population, SA drafts | Source-specific API code |
| `sa.cli` | Command surface | Business logic beyond orchestration |

## CLI Contract

Target commands:

```bash
python -m sa validate event sinlaku-fsm
python -m sa scaffold event new-event-slug
python -m sa download sources sinlaku-fsm
python -m sa run assessment sinlaku-fsm iom_ida
python -m sa run product sinlaku-fsm workbook
python -m sa run product sinlaku-fsm gis_export
python -m sa run product sinlaku-fsm maps
python -m sa run product sinlaku-fsm affected_population
python -m sa run product sinlaku-fsm analytical_report
python -m sa run all sinlaku-fsm
```

## Migration Strategy

### Rule 1 - Preserve Current Entrypoints

Existing scripts should become wrappers:

```text
scripts/analyze_ida.py -> sa.cli run assessment sinlaku-fsm iom_ida
scripts/analyze_ida_maila.py -> sa.cli run assessment maila-slb iom_ida
scripts/generate_report.py -> sa.cli run product sinlaku-fsm analytical_report
scripts/generate_report_maila.py -> sa.cli run product maila-slb analytical_report
```

### Rule 2 - Extract Before Moving

For each module family:

1. Add tests around current behavior.
2. Extract pure functions or shared helpers.
3. Keep wrappers importing the new functions.
4. Compare outputs.
5. Only then move old modules or mark them legacy.

### Rule 3 - Config First

Do not generalize code with more conditionals. Move event-specific variation into:

- Event config.
- Form mapping.
- Severity policy.
- Product profile.
- Map profile.

### Rule 4 - One Product At A Time

Suggested order:

1. Config validation and paths.
2. Assessment form mapping.
3. Quality/dedup.
4. Severity policy.
5. GIS export.
6. Workbook product.
7. Affected-population product.
8. Mapping product.
9. Report product.
10. Source ingestion.

## Testing Strategy

Add top-level `tests/` with:

| Test type | Purpose |
|---|---|
| Schema tests | Validate event/form/severity/product configs |
| Contract tests | Verify canonical record, severity, GIS, report objects |
| Golden smoke tests | Ensure Sinlaku and Maila outputs still generate |
| Unit tests | Quality, dedup, severity scoring, P-code matching |
| Product tests | Workbook sheets, report sections, map files |
| Source tests | Mocked ReliefWeb/KoBo/GDACS/satellite ingestion |

## Documentation Strategy

Each module package should have:

- Purpose.
- Inputs.
- Outputs.
- Public functions/classes.
- Config files used.
- Failure modes.
- Test coverage.
- Migration status.

## Acceptance Criteria

- Existing operational scripts continue working.
- New package functions are covered by tests.
- New event setup is config-driven.
- No production module requires direct edits for a new assessment form.
- No product silently omits source and run metadata.

