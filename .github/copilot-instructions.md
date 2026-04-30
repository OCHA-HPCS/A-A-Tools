# A-A-Tools - Copilot Instructions

## Project Overview

**A-A-Tools** (formerly "SA Templates") is a humanitarian disaster-analysis toolkit for tropical cyclone events in the Pacific. It produces Situation Analysis (SA) documents, IDA (Initial Damage Assessment) workbooks, severity scoring, mapping, and DOCX/PDF reports. Built around the April 2026 response to Typhoon Sinlaku (FSM) and Cyclone Maila (Solomon Islands).

## Active Events

| Event | Slug | Territory | Status |
|-------|------|-----------|--------|
| Typhoon Sinlaku (Cat 5) | `sinlaku-fsm` | FSM (Chuuk, Yap), Guam, CNMI | SA complete |
| Cyclone Maila (Cat 1) | `maila-slb` | Solomon Islands, PNG | SA complete |

## Key Concepts

- **Event slug** - `{cyclone}-{territory}` key used everywhere: `config/events.json`, `data/events/`, `docs/events/`, `output/`.
- **SA template** (`sa-template.md`) - The Situation Analysis document template for each event. Contains pre-filled severity data. This is NOT the project name; it is one of the project's outputs.
- **IDA** - IOM Initial Damage Assessment. KoBo Toolbox forms filled at community level.
- **Severity** - JIAF Phase 1-5 scoring per admin unit (municipality for FSM, ward for Solomon Islands).
- **GDACS/JTWC** - Storm track data sources.
- **SDR** - Situation Document Repository (ReliefWeb PDF downloads).

## IDA Pipelines

### Sinlaku/Chuuk IDA (`scripts/ida/`)
- Entry: `scripts/analyze_ida.py`
- Data: `data/events/sinlaku-fsm/needs-assessment/Kobo Data/` (FSM KoBo CSV)
- Geography: FSM -> State -> Municipality -> Village (ADM2 level, P-codes)
- Severity: computed per municipality, includes satellite triangulation (Copernicus EMS)
- Output: `IDA_Analysis_Sinlaku.xlsx`, `IDA_GIS_Export.xlsx`, severity CSVs
- Sheets: Dashboard, All Data, Detail, Coverage, Quality, Housing, WASH, Food, Displacement, Health, Crosstab, Severity, Satellite, GIS, Field Definitions, plus sectoral questionnaire sheets (Q1-Q11)

### Maila/Solomon IDA (`scripts/ida_maila/`)
- Entry: `scripts/analyze_ida_maila.py`
- Data: `data/events/maila-slb/need-assessment/Kobo Data/` (Solomon Islands KoBo CSV)
- Geography: Solomon Islands -> Province -> Constituency -> Ward -> Village
- Uses dynamic KoBo header remapping (more robust than fixed column indices)
- Output: `IDA-Analysis-Solomon.xlsx`, province-level workbooks (Choiseul, Western, Rennell-Bell), GIS export
- Sheets: Dashboard, All Data, Demographics, Shelter, WASH, Food, Health, Education, Protection, Infrastructure, Relief, Severity, Crosstab, Quality, Metadata, Field Definitions, GIS, Province Dashboard

## Report Pipelines

### Sinlaku Report (`scripts/report/`)
- Entry: `scripts/generate_report.py`
- Modules: `core.py`, `analysis_geographic.py`, `analysis_questionnaire.py`, `analysis_sectoral.py`, `charts.py`, `export_report.py`
- Output: `output/sinlaku-fsm/reports/IDA_Analysis_Report_{ts}.docx`

### Maila Report (`scripts/report_maila/`)
- Entry: `scripts/generate_report_maila.py`
- Modules: `core.py`, `analysis_geographic.py`, `analysis_sectoral.py`, `charts.py`, `export_report.py`
- Output: `output/maila-slb/reports/Maila_SLB_IDA_Analysis_Report_{ts}.docx`

## Other Key Modules

| Module/Script | Purpose |
|---|---|
| `scripts/affected_pop/` | Affected-population scenario estimates (Excel + DOCX) |
| `scripts/mapping/` | Shared map utilities: basemaps, boundaries, labels, legends |
| `scripts/process_copernicus.py` | Copernicus EMS satellite damage layer processing |
| `scripts/download_sdr.py` | ReliefWeb API v2 document downloader |
| `scripts/download_kobo.py` | KoBo download for Maila |
| `scripts/download_kobo_fsm.py` | KoBo download for FSM/Sinlaku |
| `scripts/generate_*_maps.py` | Event-specific map generators (track, severity choropleths) |
| `scripts/improve_report.py` | Post-process DOCX: clean artifacts, insert maps |

## Conventions

- `config/events.json` is the single source of truth for event metadata.
- Output filenames include CEST timestamps: `{name}_{DDMMYYYY}-{HH}h{MM}CEST.xlsx`
- `_` prefix scripts (`scripts/_*.py`) are diagnostic/one-off - not production.
- `archive/` is read-only - contains pre-standardization files.
- Two IDA folder spellings exist: `needs-assessment` (Sinlaku) and `need-assessment` (Maila).
- OCHA brand colours and JIAF severity scale are defined in `report/core.py` and `report_maila/core.py`.

## Technical Notes

- Python 3.x with openpyxl, geopandas, matplotlib, python-docx, requests.
- All scripts run from project root with `python scripts/<script>.py`.
- The `ida` and `ida_maila` packages use relative imports (`.core`).
- Severity uses 6 pillars: Housing, Displacement, WASH, Food Security, Health, Mortality.
- Solomon Islands adds: Services Access, Infrastructure, Protection, Education, Relief.

## What NOT to Change

- Do not rename `sa-template.md` files - they are the Situation Analysis templates, not project-name references.
- Do not modify pre-filled data tables in `sa-template.md` or `llm-prompt.md`.
- Do not add content to `archive/`.
- Do not break event-slug consistency across config/data/docs/output.

---

<!-- BEGIN PROJECTMEMORY -->
# Copilot Instructions - ProjectMemory

## Architecture Context
- Project: project
- Files: 172
- Drift score: 0.0 (GREEN)
- Circular dependencies: 0
- Layer violations: 0

## Scan Freshness
- State: fresh (just scanned)

## Engineering Rules
- Prefer preserving existing module boundaries.
- Before refactors, check dependency impact and avoid creating circular dependencies.
- If drift is yellow/red, prioritize architectural simplification over feature expansion.
- Keep schema and interface changes explicit and backward-compatible.

## Known Cycles
- None detected

## Unresolved Import Gaps
- scripts/affected_pop/export_docx.py: .core
- scripts/affected_pop/export_excel.py: .core
- scripts/ida/dedup.py: .core
- scripts/ida/satellite.py: .core
- scripts/ida/severity.py: .core
- scripts/ida/sheet_all_data.py: .core
- scripts/ida/sheet_coverage.py: .core
- scripts/ida/sheet_crosstab.py: .core
- scripts/ida/sheet_dashboard.py: .core
- scripts/ida/sheet_data_completeness.py: .core
- ...and 62 more

## Risky Contracts (high-centrality modules)
- scripts/test_housing_scenarios.py (centrality: 0.001)
- scripts/analyze_ida.py (centrality: 0.001)
- scripts/process_copernicus.py (centrality: 0.000)
- scripts/report/core.py (centrality: 0.000)
- scripts/report/export_report.py (centrality: 0.000)

Generated at: 2026-04-30T09:21:12.385Z
<!-- END PROJECTMEMORY -->
