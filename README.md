# A-A-Tools — Situation Analysis Toolkit

Assessment data processing, severity analysis, mapping and report visualisation tools for humanitarian Situation Analysis products.

> **New here?** Start with the [Workflow Guide](docs/WORKFLOWS.md) for step-by-step operational instructions.

## Active Events

| Event | GLIDE | Territory | Dates | Peak | Status |
|-------|-------|-----------|-------|------|--------|
| **Typhoon Sinlaku** | TC-2026-000050-FSM | FSM, Guam, CNMI | 9–17 Apr 2026 | Cat 5, 155 kt | SA complete (VF) |
| **Cyclone Maila** | TC-2026-000051-SLB | PNG, Solomon Islands | 4–11 Apr 2026 | Cat 1, 130 km/h | SA complete (VF) |

## Project Structure

```
A-A-Tools/
├── config/
│   └── events.json                 # Central event registry (GLIDE, GDACS, ReliefWeb IDs)
├── db/
│   └── sa_events.db                # SQLite database (tracks, severity, SDR metadata)
├── data/
│   ├── boundaries/                 # Admin boundaries organized by territory
│   │   ├── fsm/                    #   FSM: ADM0-2 (GeoJSON + shapefile), Guam, CNMI
│   │   ├── png/                    #   Papua New Guinea: ADM0-3 shapefiles
│   │   └── slb/                    #   Solomon Islands: ADM0-1 shapefiles
│   ├── events/                     # Per-event structured data
│   │   ├── sinlaku-fsm/
│   │   │   ├── track/              #   Storm track CSV + XLSX (GDACS/JTWC source)
│   │   │   ├── severity/           #   Chuuk municipality severity (JIAF phases)
│   │   │   └── needs-assessment/   #   IOM KoBo IDA data + analysis XLSX
│   │   └── maila-slb/
│   │       ├── track/              #   Storm track (when available)
│   │       └── severity/           #   Provincial severity ratings
│   └── sdr/                        # Situation Document Repository (auto-downloaded)
│       ├── sinlaku-fsm/            #   ReliefWeb reports + maps (PDFs)
│       └── maila-slb/              #   ReliefWeb reports + maps (PDFs)
├── docs/
│   ├── events/                     # LLM prompts + SA templates per event
│   │   ├── sinlaku-fsm/
│   │   │   ├── sa-template.md      #   SA output template (FSM regional)
│   │   │   ├── llm-prompt.md       #   LLM instructions for SA generation
│   │   │   └── chuuk/              #   Chuuk State sub-analysis
│   │   │       ├── sa-template.md
│   │   │       └── llm-prompt.md
│   │   └── maila-slb/
│   │       ├── sa-template.md
│   │       └── llm-prompt.md
│   └── mapping/
│       └── mapping-research-analysis.md  # GeoPandas/Matplotlib stack rationale
├── output/                         # Generated outputs per event
│   ├── sinlaku-fsm/
│   │   ├── maps/                   #   track/ chuuk/ fsm/ PNG maps
│   │   ├── reports/                #   Final/VF docx + PDF
│   │   ├── text/                   #   Raw LLM output text
│   │   └── archive/                #   Earlier draft versions
│   └── maila-slb/
│       ├── maps/                   #   png/ slb/ PNG maps
│       ├── reports/
│       ├── text/
│       └── archive/
├── scripts/                        # Python automation
│   ├── download_sdr.py             #   ReliefWeb API v2 document downloader
│   ├── download_boundaries.py      #   HDX/geoBoundaries boundary fetcher
│   ├── init_db.py                  #   SQLite database builder
│   ├── analyze_ida.py              #   IOM KoBo IDA damage analysis → Excel
│   ├── export_excel.py             #   Severity/track CSV → formatted XLSX
│   ├── generate_sinlaku_track_map.py  # GDACS/JTWC storm track maps
│   ├── generate_chuuk_maps.py      #   Chuuk municipality severity choropleths
│   ├── generate_sinlaku_maps.py    #   FSM regional severity maps
│   ├── generate_maila_maps.py      #   PNG + Solomon Islands severity maps
│   ├── improve_report.py           #   Clean/format docx + insert maps
│   ├── update_severity_from_sdr.py #   Enrich severity CSV from SitRep evidence
│   ├── test_analyze_ida.py         #   Unit tests for IDA analysis
│   └── test_apis.py                #   API connectivity tests
├── .env                            # API credentials (not committed)
├── requirements.txt
└── README.md
```

## Quick Start

```bash
# 1. Setup
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# 2. Download situation documents from ReliefWeb
python scripts/download_sdr.py                      # All events
python scripts/download_sdr.py sinlaku-fsm          # Single event
python scripts/download_sdr.py --list               # Dry run (list only)

# 3. Initialize/rebuild SQLite database
python scripts/init_db.py
python scripts/init_db.py --info                    # Show summary

# 4. Generate maps
python scripts/generate_sinlaku_track_map.py        # Storm track + Chuuk overlay
python scripts/generate_chuuk_maps.py               # Chuuk severity choropleths
python scripts/generate_sinlaku_maps.py             # FSM regional maps
python scripts/generate_maila_maps.py               # PNG + Solomon Islands maps

# 5. Export formatted Excel
python scripts/export_excel.py track                # sinlaku_track.xlsx
python scripts/export_excel.py severity             # chuuk_severity.xlsx

# 6. Analyze IDA damage assessment
python scripts/analyze_ida.py                       # → IDA_Analysis.xlsx (10 sheets)

# 7. Clean/improve docx reports
python scripts/improve_report.py input.docx output.docx
```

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

