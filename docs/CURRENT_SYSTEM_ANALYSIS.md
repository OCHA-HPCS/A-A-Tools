# A-A-Tools - Current System Analysis

> Last updated: 28 April 2026

## Purpose

This document captures the current working system after the Sinlaku and Maila emergency response cycles. It is intended to preserve technical lessons before restructuring the project for future disasters.

## Executive Summary

The project started as a Situation Analysis template repository, but it now works as an operational disaster-analysis toolkit. It supports event registration, source-document collection, boundary data, KoBo IDA analysis, severity scoring, satellite-damage triangulation, map generation, affected-population scenarios, Excel/GIS exports, and DOCX/PDF analytical reports.

The system works because it was built around urgent operational needs. The main technical debt is duplication and event-specific hardcoding around `sinlaku-fsm`, `maila-slb`, Chuuk, and Solomon Islands geography. The future goal should be extraction and consolidation, not a rewrite.

## Current Capabilities

| Capability | Current implementation | Main output |
|---|---|---|
| Event registry | `config/events.json` | Event metadata, source IDs, paths |
| Source documents | `scripts/download_sdr.py`, `data/SDR/`, `data/sdr/` | PDFs, markdown evidence, manifests |
| Boundaries | `scripts/download_boundaries.py`, `data/boundaries/` | ADM boundaries for maps and joins |
| Sinlaku IDA | `scripts/analyze_ida.py`, `scripts/ida/` | Analysis workbook, GIS export, severity CSV |
| Maila IDA | `scripts/analyze_ida_maila.py`, `scripts/ida_maila/` | Analysis workbook, province workbooks, GIS export |
| Severity scoring | `scripts/ida/severity.py`, `scripts/ida_maila/severity.py` | Phase 1-5 outputs and confidence |
| Data quality | `quality.py`, `dedup.py`, test scripts | Flags, duplicate exclusions, confidence notes |
| Satellite processing | `scripts/process_copernicus.py`, `scripts/ida/satellite.py` | CSV, GeoJSON, summary JSON, comparison sheets |
| Affected population | `scripts/affected_pop/` | Scenario workbook and methodology document |
| Mapping | `scripts/mapping/`, `generate_*_maps.py` | PNG maps |
| Reports | `scripts/report/`, `scripts/report_maila/` | DOCX/PDF reports and charts |
| LLM drafting | `docs/events/{slug}/llm-prompt.md`, `sa-template.md` | Situation Analysis drafts |
| Archiving | `scripts/archive_outputs.py` | Previous outputs moved to archive folders |

## Working Data Flow

```text
Register event
  -> collect source documents and boundaries
  -> ingest raw assessment, satellite, track, and severity data
  -> normalize geography and P-codes
  -> apply quality flags and deduplication
  -> compute severity, confidence, and affected-population scenarios
  -> generate Excel, GIS, maps, charts, reports, and SA drafts
  -> archive older generated products
```

## What Is Strong

- Event slugs connect `config`, `data`, `docs`, and `output`.
- The project preserves raw evidence and generated products.
- The Sinlaku IDA pipeline has mature quality, deduplication, severity, satellite comparison, and workbook logic.
- The Maila pipeline introduced dynamic KoBo header remapping, which is more robust than fixed column positions.
- The report modules separate analysis, charting, and DOCX export better than the first-generation scripts.
- Affected-population estimates are scenario-based instead of relying on a single brittle figure.
- Tests cover IDA, mapping, Copernicus, APIs, data accuracy, consistency, and reports.

## What Is Fragile

- Many modules hardcode `sinlaku-fsm`, `maila-slb`, `Chuuk`, or Solomon Islands details.
- Similar concepts exist in parallel: `ida` and `ida_maila`, `report` and `report_maila`, and multiple map generators.
- `data/SDR` and `data/sdr` both appear.
- `need-assessment` and `needs-assessment` both appear.
- Some files mix constants, styling, loading, business logic, and export logic.
- Diagnostic scripts are useful but not classified as production, one-off, deprecated, or test-only.
- The architecture is still cyclone-oriented, even though most concepts apply to other hazards.

## Current Technical Lessons

1. Stable event scaffolding saves time during emergencies.
2. Source traceability is as important as the final number.
3. Assessment forms drift, so header-based mapping is safer than fixed indexes.
4. P-code matching must be a core service, not a side detail.
5. Quality flags should expose uncertainty without blocking emergency outputs.
6. Deduplication needs multiple signals: GPS, date, reporter, village, admin unit, and numeric similarity.
7. Severity must be explainable through pillars, weights, thresholds, confidence, and source type.
8. Satellite data should triangulate field data, not silently replace it.
9. Affected-population outputs should use scenarios and explicit floors from direct observations.
10. Report generation should consume structured analysis objects, not recompute everything inside export code.
11. Emergency one-off scripts can contain valuable checks and should be inventoried before deletion.
12. Small naming inconsistencies become expensive under operational pressure.

## Restructuring Targets

| Target | Current issue | Direction |
|---|---|---|
| Event schema | Cyclone/event-specific | Add generic hazard, products, analysis units, form mappings |
| Assessment processing | Duplicated by event | Create shared assessment core plus form adapters |
| Severity policy | Partly duplicated | Centralize policy files by hazard/context |
| Geography | Event-specific matching | Create reusable geography/P-code service |
| Source documents | Two SDR paths | Standardize storage and add a source index |
| Products | Parallel report/workbook modules | Create shared product runners |
| Mapping | Shared utilities plus event scripts | Use map templates driven by event config |
| Tests | Script-oriented | Add contract tests for schemas and products |
| CLI | Many scripts | Add one command surface for event/product runs |

