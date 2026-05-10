# A-A-Tools — Architecture

> Last updated: 6 May 2026

## Overview

A-A Cell Tools is a toolkit for producing humanitarian Situation Analysis (SA) documents for tropical cyclone events in the Pacific. It combines LLM-assisted drafting with verified data from GDACS, JTWC, ReliefWeb, IOM/OCHA, and local media sources.

During the Sinlaku and Maila response cycles, the repository grew into an operational disaster-analysis toolkit with IDA analysis, quality checks, severity scoring, satellite triangulation, affected-population scenarios, mapping, Excel/GIS exports, and DOCX/PDF reporting. The current-state analysis, file/module map, and future restructuring plan are documented in:

- `docs/WORKFLOWS.md` — Operator handbook (start here for new team members)
- `docs/CREDENTIALS.md` — API credentials and setup
- `docs/CURRENT_SYSTEM_ANALYSIS.md`
- `docs/MODULE_MAP.md`
- `docs/SCRIPT_INVENTORY.md`
- `docs/RESTRUCTURING_ROADMAP.md`
- `docs/modules/README.md`

---

## Canonical Folder Structure

```
A-A-Tools/
├── archive/                         # Deprecated pre-standardization files (read-only)
│   ├── data/
│   │   ├── boundaries/              #   Old event-named boundary folders
│   │   └── needs-assessment/        #   Root-level IDA data (→ data/events/{slug}/)
│   ├── docs/
│   │   ├── cyclone-maila/           #   → docs/events/maila-slb/
│   │   ├── cyclone-sinlaku/         #   → docs/events/sinlaku-fsm/
│   │   └── cyclone-sinlaku-Chuuk/   #   → docs/events/sinlaku-fsm/chuuk/
│   └── output/
│       ├── maps/                    #   → output/{slug}/maps/
│       ├── output-maila/            #   → output/maila-slb/
│       └── output-sinlaku/          #   → output/sinlaku-fsm/
│
├── config/
│   └── events.json                  # Central event registry (single source of truth)
│
├── data/
│   ├── boundaries/{territory}/      # Admin boundary files (GeoJSON, shapefile)
│   ├── events/{event-slug}/         # Per-event structured data
│   │   ├── track/                   #   Storm track CSV + XLSX
│   │   ├── severity/                #   Municipality/province severity (JIAF phases)
│   │   ├── needs-assessment/        #   IDA/KoBo damage assessment data
│   │   └── sat-imagery/             #   Satellite imagery (pre/post-event)
│   └── sdr/{event-slug}/            # Situation Document Repository (ReliefWeb downloads)
│
├── db/
│   └── sa_events.db                 # SQLite database (queryable event data)
│
├── docs/
│   ├── ARCHITECTURE.md              # This file — system architecture
│   ├── WORKFLOWS.md                 # Operator handbook (start here)
│   ├── CREDENTIALS.md               # API credentials reference (shareable)
│   ├── SPECS.md                     # File conventions, naming, workflow specs
│   ├── events/{event-slug}/         # LLM prompts + SA templates per event
│   │   ├── llm-prompt.md            #   LLM generation instructions
│   │   ├── sa-template.md           #   SA output template (with pre-filled data)
│   │   └── {sub-analysis}/          #   Optional sub-analysis (e.g., chuuk/)
│   │       ├── llm-prompt.md
│   │       └── sa-template.md
│   ├── mapping/                     # Mapping methodology & research
│   └── research/                    # Technical research (API approaches, etc.)
│
├── output/{event-slug}/             # Generated outputs per event
│   ├── maps/                        #   PNG map images
│   ├── reports/                     #   Final/VF docx + PDF
│   ├── text/                        #   Raw LLM output (markdown/text)
│   └── archive/                     #   Earlier draft versions
│
├── scripts/                         # Python automation
│   ├── download_sdr.py              #   ReliefWeb API document downloader
│   ├── download_boundaries.py       #   HDX/geoBoundaries boundary fetcher
│   ├── download_kobo.py             #   KoBo needs-assessment downloader
│   ├── init_db.py                   #   SQLite database builder
│   ├── analyze_ida.py               #   IDA damage analysis → Excel (Sinlaku)
│   ├── analyze_ida_maila.py         #   IDA damage analysis → Excel (Maila)
│   ├── export_docx.py               #   Markdown SA → OCHA-branded Word document
│   ├── export_excel.py              #   CSV → formatted XLSX exports
│   ├── generate_*_maps.py           #   Map generators (per event/territory)
│   ├── affected_pop_analysis.py     #   Affected-population scenario engine
│   ├── update_severity_from_sdr.py  #   Enrich severity from SitRep evidence
│   ├── ida/                         #   Sinlaku IDA sub-modules
│   ├── ida_maila/                   #   Maila IDA sub-modules
│   ├── report/                      #   Report generation sub-modules
│   ├── mapping/                     #   Shared mapping utilities
│   ├── affected_pop/                #   Affected-population sub-modules
│   └── _*.py                        #   Diagnostic/one-off scripts (prefixed)
│
├── tests/                           # All pytest test files
│   └── test_*.py
│
├── .env                             # API credentials (not committed — see docs/CREDENTIALS.md)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Naming Conventions

### Event Slugs

All per-event paths use a **`{cyclone-name}-{primary-territory}`** slug, lowercase, hyphenated:

| Event | Slug | Primary Territory |
|---|---|---|
| Typhoon Sinlaku | `sinlaku-fsm` | Federated States of Micronesia |
| Cyclone Maila | `maila-slb` | Solomon Islands |

The slug is the key into `config/events.json` and is used consistently across `data/events/`, `data/sdr/`, `docs/events/`, and `output/`.

### Sub-Analyses

When an event has sub-analyses (e.g., Chuuk State detail for Sinlaku), they appear as subdirectories:

```
docs/events/sinlaku-fsm/
├── llm-prompt.md          # Regional (CNMI + Guam + FSM)
├── sa-template.md
└── chuuk/                 # Sub-analysis
    ├── llm-prompt.md      # Chuuk-specific
    └── sa-template.md
