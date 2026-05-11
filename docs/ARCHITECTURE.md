# A-A-Tools — Architecture

> Last updated: 11 May 2026

## Overview

A-A-Tools is a humanitarian Situation Analysis toolkit organized as **three projects** in a shared repository:

| Project | Purpose | Status |
|---------|---------|--------|
| **Initial Impact** | Automated initial impact estimation for any TC event | Active development |
| **Sinlaku** | IDA analysis, mapping, reports for Typhoon Sinlaku (FSM) | SA complete |
| **Maila** | IDA analysis, mapping, reports for Cyclone Maila (SLB) | SA complete |

The projects share common infrastructure (data downloaders, mapping, validation, database) but have separate analysis pipelines, test suites, and documentation.

### Key Documents

- [`docs/WORKFLOWS.md`](WORKFLOWS.md) — Operator handbook (start here for new team members)
- [`docs/CREDENTIALS.md`](CREDENTIALS.md) — API credentials and setup
- [`docs/SPECS.md`](SPECS.md) — File conventions, naming, workflow specs
- [`docs/SCRIPT_INVENTORY.md`](SCRIPT_INVENTORY.md) — Classification of every script
- [`docs/MODULE_MAP.md`](MODULE_MAP.md) — Module/file map
- [`docs/CURRENT_SYSTEM_ANALYSIS.md`](CURRENT_SYSTEM_ANALYSIS.md) — Post-emergency technical analysis
- [`docs/RESTRUCTURING_ROADMAP.md`](RESTRUCTURING_ROADMAP.md) — Future refactoring plan

---

## Project Separation

### 1. Initial Impact

Automated initial impact estimation for tropical cyclone events worldwide. Discovers events from GDACS, overlays hazard geometry with admin boundaries, produces population/infrastructure exposure estimates with confidence scoring.

```
scripts/initial_impact/         # Core module (providers, stages, schemas, CLI)
tests/test_initial_impact.py    # Unit tests (providers, CLI, schemas)
tests/test_hardening_*.py       # Hardening tests (geography, edge cases, workflow)
tests/test_validation.py        # Validation framework tests
tests/fixtures/initial_impact/  # Test fixtures (GDACS, HDX, ReliefWeb samples)
docs/INITIAL_IMPACT_ROADMAP.md  # Build roadmap
docs/INITIAL_IMPACT_PROGRESS.md # Progress tracker
docs/modules/initial-impact/    # 12 detailed specs (00–11)
```

**Data flow:**
```
GDACS/ReliefWeb → Event Discovery → Country Detection → Baseline Overlay
  → Population Exposure → Building/Infra → Impact Products + Confidence
```

### 2. Sinlaku (sinlaku-fsm)

IDA damage analysis for Typhoon Sinlaku, GLIDE `TC-2026-000050-FSM`. Covers FSM (Chuuk, Yap, Pohnpei, Kosrae), Guam, CNMI.

```
scripts/ida/                    # IDA analysis module (25+ sheet generators)
scripts/report/                 # DOCX/PDF report generation
scripts/affected_pop/           # Affected-population scenarios
scripts/mapping/                # FSM map generation
scripts/analyze_ida.py          # Entry point
scripts/generate_sinlaku_*.py   # Map generators
scripts/generate_chuuk_*.py     # Chuuk map generators
scripts/generate_report.py      # Report generator
scripts/diagnostics/sinlaku/    # 44 diagnostic scripts
tests/test_analyze_ida.py       # IDA analysis tests
tests/test_ida_module.py        # IDA unit tests
tests/test_report_sinlaku.py    # Report tests
tests/test_gps_bounds.py        # GPS coordinate validation
data/events/sinlaku-fsm/        # Event data (track, severity, IDA, satellite)
data/boundaries/fsm/            # FSM admin boundaries
data/SDR/sinlaku-fsm/           # Situation documents
output/sinlaku-fsm/             # Generated maps, reports, text
docs/events/sinlaku-fsm/        # SA templates, LLM prompts
```

### 3. Maila (maila-slb)

IDA damage analysis for Cyclone Maila, GLIDE `TC-2026-000051-SLB`. Covers PNG and Solomon Islands.