### `.env` (API credentials)
```
RELIEFWEB_API_BASE_URL=https://api.reliefweb.int/v2
RELIEFWEB_API_APPNAME=<your-appname>
GDACS_API_BASE_URL=https://www.gdacs.org/gdacsapi/api/1.0
GDACS_CONTENT_URL=https://www.gdacs.org/contentdata/resources
GDACS_SINLAKU_EVENT_ID=1001270
GDACS_SINLAKU_EPISODE_ID=16
```

### `config/events.json` (Event registry)
Central registry of all disaster events with GLIDE codes, GDACS/ReliefWeb IDs, affected territories, boundary file paths, and data file locations. Used by `download_sdr.py` and `init_db.py`.

### `db/sa_events.db` (SQLite database)
Queryable database with tables:
- `events` — Event metadata (GLIDE, dates, peak intensity, API IDs)
- `track_points` — Storm track waypoints (lat, lon, wind, pressure, category)
- `severity` — Municipality/province severity ratings (JIAF phases 1–5)
- `sdr_documents` — ReliefWeb report metadata and file paths
- `ida_records` — IDA needs-assessment records

## Event Workflow

1. **Register event** in `config/events.json` with GLIDE, GDACS, ReliefWeb IDs
2. **Download boundaries** via `download_boundaries.py` into `data/boundaries/{territory}/`
3. **Download SDR** via `download_sdr.py` into `data/sdr/{event-slug}/`
4. **Prepare track data** from GDACS/JTWC into `data/events/{event-slug}/track/`
5. **Draft SA** using LLM prompts in `docs/events/{event-slug}/llm-prompt.md`
6. **Assign severity** ratings into `data/events/{event-slug}/severity/`
7. **Generate maps** using `generate_*_maps.py` scripts
8. **Finalize report** using `improve_report.py` to clean docx + insert maps
9. **Rebuild database** via `init_db.py` to capture all structured data

## Script Reference

| Script | Purpose | Input | Output |
|--------|---------|-------|--------|
| `download_sdr.py` | Download ReliefWeb reports | `config/events.json` + `.env` | `data/sdr/{slug}/` PDFs + manifest.json |
| `download_boundaries.py` | Fetch HDX/geoBoundaries | Hardcoded URLs | `data/boundaries/{territory}/` |
| `init_db.py` | Build SQLite database | CSVs + manifests | `db/sa_events.db` |
| `analyze_ida.py` | IDA damage analysis | IDA CSV | `IDA_Analysis.xlsx` (10 sheets) |
| `export_excel.py` | Format CSV → XLSX | Track/severity CSVs | Formatted XLSX with metadata |
| `generate_sinlaku_track_map.py` | Storm track maps | Track CSV + boundaries | 2 track PNGs |
| `generate_chuuk_maps.py` | Chuuk severity maps | ADM2 shapefile + severity dict | 7 choropleth PNGs |
| `generate_sinlaku_maps.py` | FSM regional maps | GeoJSON + severity dict | 2 regional PNGs |
| `generate_maila_maps.py` | PNG/SLB maps | Shapefiles + severity dict | 3 regional PNGs |
| `improve_report.py` | Clean/format docx | Input docx + maps | Improved docx |
| `update_severity_from_sdr.py` | Enrich severity CSV | Severity CSV + SitRep evidence | Updated CSV |
| `test_analyze_ida.py` | Unit tests | IDA CSV | pytest results |
| `test_apis.py` | API connectivity | `.env` | Console output |

## Naming Conventions

- **Event slugs**: `{storm-name}-{primary-territory}` lowercase (e.g. `sinlaku-fsm`, `maila-slb`)
- **GLIDE codes**: `TC-YYYY-NNNNNN-ISO3` (e.g. `TC-2026-000050-FSM`)
- **Boundaries**: `data/boundaries/{iso3-lower}/` organized by territory
- **Scripts**: Production scripts have no prefix; utilities prefixed with `_`
- **Output**: Organized by event slug with `maps/`, `reports/`, `text/`, `archive/` subdirs

---

## Documentation

| Document | Purpose |
|----------|---------|
| [`docs/WORKFLOWS.md`](docs/WORKFLOWS.md) | **Start here** — step-by-step operator guide for all workflows |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System architecture and folder structure |
| [`docs/SPECS.md`](docs/SPECS.md) | File naming, event schema, data contracts |
| [`docs/SCRIPT_INVENTORY.md`](docs/SCRIPT_INVENTORY.md) | Classification of every script (production, test, diagnostic) |
| [`docs/CURRENT_SYSTEM_ANALYSIS.md`](docs/CURRENT_SYSTEM_ANALYSIS.md) | Post-emergency technical analysis and lessons |
| [`docs/RESTRUCTURING_ROADMAP.md`](docs/RESTRUCTURING_ROADMAP.md) | Future refactoring plan |
| [`docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`](docs/DYNAMIC_EVENT_SYSTEM_SPEC.md) | Target spec for automatic cyclone event discovery, source harmonisation, initial impact, SDR, mapping, and analysis packs |
| [`docs/INITIAL_IMPACT_ROADMAP.md`](docs/INITIAL_IMPACT_ROADMAP.md) | Build roadmap for the first initial-impact worker |
| [`docs/modules/initial-impact/`](docs/modules/initial-impact/) | Developer-level specs linked to the initial-impact roadmap work-package IDs |
| [`docs/research/epic-initial-impact-review.md`](docs/research/epic-initial-impact-review.md) | Review of EPIC patterns to reuse for initial impact estimation |
| [`docs/modules/`](docs/modules/) | Module-by-module restructuring specs |