```

Sub-analyses are registered in `events.json` under `sub_analyses`.

### Doc Files

Within `docs/events/{slug}/`:
- **`llm-prompt.md`** — Instructions for the LLM, including data sources, rules, search guidance
- **`sa-template.md`** — The report template with pre-filled severity data and table structure

These names are fixed. Do NOT use event-specific names like `LLM_Prompt_Chuuk_SA.md`.

---

## Data Flow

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
  data/sdr/{slug}/  data/boundaries/   db/sa_events.db
         │                │                  │
         │                ▼                  │
         │     ┌──────────────────┐          │
         │     │ generate_*_maps  │          │
         │     │ .py              │          │
         │     └────────┬─────────┘          │
         │              ▼                    │
         │     output/{slug}/maps/           │
         │                                   │
         ▼                                   ▼
  ┌──────────────┐                  ┌──────────────────┐
  │ LLM / API    │ ◄───────────── │ docs/events/      │
  │ (ChatGPT or  │    prompt +     │ {slug}/           │
  │  Responses   │    template     │  llm-prompt.md    │
  │  API)        │                 │  sa-template.md   │
  └──────┬───────┘                 └──────────────────┘
         ▼
  output/{slug}/text/    (raw LLM markdown output)
         │
         ▼
  ┌──────────────┐
  │ improve_     │
  │ report.py    │  ← Cleans artifacts, inserts maps, formats
  └──────┬───────┘
         ▼
  output/{slug}/reports/  (final .docx + .pdf)
```

---

## Key Principles

1. **Event-slug consistency** — Every path uses the same `{event-slug}` key from `events.json`. No alternative naming.

2. **`events.json` is the registry** — All event metadata (GLIDE codes, GDACS IDs, ReliefWeb IDs, boundary paths, data file paths, output paths) lives here.

3. **Pre-filled severity** — SA templates contain pre-filled JIAF severity ratings. LLM prompts explicitly instruct the model NOT to modify them.

4. **Docs are living documents** — `llm-prompt.md` and `sa-template.md` are updated iteratively as new data arrives. They are not static.

5. **Output separation** — Raw text → `text/`, final reports → `reports/`, maps → `maps/`, old drafts → `archive/`.

6. **No duplicate structures** — One canonical path per artifact. Old folder patterns (`docs/cyclone-{name}/`, `output/output-{name}/`, `output/maps/`) are deprecated and have been moved to `archive/`.

7. **Archive is read-only** — `archive/` contains pre-standardization files preserved for reference. Do not add new content there. If you need data from archived files, copy it to the canonical location.