```
scripts/ida_maila/              # IDA analysis module (21+ sheet generators)
scripts/report_maila/           # DOCX/PDF report generation
scripts/affected_pop_maila/     # Affected-population scenarios
scripts/mapping_slb/            # SLB map generation
scripts/analyze_ida_maila.py    # Entry point
scripts/generate_maila_*.py     # Map generators
scripts/generate_report_maila.py # Report generator
scripts/diagnostics/maila/      # 7 diagnostic scripts
tests/test_ida_maila.py         # IDA analysis tests
tests/test_ida_maila_consistency.py # Consistency checks
tests/test_report_accuracy.py   # Report accuracy tests
tests/test_data_accuracy.py     # Data accuracy tests
data/events/maila-slb/          # Event data
data/boundaries/slb/            # SLB admin boundaries
data/SDR/maila-slb/             # Situation documents
output/maila-slb/               # Generated outputs
docs/events/maila-slb/          # SA templates, LLM prompts
```

### Shared Infrastructure

```
scripts/validation/             # Validation framework (boundaries, population, GDACS)
scripts/download_sdr.py         # ReliefWeb document downloader
scripts/download_boundaries.py  # HDX/geoBoundaries boundary fetcher
scripts/download_kobo*.py       # KoBo export downloaders
scripts/init_db.py              # SQLite database builder
scripts/export_excel.py         # Formatted Excel export
scripts/export_docx.py          # DOCX export
scripts/improve_report.py       # DOCX post-processor
scripts/process_copernicus.py   # Copernicus EMS processor
scripts/update_severity_from_sdr.py # Severity enrichment
scripts/diagnostics/shared/     # 8 generic diagnostic utilities
config/events.json              # Central event registry
db/sa_events.db                 # SQLite database
tests/conftest.py               # Shared pytest configuration
tests/test_mapping.py           # Mapping framework tests
tests/test_copernicus.py        # Copernicus tests
```

---

## Canonical Folder Structure

