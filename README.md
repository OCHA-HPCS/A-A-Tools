# A-A-Tools — Situation Analysis Toolkit

Assessment data processing, severity analysis, mapping and report visualisation tools for humanitarian Situation Analysis products.

This repository contains **three projects** sharing a common infrastructure:

| # | Project | Territory | Event | Status |
|---|---------|-----------|-------|--------|
| 1 | **[Initial Impact](#1-initial-impact)** | Global (any TC) | — | Active development |
| 2 | **[Sinlaku](#2-typhoon-sinlaku--fsm)** | FSM, Guam, CNMI | TC-2026-000050-FSM | SA complete (VF) |
| 3 | **[Maila](#3-cyclone-maila--solomon-islands)** | PNG, Solomon Is. | TC-2026-000051-SLB | SA complete (VF) |

> **New here?** Start with the [Workflow Guide](docs/WORKFLOWS.md) for operational instructions, or read the [Architecture](docs/ARCHITECTURE.md) for technical context.

---

## Repository Structure

```
A-A-Tools/
├── scripts/
│   ├── initial_impact/              # Project 1 — Initial Impact system
│   ├── ida/                         # Project 2 — Sinlaku IDA analysis
│   ├── report/                      # Project 2 — Sinlaku report generation
│   ├── affected_pop/                # Project 2 — Sinlaku affected-population
│   ├── mapping/                     # Project 2 — Shared mapping (FSM)
│   ├── ida_maila/                   # Project 3 — Maila IDA analysis
│   ├── report_maila/                # Project 3 — Maila report generation
│   ├── affected_pop_maila/          # Project 3 — Maila affected-population
│   ├── mapping_slb/                 # Project 3 — SLB mapping
│   ├── validation/                  # Shared — validation framework
│   ├── diagnostics/                 # One-off diagnostic scripts
│   │   ├── sinlaku/                 #   44 FSM-specific diagnostics
│   │   ├── maila/                   #    7 SLB-specific diagnostics
│   │   └── shared/                  #    8 generic utilities
│   ├── analyze_ida.py               # Sinlaku IDA entry point
│   ├── analyze_ida_maila.py         # Maila IDA entry point
│   ├── generate_*.py                # Map/report generators (per event)
│   ├── download_*.py                # Data downloaders (shared)
│   └── init_db.py                   # SQLite database builder
├── tests/
│   ├── test_initial_impact.py       # Initial Impact tests
│   ├── test_hardening_*.py          # Initial Impact hardening tests
│   ├── test_validation.py           # Validation framework tests
│   ├── test_analyze_ida.py          # Sinlaku IDA tests
│   ├── test_ida_module.py           # Sinlaku IDA unit tests
│   ├── test_ida_maila.py            # Maila IDA tests
│   ├── test_report_sinlaku.py       # Sinlaku report tests
│   ├── test_report_accuracy.py      # Maila report tests
│   └── fixtures/                    # Test fixture data
├── config/
│   └── events.json                  # Central event registry
├── data/
│   ├── boundaries/{territory}/      # Admin boundaries (FSM, SLB, PNG)
│   ├── events/{event-slug}/         # Per-event structured data
│   ├── baseline/                    # Baseline reference data
│   ├── SDR/{event-slug}/            # Situation Document Repository
│   └── validation/                  # Validation cache
├── db/
│   └── sa_events.db                 # SQLite database
├── output/{event-slug}/             # Generated outputs per event
├── docs/                            # Documentation (see below)
├── archive/                         # Deprecated pre-standardization files
└── external_research/               # Reference implementations (EPIC)
```

---

## 1. Initial Impact

**Automated initial impact estimation for tropical cyclone events worldwide.**

The Initial Impact system discovers new TC events from GDACS, overlays hazard geometry with administrative boundaries, and produces population/infrastructure exposure estimates with confidence scoring.

### Architecture

```
Event Discovery (GDACS/ReliefWeb) → Country Detection → Baseline Overlay
  → Population Exposure → Building/Infra Exposure → Impact Products + Confidence
```

### Key Files

| Component | Location |
|-----------|----------|
| Module | [`scripts/initial_impact/`](scripts/initial_impact/) |
| CLI | `py -m scripts.initial_impact list-stages` |
| Tests | [`tests/test_initial_impact.py`](tests/test_initial_impact.py), [`tests/test_hardening_hr3_hr5_hr6.py`](tests/test_hardening_hr3_hr5_hr6.py) |
| Fixtures | [`tests/fixtures/initial_impact/`](tests/fixtures/initial_impact/) |
| Roadmap | [`docs/INITIAL_IMPACT_ROADMAP.md`](docs/INITIAL_IMPACT_ROADMAP.md) |
| Specs | [`docs/modules/initial-impact/`](docs/modules/initial-impact/) |
| Progress | [`docs/INITIAL_IMPACT_PROGRESS.md`](docs/INITIAL_IMPACT_PROGRESS.md) |

### Quick Start

```bash
# List available stages
py -m scripts.initial_impact list-stages

# Run a specific stage
py -m scripts.initial_impact run-stage <event-slug> <stage-name>

# Check status
py -m scripts.initial_impact status <event-slug>
```

---

## 2. Typhoon Sinlaku — FSM

**IDA damage analysis, mapping, and SA report generation for Typhoon Sinlaku (GLIDE TC-2026-000050-FSM).**

Covers Federated States of Micronesia (Chuuk, Yap, Pohnpei, Kosrae), Guam, and CNMI. Includes KoBo IDA analysis with 25+ Excel sheets, severity scoring, satellite triangulation, affected-population scenarios, regional and municipality-level maps, and DOCX/PDF reports.

### Key Files

| Component | Location |
|-----------|----------|
| IDA module | [`scripts/ida/`](scripts/ida/) |
| Report module | [`scripts/report/`](scripts/report/) |
| Affected pop | [`scripts/affected_pop/`](scripts/affected_pop/) |
| Mapping | [`scripts/mapping/`](scripts/mapping/) |
| Entry point | `py scripts/analyze_ida.py` |
| Report gen | `py scripts/generate_report.py` |
| Map gen | `py scripts/generate_sinlaku_maps.py`, `py scripts/generate_chuuk_maps.py` |
| Diagnostics | [`scripts/diagnostics/sinlaku/`](scripts/diagnostics/sinlaku/) (44 scripts) |
| Tests | [`tests/test_analyze_ida.py`](tests/test_analyze_ida.py), [`tests/test_ida_module.py`](tests/test_ida_module.py), [`tests/test_report_sinlaku.py`](tests/test_report_sinlaku.py) |
| Data | `data/events/sinlaku-fsm/`, `data/boundaries/fsm/`, `data/SDR/sinlaku-fsm/` |
| Output | `output/sinlaku-fsm/` |
| Docs | [`docs/events/sinlaku-fsm/`](docs/events/sinlaku-fsm/) |

### Quick Start

```bash
# Run full IDA analysis
py scripts/analyze_ida.py

# Generate maps
py scripts/generate_sinlaku_track_map.py
py scripts/generate_chuuk_maps.py
py scripts/generate_sinlaku_maps.py

# Generate report
py scripts/generate_report.py
```

---

## 3. Cyclone Maila — Solomon Islands

**IDA damage analysis, mapping, and SA report generation for Cyclone Maila (GLIDE TC-2026-000051-SLB).**

Covers Papua New Guinea and Solomon Islands (Choiseul, Western, Isabel, Guadalcanal, Malaita). Includes province-level IDA analysis, severity scoring, population scenarios, and DOCX/PDF reports.

### Key Files

| Component | Location |
|-----------|----------|
| IDA module | [`scripts/ida_maila/`](scripts/ida_maila/) |
| Report module | [`scripts/report_maila/`](scripts/report_maila/) |
| Affected pop | [`scripts/affected_pop_maila/`](scripts/affected_pop_maila/) |
| Mapping | [`scripts/mapping_slb/`](scripts/mapping_slb/) |
| Entry point | `py scripts/analyze_ida_maila.py` |
| Report gen | `py scripts/generate_report_maila.py` |
| Map gen | `py scripts/generate_maila_maps.py` |
| Diagnostics | [`scripts/diagnostics/maila/`](scripts/diagnostics/maila/) (7 scripts) |
| Tests | [`tests/test_ida_maila.py`](tests/test_ida_maila.py), [`tests/test_ida_maila_consistency.py`](tests/test_ida_maila_consistency.py), [`tests/test_report_accuracy.py`](tests/test_report_accuracy.py) |
| Data | `data/events/maila-slb/`, `data/boundaries/slb/`, `data/SDR/maila-slb/` |
| Output | `output/maila-slb/` |
| Docs | [`docs/events/maila-slb/`](docs/events/maila-slb/) |

### Quick Start

```bash
# Run full IDA analysis
py scripts/analyze_ida_maila.py

# Generate maps
py scripts/generate_maila_track_map.py
py scripts/generate_maila_maps.py

# Generate report
py scripts/generate_report_maila.py
```

---

## Shared Infrastructure

### Data Downloaders

```bash
py scripts/download_sdr.py                    # Download ReliefWeb reports (all events)
py scripts/download_sdr.py sinlaku-fsm        # Single event
py scripts/download_boundaries.py             # Fetch admin boundaries
py scripts/download_kobo_fsm.py               # KoBo export (FSM)
py scripts/download_kobo.py                   # KoBo export (Maila)
```

### Database

```bash
py scripts/init_db.py                         # Build/rebuild SQLite database
py scripts/init_db.py --info                  # Show summary
```

### Validation Framework

```bash
py -m scripts.validation                      # Run all validation checks
```

See [`scripts/validation/`](scripts/validation/) for boundary, population, exposure, precipitation, and GDACS validators.

---

## Data Sources

| Source | Type | API | Notes |
|--------|------|-----|-------|
| **GDACS** | Storm tracks, alerts | Content API | Event 1001270 (Sinlaku), 1001268 (Maila) |
| **JTWC** | Best-track data | Via GDACS | 1-min sustained wind, wind radii |
| **ReliefWeb** | SitReps, maps, reports | V2 REST API | Filtered by disaster name |
| **HDX** | Admin boundaries (COD-AB) | Direct download | FSM, PNG, SLB shapefiles |
| **geoBoundaries** | Admin boundaries | REST API | Guam, CNMI GeoJSON |
| **IOM KoBo** | Damage assessment | Manual export | IDA CSV with 112 records |

## Configuration

- **`.env`** — API credentials (not committed — see [`docs/CREDENTIALS.md`](docs/CREDENTIALS.md))
- **`config/events.json`** — Central event registry (GLIDE, GDACS, ReliefWeb IDs)
- **`config/ida_severity_policy.json`** — IDA severity and deduplication policy
- **`db/sa_events.db`** — SQLite database (rebuilt from source data via `init_db.py`)

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

## Documentation

| Document | Purpose |
|----------|---------|
| [`docs/WORKFLOWS.md`](docs/WORKFLOWS.md) | Operator guide — start here |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System architecture and project separation |
| [`docs/SPECS.md`](docs/SPECS.md) | File naming, event schema, data contracts |
| [`docs/SCRIPT_INVENTORY.md`](docs/SCRIPT_INVENTORY.md) | Classification of every script |
| [`docs/INITIAL_IMPACT_ROADMAP.md`](docs/INITIAL_IMPACT_ROADMAP.md) | Initial Impact build roadmap |
| [`docs/modules/initial-impact/`](docs/modules/initial-impact/) | Initial Impact technical specs |
| [`docs/CURRENT_SYSTEM_ANALYSIS.md`](docs/CURRENT_SYSTEM_ANALYSIS.md) | Post-emergency technical analysis |
| [`docs/RESTRUCTURING_ROADMAP.md`](docs/RESTRUCTURING_ROADMAP.md) | Future refactoring plan |
| [`docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`](docs/DYNAMIC_EVENT_SYSTEM_SPEC.md) | Dynamic event system spec |
| [`docs/modules/`](docs/modules/) | Module-by-module restructuring specs |

## Naming Conventions

- **Event slugs**: `{storm-name}-{primary-territory}` lowercase (e.g. `sinlaku-fsm`, `maila-slb`)
- **GLIDE codes**: `TC-YYYY-NNNNNN-ISO3` (e.g. `TC-2026-000050-FSM`)
- **Boundaries**: `data/boundaries/{iso3-lower}/` organized by territory
- **Scripts**: Production scripts have no prefix; diagnostic scripts prefixed with `_` in `scripts/diagnostics/`
- **Output**: Organized by event slug with `maps/`, `reports/`, `text/`, `archive/` subdirs

## Tests

```bash
# Run all tests
py -m pytest tests/ -q

# Initial Impact tests only
py -m pytest tests/test_initial_impact.py tests/test_validation.py tests/test_hardening_hr3_hr5_hr6.py -q

# Sinlaku tests only
py -m pytest tests/test_analyze_ida.py tests/test_ida_module.py tests/test_report_sinlaku.py tests/test_report.py -q

# Maila tests only
py -m pytest tests/test_ida_maila.py tests/test_ida_maila_consistency.py tests/test_report_accuracy.py tests/test_data_accuracy.py -q
```