---

## Archived (Deprecated) Structure

The `archive/` folder preserves files created before the naming convention was standardized. These files have canonical equivalents in the current structure:

| Archived Path | Canonical Replacement |
|---|---|
| `archive/docs/cyclone-maila/` | `docs/events/maila-slb/` |
| `archive/docs/cyclone-sinlaku/` | `docs/events/sinlaku-fsm/` |
| `archive/docs/cyclone-sinlaku-Chuuk/` | `docs/events/sinlaku-fsm/chuuk/` |
| `archive/output/output-maila/` | `output/maila-slb/` (text → `text/`, reports → `reports/`) |
| `archive/output/output-sinlaku/` | `output/sinlaku-fsm/` (text → `text/`, reports → `reports/`) |
| `archive/output/maps/cyclone-maila/` | `output/maila-slb/maps/` |
| `archive/output/maps/typhoon-sinlaku/` | `output/sinlaku-fsm/maps/` |
| `archive/data/needs-assessment/` | `data/events/sinlaku-fsm/needs-assessment/` |
| `archive/data/boundaries/maila/` | `data/boundaries/slb/` + `data/boundaries/png/` |
| `archive/data/boundaries/sinlaku/` | `data/boundaries/fsm/` |
| `archive/data/boundaries/sinlaku-chuuk/` | `data/boundaries/fsm/` (includes adm2 + population) |

> **Note:** `archive/data/boundaries/sinlaku-chuuk/` contains FSM adm2 shapefiles and `fsm_population_adm2.csv` not yet migrated to `data/boundaries/fsm/`. Copy these if needed.

---

## External Data Sources

| Source | API/Method | Data | Storage |
|---|---|---|---|
| GDACS | Content API | Storm tracks, alerts, GeoJSON | `data/events/{slug}/track/` |
| JTWC | Via GDACS | Best-track (1-min winds, radii) | `data/events/{slug}/track/` |
| ReliefWeb | V2 REST API | SitReps, maps, PDFs | `data/sdr/{slug}/` |
| HDX | Direct download | COD-AB shapefiles | `data/boundaries/{territory}/` |
| geoBoundaries | REST API | Guam/CNMI GeoJSON | `data/boundaries/{territory}/` |
| IOM KoBo | Manual CSV export | IDA damage assessments | `data/events/{slug}/needs-assessment/` |
| Google Drive | Manual link | Severity docs, PDC products | Referenced in `llm-prompt.md` |

---

## Technology Stack

The operational code now has several module families beyond the original template workflow. `scripts/ida/` and `scripts/ida_maila/` own the active assessment pipelines; `scripts/report/` and `scripts/report_maila/` own analytical reporting; `scripts/affected_pop/` owns affected-population scenarios; and `scripts/mapping/` owns shared map helpers. The detailed module-by-module map is maintained in `docs/MODULE_MAP.md`.

- **Python 3.10+** — All scripts
- **GeoPandas + Matplotlib** — Map generation
- **python-docx** — Report formatting
- **SQLite** — Queryable event database
- **OpenAI API** (planned) — Automated SA generation via Responses API
- **Requests** — API access (ReliefWeb, GDACS, geoBoundaries)

---

## Dynamic Event Target

The next architecture target is documented in `docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`. In that target, `config/events.json` remains the registry for confirmed events, but new candidate typhoon/cyclone events are discovered automatically from GDACS, ADAM, IBTrACS/ATCF/JTWC, GLIDE, and ReliefWeb source signals.

The future system should separate responsibilities as:

- `event_discovery`: find and merge candidate events.
- `source_ingestion` and SDR: download/index ReliefWeb, government, UN, NGO, manual, exposure, track, satellite, and assessment sources.
- `storm_harmonisation`: normalize GDACS, ADAM, CHD, IBTrACS, ATCF, JTWC, GLIDE, and ReliefWeb identifiers.
- `exposure`: store ADAM, GDACS, and CHD exposure estimates side by side by threshold and admin level.
- `initial_impact`: produce a fast confidence-scored impact estimate before field assessments mature.
- `assessment`, `severity`, `affected_population`, `mapping`, and `analysis`: consume structured inputs and emit products.

Final SA drafting should be handled by the separate OCHA RAG system. This repository should provide the structured analysis pack, source text, citations, maps, and data gaps that the RAG system consumes.