```
A-A-Tools/
├── config/
│   ├── events.json                  # Central event registry (single source of truth)
│   ├── ida_severity_policy.json     # IDA severity and dedup policy
│   └── post_kobo_corrections.json   # KoBo post-collection corrections
│
├── data/
│   ├── boundaries/{territory}/      # Admin boundary files (GeoJSON, shapefile)
│   │   ├── fsm/                     #   FSM: ADM0-2 (Sinlaku)
│   │   ├── slb/                     #   Solomon Islands: ADM0-1 (Maila)
│   │   └── png/                     #   Papua New Guinea: ADM0-3
│   ├── events/{event-slug}/         # Per-event structured data
│   │   ├── track/                   #   Storm track CSV + XLSX
│   │   ├── severity/                #   Municipality/province severity
│   │   ├── needs-assessment/        #   IDA/KoBo data
│   │   └── sat-imagery/             #   Satellite imagery
│   ├── baseline/                    # FSM baseline data (infrastructure, fuel, distances)
│   ├── SDR/{event-slug}/            # Situation Document Repository
│   └── validation/                  # Validation cache (WorldPop, boundaries)
│
├── db/
│   └── sa_events.db                 # SQLite database (tracks, severity, SDR metadata)
│
├── docs/
│   ├── ARCHITECTURE.md              # This file
│   ├── WORKFLOWS.md                 # Operator handbook
│   ├── SPECS.md                     # File conventions
│   ├── CREDENTIALS.md               # API credentials reference
│   ├── INITIAL_IMPACT_ROADMAP.md    # Initial Impact build roadmap
│   ├── INITIAL_IMPACT_PROGRESS.md   # Initial Impact progress tracker
│   ├── SCRIPT_INVENTORY.md          # Script classification
│   ├── MODULE_MAP.md                # Module/file map
│   ├── events/{event-slug}/         # LLM prompts + SA templates per event
│   ├── modules/                     # Module-by-module specs
│   │   └── initial-impact/          #   12 Initial Impact specs (00–11)
│   ├── mapping/                     # Mapping methodology
│   └── research/                    # Technical research
│
├── output/{event-slug}/             # Generated outputs per event
│   ├── maps/                        #   PNG map images
│   ├── reports/                     #   Final DOCX + PDF
│   ├── text/                        #   Raw LLM output
│   └── archive/                     #   Earlier draft versions
│
├── scripts/
│   ├── initial_impact/              # Project 1: Initial Impact module
│   ├── ida/                         # Project 2: Sinlaku IDA module
│   ├── report/                      # Project 2: Sinlaku report module
│   ├── affected_pop/                # Project 2: Sinlaku affected-pop module
│   ├── mapping/                     # Project 2: FSM mapping (shared base)
│   ├── ida_maila/                   # Project 3: Maila IDA module
│   ├── report_maila/                # Project 3: Maila report module
│   ├── affected_pop_maila/          # Project 3: Maila affected-pop module
│   ├── mapping_slb/                 # Project 3: SLB mapping
│   ├── validation/                  # Shared: Validation framework
│   ├── diagnostics/                 # One-off diagnostic scripts
│   │   ├── sinlaku/                 #   44 FSM-specific
│   │   ├── maila/                   #    7 SLB-specific
│   │   └── shared/                  #    8 generic utilities
│   ├── analyze_ida.py               # Sinlaku IDA entry point
│   ├── analyze_ida_maila.py         # Maila IDA entry point
│   ├── generate_*.py                # Map/report generators
│   ├── download_*.py                # Data downloaders
│   └── init_db.py                   # Database builder
│
├── tests/
│   ├── conftest.py                  # Shared pytest configuration
│   ├── test_initial_impact.py       # Initial Impact tests
│   ├── test_hardening_*.py          # Hardening round tests
│   ├── test_analyze_ida.py          # Sinlaku IDA tests
│   ├── test_ida_maila.py            # Maila IDA tests
│   ├── test_report_sinlaku.py       # Sinlaku report tests
│   └── fixtures/                    # Test fixture data
│
├── archive/                         # Deprecated pre-standardization files (read-only)
├── external_research/               # Reference implementations (EPIC Rust codebase)
├── .env                             # API credentials (not committed)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Data Flow

### Event Tool Pipeline (Sinlaku / Maila)

```
                    ┌────────────────┐
                    │ config/        │
                    │ events.json    │  ← Single source of truth for event metadata
                    └──────┬─────────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐
  │ download_   │  │ download_    │  │ init_db.py   │
  │ sdr.py      │  │ boundaries.py│  │              │
  └──────┬──────┘  └──────┬───────┘  └──────┬───────┘
         ▼                ▼                  ▼
  data/SDR/{slug}   data/boundaries/   db/sa_events.db
         │                │                  │
         │    ┌───────────┴──────────┐       │
         │    ▼                      ▼       │
         │  analyze_ida*.py   generate_*_maps.py
         │    │                      │       │
         │    ▼                      ▼       │
         │  IDA_Analysis.xlsx  output/{slug}/maps/
         │                                   │
         ▼                                   ▼
  ┌──────────────┐                  ┌──────────────────┐
  │ LLM / API    │ ◄─────────────  │ docs/events/      │
  │              │   prompt +       │ {slug}/           │
  │              │   template       │  llm-prompt.md    │
  └──────┬───────┘                  └──────────────────┘
         ▼
  output/{slug}/text/
         │
         ▼
  improve_report.py  →  output/{slug}/reports/
```

### Initial Impact Pipeline

```
  GDACS API ──→ EventFinder ──→ Candidate Registry
                                      │
                  ┌───────────────────┼──────────────┐
                  ▼                   ▼              ▼
           Country Detect     Hazard Geometry   Baseline Data
                  │                   │              │
                  └───────────────────┼──────────────┘
                                      ▼
                              Admin-Hazard Overlay
                                      │
                         ┌────────────┼────────────┐
                         ▼            ▼            ▼
                    Population   Buildings   Infrastructure
                         │            │            │
                         └────────────┼────────────┘
                                      ▼
                          Impact Products + Confidence
                                      │
                                      ▼
                            data/events/{slug}/impact.json
