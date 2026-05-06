# A-A-Tools — Workflow Guide

> Operator handbook for producing humanitarian Situation Analysis products.
> Audience: new team members and handover recipients.
> Last updated: 6 May 2026

---

## Contents

1. [Prerequisites](#1-prerequisites)
2. [New Event Setup](#2-new-event-setup)
3. [Data Collection](#3-data-collection)
4. [IDA Analysis Pipeline](#4-ida-analysis-pipeline)
5. [Severity Scoring](#5-severity-scoring)
6. [Map Generation](#6-map-generation)
7. [Report Generation](#7-report-generation)
8. [Affected Population Scenarios](#8-affected-population-scenarios)
9. [Daily Operations (Active Emergency)](#9-daily-operations-active-emergency)
10. [Archiving and Versioning](#10-archiving-and-versioning)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Prerequisites

### Environment

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Credentials

Create `.env` in project root (not committed to git):

```ini
RELIEFWEB_API_BASE_URL=https://api.reliefweb.int/v2
RELIEFWEB_API_APPNAME=<your-appname>
GDACS_API_BASE_URL=https://www.gdacs.org/gdacsapi/api/1.0
GDACS_CONTENT_URL=https://www.gdacs.org/contentdata/resources
KOBO_SERVER_URL=https://kobo.humanitarianresponse.info
KOBO_USERNAME=<username>
KOBO_PASSWORD=<password>
```

### Key Paths

| Path | Purpose |
|------|---------|
| `config/events.json` | Central event registry (edit manually) |
| `data/events/{slug}/` | Per-event structured data |
| `data/sdr/{slug}/` | Downloaded ReliefWeb documents |
| `data/boundaries/{territory}/` | Admin boundary files |
| `output/{slug}/` | Generated maps, reports, exports |
| `db/sa_events.db` | SQLite cache of structured data |

---

## 2. New Event Setup

### Step 1 — Register the event

Add an entry to `config/events.json`:

```json
{
  "event-slug": {
    "name": "Human-readable name",
    "type": "TC",
    "glide": "TC-YYYY-NNNNNN-ISO",
    "season": 2026,
    "basin": "WP",
    "date_start": "YYYY-MM-DD",
    "date_end": "YYYY-MM-DD",
    "peak_category": "C5",
    "affected_territories": ["FSM"],
    "primary_territory": "FSM",
    "reliefweb": { "disaster_id": "...", "disaster_url": "..." },
    "gdacs": { "event_id": 0, "episode_id": 0 }
  }
}
```

**Slug convention:** `{storm-name}-{primary-territory-iso3-lowercase}` (e.g. `sinlaku-fsm`, `maila-slb`)

### Step 2 — Create directory structure

```powershell
$slug = "event-slug"
mkdir data/events/$slug/track
mkdir data/events/$slug/severity
mkdir data/events/$slug/needs-assessment
mkdir data/sdr/$slug
mkdir output/$slug/maps
mkdir output/$slug/reports
mkdir output/$slug/text
mkdir docs/events/$slug
```

### Step 3 — Prepare LLM prompt and SA template

Copy from an existing event and adapt:

```powershell
Copy-Item docs/events/sinlaku-fsm/* docs/events/$slug/ -Recurse
```

Edit `docs/events/{slug}/llm-prompt.md` and `sa-template.md` with event-specific details.

### Step 4 — Download boundaries

```powershell
python scripts/download_boundaries.py
```

This fetches HDX COD-AB and geoBoundaries data into `data/boundaries/`. If boundaries for a new territory are needed, add the URLs to the script first.

---

## 3. Data Collection

### ReliefWeb / Situation Document Repository (SDR)

```powershell
# Download all events
python scripts/download_sdr.py

# Single event
python scripts/download_sdr.py sinlaku-fsm

# Dry run — list documents without downloading
python scripts/download_sdr.py --list
```

Output: `data/sdr/{event-slug}/{territory}/` (PDFs + `manifest.json`)

### KoBo Needs Assessment Data

**Maila (Solomon Islands):**
```powershell
# Check available forms
python scripts/download_kobo.py --check

# Download latest submissions
python scripts/download_kobo.py

# With OneDrive/SharePoint sync
python scripts/download_kobo.py --sharepoint "C:\Users\...\OneDrive - United Nations\TCMaila-SLB-NeedsAssessment"
```

**FSM (Sinlaku):**
```powershell
python scripts/download_kobo_fsm.py
```

### Storm Track Data

Track CSVs are placed manually in `data/events/{slug}/track/` from GDACS or JTWC sources. The `init_db.py` script parses these into the SQLite database.

---

## 4. IDA Analysis Pipeline

The IDA (Initial Damage Assessment) pipeline transforms raw KoBo assessment data into a structured multi-sheet Excel workbook with severity scoring, satellite comparison, and GIS exports.

### Sinlaku / FSM (Chuuk)

```powershell
# Standard run (from KoBo download)
python scripts/analyze_ida.py

# Using official validated DECEM/IOM data
python scripts/analyze_ida.py --official
```

**Output:** `data/events/sinlaku-fsm/needs-assessment/IDA_Analysis.xlsx`

The workbook contains ~35 sheets including dashboard, severity summary, crosstab, sectoral breakdowns (Q1-Q11), satellite comparison, deduplication log, and GIS export.

### Maila / Solomon Islands

```powershell
# Standard run (downloads fresh from KoBo)
python scripts/analyze_ida_maila.py

# Offline mode (use existing downloaded data)
python scripts/analyze_ida_maila.py --offline

# With SharePoint sync
python scripts/analyze_ida_maila.py --sharepoint "C:\...\path"
```

**Output:** `data/events/maila-slb/need-assessment/IDA-Analysis-Solomon-{timestamp}.xlsx`

### Pipeline Internals

Both pipelines use a package of sub-modules (`scripts/ida/` or `scripts/ida_maila/`):

| Module | Role |
|--------|------|
| `core.py` | Data loading, P-code lookup, constants, column aliases |
| `severity.py` | JIAF phase 1-5 computation with weighted pillars |
| `corrections.py` | Post-KoBo data corrections (typos, P-code fixes) |
| `dedup.py` | Duplicate detection (GPS proximity, temporal clusters) |
| `satellite.py` | Copernicus/WFP/Vantor satellite damage comparison |
| `official_data.py` | DECEM/IOM validated dataset loader |
| `sheet_*.py` | One module per Excel output sheet |

---

## 5. Severity Scoring

Severity uses a JIAF-aligned 6-pillar intersectoral framework:

| Pillar | Data Source |
|--------|-------------|
| Housing | Structural damage (% destroyed/major) |
| Displacement | Displaced as % of population |
| WASH | Water quality, availability, treatment |
| Food Security | Supply duration, crop damage extent |
| Health | Sickness reports, health access |
| Mortality | Deaths, injuries, missing persons |

Each pillar is scored 1–5; final severity is a weighted composite.

### Updating severity

Severity CSVs live in `data/events/{slug}/severity/`. They can be:

1. **Auto-generated** by the IDA pipeline (`analyze_ida.py`)
2. **Enriched from SitRep evidence:**
   ```powershell
   python scripts/update_severity_from_sdr.py
   ```
3. **Manually edited** in the CSV (for validated/official data)

### Severity policy

The scoring thresholds and weights are defined in `config/ida_severity_policy.json`.

---

## 6. Map Generation

All map scripts are self-contained — run them after severity data and boundaries are in place.

### Storm Track Maps

```powershell
python scripts/generate_sinlaku_track_map.py
```

**Output:** `output/maps/typhoon-sinlaku/sinlaku_storm_track.png`, `sinlaku_track_chuuk.png`

### Municipality/Province Severity Choropleths

```powershell
# Chuuk (Sinlaku)
python scripts/generate_chuuk_maps.py

# FSM regional (Sinlaku)
python scripts/generate_sinlaku_maps.py

# PNG + Solomon Islands (Maila)
python scripts/generate_maila_maps.py

# Chuuk analysis maps
python scripts/generate_chuuk_analysis_maps.py
```

**Output:** `output/{slug}/maps/` (PNG files)

### Mapping Package

The shared mapping utilities live in `scripts/mapping/`:

| Module | Purpose |
|--------|---------|
| `core.py` | Shared config, CRS, colours |
| `basemap.py` | Ocean, land, coastline layers |
| `boundaries.py` | Admin boundary overlay |
| `labels.py` | Municipality/province labels |
| `legend.py` | Severity legend construction |
| `attribution.py` | Map credits and source notes |

---

## 7. Report Generation

### Word Document (DOCX) Export

Converts the final Markdown SA report to an OCHA-branded Word document:

```powershell
python scripts/export_docx.py
```

**Input:** `output/sinlaku-fsm/reports/Situation Analysis/Humanitarian-SA-*.md`
**Output:** Same directory, `.docx` extension

Features: OCHA styling, automated TOC, satellite title image, hyperlinks, tables.

### Analytical Report with Charts

```powershell
# Sinlaku
python scripts/generate_report.py

# Maila
python scripts/generate_report_maila.py
```

These produce DOCX/PDF analytical reports with embedded charts (severity distribution, sectoral breakdowns, comparison tables).

### Report Package

Report sub-modules live in `scripts/report/` (or `scripts/report_maila/`):

| Module | Role |
|--------|------|
| `core.py` | Shared report utilities, styling |
| `export_report.py` | Document assembly and output |
| `charts.py` | Matplotlib chart generation |
| `analysis_geographic.py` | Regional analysis sections |
| `analysis_sectoral.py` | Sectoral breakdown sections |
| `analysis_questionnaire.py` | Questionnaire analysis |

---

## 8. Affected Population Scenarios

Generates scenario-based affected population estimates (rather than a single fragile figure):

```powershell
python scripts/affected_pop_analysis.py
```

**Output:**
- `output/sinlaku-fsm/reports/Affected_Population_Scenarios_{timestamp}.xlsx`
- `output/sinlaku-fsm/reports/Affected_Population_Scenarios_{timestamp}.docx` (methodology)

The scenario engine (`scripts/affected_pop/core.py`) computes low/medium/high estimates using severity weights, population baselines, and displacement multipliers.

---

## 9. Daily Operations (Active Emergency)

During an active emergency response, the typical daily cycle is:

### Morning Routine

```powershell
# 1. Pull latest assessment data
python scripts/download_kobo.py              # or download_kobo_fsm.py

# 2. Download new SitReps
python scripts/download_sdr.py {slug}

# 3. Re-run IDA analysis
python scripts/analyze_ida.py                # or analyze_ida_maila.py

# 4. Regenerate maps if severity changed
python scripts/generate_chuuk_maps.py

# 5. Rebuild database
python scripts/init_db.py
```

### Automated Daily Run (Windows Task Scheduler)

For the Maila pipeline with SharePoint sync:

```powershell
# Register scheduled task (requires admin)
python scripts/schedule_daily.py --time 06:00 --sharepoint "C:\...\path"

# Remove scheduled task
python scripts/schedule_daily.py --remove
```

The task runs `scripts/run_daily_ida.bat`, which logs to `logs/kobo_pipeline.log`.

### When to regenerate what

| Trigger | Action |
|---------|--------|
| New KoBo submissions | Re-run `analyze_ida*.py` |
| New SitReps published | `download_sdr.py`, review for severity updates |
| Severity CSV updated | Regenerate maps + affected pop |
| SA narrative updated | Re-run `export_docx.py` |
| New official data release | `analyze_ida.py --official` |
| End of day / shift handover | Archive previous outputs |

---

## 10. Archiving and Versioning

### Archive previous outputs

```powershell
python scripts/archive_outputs.py
```

This moves previous `.xlsx` products into timestamped `archive/` subfolders while preserving CSVs, PDFs, and PNGs.

### Git workflow

```powershell
# Commit and push to both remotes
git add -A
git commit -m "descriptive message"
git push origin main
git push ocha main          # OCHA-HPCS mirror
```

### Output naming

- Reports: `Humanitarian-SA-{Area}-{DDMMYYYY}-{version}.md` (e.g. `VF` = validated final)
- IDA workbooks: `IDA_Analysis.xlsx` or `IDA-Analysis-Solomon-{timestamp}.xlsx`
- Maps: Descriptive filenames in `output/{slug}/maps/`

---

## 11. Troubleshooting

### Common Issues

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError` on `scripts.ida.*` | Run from project root: `python scripts/analyze_ida.py` |
| KoBo download fails | Check `.env` credentials; try `--check` to verify connectivity |
| Boundaries missing for maps | Run `download_boundaries.py`; check territory exists in script |
| DOCX image error | Ensure satellite image has standard JPEG header (re-save via Pillow if needed) |
| SQLite lock error | Close any DB browser; retry `init_db.py` |
| ReliefWeb rate limit | Wait and retry; the API has generous limits but will throttle on bulk downloads |
| Map projection distorted | Verify CRS matches boundary files; Chuuk uses EPSG:4326 |

### Checking system state

```powershell
# Database summary
python scripts/init_db.py --info

# KoBo connectivity
python scripts/download_kobo.py --check

# SDR document inventory
python scripts/download_sdr.py --list

# Run API tests
python scripts/test_apis.py
```

---

## Quick Reference Card

```
SETUP:     pip install -r requirements.txt + .env credentials
REGISTER:  config/events.json (add event entry)
COLLECT:   download_sdr.py → download_kobo.py → boundaries
ANALYZE:   analyze_ida.py (or analyze_ida_maila.py)
MAP:       generate_*_maps.py
REPORT:    export_docx.py (Word) | generate_report.py (analytical)
SCENARIO:  affected_pop_analysis.py
ARCHIVE:   archive_outputs.py
DATABASE:  init_db.py (rebuild after data changes)
```