```

---

## Naming Conventions

### Event Slugs

All per-event paths use a **`{cyclone-name}-{primary-territory}`** slug, lowercase, hyphenated:

| Event | Slug | Primary Territory |
|---|---|---|
| Typhoon Sinlaku | `sinlaku-fsm` | Federated States of Micronesia |
| Cyclone Maila | `maila-slb` | Solomon Islands |

### Script Classification

| Prefix/Location | Type | Example |
|---|---|---|
| `scripts/*.py` | Production scripts | `analyze_ida.py`, `generate_report.py` |
| `scripts/{module}/` | Production modules | `scripts/ida/core.py` |
| `scripts/diagnostics/{project}/` | One-off diagnostics | `diagnostics/sinlaku/_spot_check.py` |

### Sub-Analyses

When an event has sub-analyses (e.g., Chuuk State detail for Sinlaku):

```
docs/events/sinlaku-fsm/
├── llm-prompt.md          # Regional (CNMI + Guam + FSM)
├── sa-template.md
└── chuuk/                 # Sub-analysis
    ├── llm-prompt.md
    └── sa-template.md
```

---

## Key Principles

1. **Three-project separation** — Initial Impact, Sinlaku, and Maila are distinct projects sharing infrastructure. Each has its own module, tests, data, and documentation.

2. **Event-slug consistency** — Every path uses the same `{event-slug}` key from `events.json`.

3. **`events.json` is the registry** — All event metadata lives here.

4. **Diagnostics are archived** — One-off analysis scripts are organized under `scripts/diagnostics/{project}/` and are not production code.

5. **Output separation** — Raw text → `text/`, final reports → `reports/`, maps → `maps/`, old drafts → `archive/`.

6. **No duplicate structures** — One canonical path per artifact. Pre-standardization files live in `archive/` (read-only).

---

## Archived (Deprecated) Structure

The `archive/` folder preserves files created before the naming convention was standardized:

| Archived Path | Canonical Replacement |
|---|---|
| `archive/docs/cyclone-maila/` | `docs/events/maila-slb/` |
| `archive/docs/cyclone-sinlaku/` | `docs/events/sinlaku-fsm/` |
| `archive/docs/cyclone-sinlaku-Chuuk/` | `docs/events/sinlaku-fsm/chuuk/` |
| `archive/output/output-maila/` | `output/maila-slb/` |
| `archive/output/output-sinlaku/` | `output/sinlaku-fsm/` |
| `archive/data/needs-assessment/` | `data/events/sinlaku-fsm/needs-assessment/` |
| `archive/data/boundaries/*/` | `data/boundaries/{territory}/` |

---

## External Data Sources

| Source | API/Method | Data | Storage |
|---|---|---|---|
| GDACS | Content API | Storm tracks, alerts, GeoJSON | `data/events/{slug}/track/` |
| JTWC | Via GDACS | Best-track (1-min winds, radii) | `data/events/{slug}/track/` |
| ReliefWeb | V2 REST API | SitReps, maps, PDFs | `data/SDR/{slug}/` |
| HDX | Direct download | COD-AB shapefiles | `data/boundaries/{territory}/` |
| geoBoundaries | REST API | Guam/CNMI GeoJSON | `data/boundaries/{territory}/` |
| IOM KoBo | Manual CSV export | IDA damage assessments | `data/events/{slug}/needs-assessment/` |

---

## Technology Stack

- **Python 3.13+** — All scripts
- **GeoPandas + Matplotlib** — Map generation
- **python-docx** — Report formatting
- **SQLite** — Queryable event database
- **Requests** — API access (ReliefWeb, GDACS, geoBoundaries)

Module families:
- `scripts/ida/` and `scripts/ida_maila/` — Assessment pipelines
- `scripts/report/` and `scripts/report_maila/` — Analytical reporting
- `scripts/affected_pop/` and `scripts/affected_pop_maila/` — Affected-population scenarios
- `scripts/mapping/` and `scripts/mapping_slb/` — Map generation
- `scripts/validation/` — Data validation framework
- `scripts/initial_impact/` — Automated initial impact estimation

---

## Dynamic Event Target

The future architecture target is documented in [`docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`](DYNAMIC_EVENT_SYSTEM_SPEC.md). The Initial Impact module (`scripts/initial_impact/`) is the first implementation toward this target, providing automated event discovery, hazard geometry processing, and confidence-scored impact estimates.

Future system responsibilities:
- `event_discovery`: Find and merge candidate events from GDACS, ADAM, IBTrACS
- `source_ingestion`: Download/index sources from multiple providers
- `initial_impact`: Fast confidence-scored impact estimate before field assessments
- `assessment`, `severity`, `affected_population`, `mapping`: Consume structured inputs and emit products
