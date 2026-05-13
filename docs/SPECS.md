# A-A-Tools — Project Specifications

> Last updated: 13 May 2026

> Initial Impact update: the six-TC review found blocking country-scoping and scenario-selection issues. Treat `docs/INITIAL_IMPACT_ROADMAP.md`, `docs/reviews/6-tc-tests-review.md`, `docs/modules/initial-impact/14-country-specific-processing.md`, and `docs/modules/initial-impact/15-six-tc-validation-regression.md` as the current operational specification for Initial Impact fixes.

---

## 1. Event Registration

Every disaster event MUST be registered in `config/events.json` before any data or documents are created.

The current event registry is cyclone-oriented but is now the base for a broader disaster-event schema. Current implementation details are documented in `docs/CURRENT_SYSTEM_ANALYSIS.md`; module ownership is documented in `docs/MODULE_MAP.md`; script classification is documented in `docs/SCRIPT_INVENTORY.md`; module-specific restructure specs are in `docs/modules/`; and the future event/form/severity schema is outlined in `docs/RESTRUCTURING_ROADMAP.md`.

### Required Fields

```json
{
  "{event-slug}": {
    "name": "Human-readable event name",
    "type": "TC",
    "glide": "TC-YYYY-NNNNNN-ISO",
    "season": 2026,
    "basin": "WP|SP|NI|SI|EP|NA",
    "date_start": "YYYY-MM-DD",
    "date_end": "YYYY-MM-DD",
    "peak_category": "C1|C2|C3|C4|C5",
    "affected_territories": ["ISO3", "..."],
    "primary_territory": "ISO3",
    "sub_analyses": {},
    "reliefweb": { "disaster_id": "...", "disaster_url": "..." },
    "gdacs": { "event_id": 0, "episode_id": 0 },
    "boundaries": {},
    "data_files": {},
    "output": {
      "maps_dir": "output/{slug}/maps",
      "reports_dir": "output/{slug}/reports",
      "sdr_dir": "data/sdr/{slug}"
    }
  }
}
```

### Event Slug Convention

Format: `{cyclone-name}-{primary-territory-iso3-lowercase}`

Examples: `sinlaku-fsm`, `maila-slb`, `bolaven-phl`

---

## 2. Document Specifications

### 2.1 SA Template (`sa-template.md`)

Location: `docs/events/{slug}/sa-template.md`

**Purpose:** Defines the report structure that the LLM must fill. Contains pre-filled data where available.

**Requirements:**
- MUST contain all section headers numbered sequentially (1. Executive Summary through Annexes)
- MUST include "Situation at a Glance" summary tables
- Pre-filled fields (severity, population, dates) MUST be filled before LLM generation
- Empty fields marked with `|  |` (blank cell), NOT "to be completed"
- Severity ratings use phases: Phase 1 (Minimal impact) through Phase 5 (Extreme impact)

**Standard Sections:**
1. Executive Summary (with summary tables)
2. Crisis Overview
3. Humanitarian Impact
4. Sectoral Analysis (Shelter, WASH, Food Security, Health, Education, Protection, Livelihoods, Logistics)
5. Response Overview
6. Gaps, Constraints, and Challenges
7. Outlook and Projections
8. Recommendations
9. Annexes (methodology, severity tables, data sources, maps)

### 2.2 LLM Prompt (`llm-prompt.md`)

Location: `docs/events/{slug}/llm-prompt.md`

**Purpose:** Complete instructions for the LLM to generate the SA from the template.

**Required Sections:**
1. **Instructions** — Role, task description, template reference
2. **Geographic Focus** (if sub-analysis) — Scope, admin divisions, populations
3. **Data Sources** — Ordered by priority:
   - Primary Sources (verified URLs with summaries) — READ FIRST
   - Google Drive links (baseline only — explicitly marked as limited)
   - ReliefWeb disaster page
   - IDA/damage assessment data
   - Severity assessment document
4. **Online Search Guidance** — Domains, keywords, date ranges
5. **Rules** — Numbered, explicit:
   - Rule: DO NOT modify pre-filled severity
   - Rule: Use severity as analytical baseline
   - Rule: Phase 5 reserved for extreme cases (famine/mass mortality)
   - Rule: Cite all sources
   - Rule: Note data gaps explicitly

**Data Source Limitation Block:**
Every prompt MUST include this pattern:
```markdown
> **IMPORTANT LIMITATION:** [Google Drive / ReliefWeb / IDA] provide a LIMITED baseline...
> You MUST actively search for and triangulate information from:
> - Local media outlets
> - Government disaster management agencies
> - Social media reports
> - International organization updates
```

### 2.3 Sub-Analysis Documents

Location: `docs/events/{slug}/{sub-name}/`

Same file names (`llm-prompt.md`, `sa-template.md`) with focused geographic scope. Registered in `events.json` under `sub_analyses`.

---

## 3. Output Specifications

### Directory Layout

```
output/{event-slug}/
├── maps/          # PNG images only (no subdirectories)
├── reports/       # Final deliverables: .docx, .pdf
├── text/          # Raw LLM output: .md, .txt
└── archive/       # Previous versions (timestamped or suffixed)
```

### File Naming

- Maps: `{territory}_{map-type}.png` — e.g., `chuuk_severity.png`, `sinlaku_track.png`
- Reports: `{Event_Name}_SA_{version}_{YYYYMMDD}.docx` — e.g., `Typhoon_Sinlaku_SA_VF_20260421.docx`
- Text: `{slug}_draft.md` — e.g., `sinlaku-fsm_draft.md`
- Archive: move with original filename intact

---

## 4. Data Specifications

### 4.1 Boundaries

Location: `data/boundaries/{territory-lowercase}/`

Territory codes: `fsm`, `png`, `slb`, `gum`, `mnp`

Formats: GeoJSON (`.geojson`) preferred, Shapefile (`.shp` + sidecar files) accepted.

### 4.2 Storm Tracks

Location: `data/events/{slug}/track/`

Files: `{cyclone}_track.csv`, `{cyclone}_track.xlsx`

Required columns: `datetime`, `lat`, `lon`, `wind_kt`, `pressure_mb`, `category`

### 4.3 Severity Ratings

Location: `data/events/{slug}/severity/`

Files: `{territory}_severity.csv`, `{territory}_severity.xlsx`

Required columns: `admin_name`, `admin_level`, `phase`, `phase_label`, `justification`

Severity Phase Scale:
- Phase 1: Minimal impact / adequate conditions
- Phase 2: Low impact
- Phase 3: Moderate impact
- Phase 4: High impact
- Phase 5: Extreme impact / critical conditions

### 4.4 IDA / Damage Assessment

Location: `data/events/{slug}/needs-assessment/`

Source: IOM KoBo Toolbox CSV export

### 4.5 SDR (Situation Document Repository)

Location: `data/sdr/{slug}/`

Downloaded by `scripts/download_sdr.py` from ReliefWeb API v2.

### 4.6 Source Comparison (`source_comparison.json`)

Location: `data/events/{slug}/impact/source_comparison.json`

**Purpose:** Cross-reference A&A Cell population exposure estimates against external sources (GDACS, OCHA CHD) for validation and analyst confidence.

**Schema:**
```json
{
  "schema_version": "1.0",
  "event_slug": "maila-slb",
  "generated_at": "ISO8601",
  "aa_cell": {
    "source": "worldpop_100m_census_supplement",
    "population_total": 119368,
    "population_at_risk": 129600,
    "methodology": "WorldPop R2025A 100m constrained + census supplement"
  },
  "gdacs": {
    "source": "gdacs_api",
    "population_total": 414587,
    "population_country": 60377,
    "population_by_buffer": { "buffer39": 414587, "buffer74": 0 },
    "population_by_country": { "SLB": 60377, "PNG": 237023 },
    "alert_level": "Green|Orange|Red",
    "severity": "231.48",
    "data_source": "JTWC",
    "affected_countries": ["PNG"],
    "status": "fetched|no_data|error|not_fetched"
  },
  "chd": {
    "source": "ocha_chd_harmonisation",
    "population_total": 0,
    "estimates_by_source": {},
    "status": "fetched|not_found|error|not_fetched"
  },
  "comparison": {
    "aa_cell_total": 119368,
    "gdacs_total": 414587,
    "gdacs_country": 60377,
    "chd_total": 0,
    "external_best_estimate": 60377,
    "ratio_aa_to_external": 1.977,
    "ratio_aa_to_gdacs_country": 1.977,
    "ratio_aa_to_gdacs_total": 0.288
  },
  "warnings": []
}
```

**GDACS API data flow for TC events:**
1. `geteventdata?eventtype=TC&eventid=N` → event properties including `impacts[].resource.buffer39` URL
2. `export/getimpact?id=N` (buffer39/buffer74 URLs) → `datums[].datum[].scalars.scalar[]` where `SUMPOP50.0` = total population
3. Per-country breakdown: `datums[].alias=="country"` → `ISO_3DIGIT` + `POP_AFFECTED` fields

**Note:** For TC events, population is NOT in the episode data response. It lives behind the `export/getimpact` endpoint referenced in the event's `impacts[]` resource URLs. This is different from earthquake events which embed population in `earthquakedetails.shakepop`.

**Fallback behavior:**
- GDACS API unavailable → `status: "error"`, warning logged, pipeline continues
- GDACS returns 0 population → `status: "fetched"`, comparison section shows "no external estimate"
- Country not in GDACS breakdown -> comparison must explicitly mark scope mismatch; it must not silently compare a country-specific A&A Cell estimate against GDACS all-country total
- CHD storm not found → `status: "not_found"`, pipeline continues
- Both external sources empty -> report shows "no external estimate available"
- A&A Cell totals in this file must reconcile with the selected scenario in `initial_impact.json` and report exports

### 4.7 Initial Impact Country Scope

Initial Impact outputs must include both full-event and country-specific scopes.

Required structure:

```json
{
  "event_summary": {
    "countries_in_scope": ["ISO3"],
    "countries_processed": ["ISO3"],
    "countries_with_data_gaps": ["ISO3"],
    "selected_geometry_scenario": "gdacs_wind_radii|jtwc_observed_radii|synthetic_track_buffer|proximity_context",
    "direct_exposure_total": 0,
    "proximity_context_total": 0
  },
  "country_impacts": [
    {
      "iso3": "ISO3",
      "processing_status": "complete|complete_with_warnings|failed|not_selected",
      "boundary_source": "string",
      "population_source": "string",
      "national_summary": {},
      "admin1_impacts": [],
      "admin2_impacts": [],
      "data_gaps": []
    }
  ]
}
```

Rules:

- Admin boundaries must be loaded from country-specific baseline config. One country's boundary file must never be reused for another ISO3.
- Admin P-codes must not appear under multiple ISO3s in one event output.
- Direct exposure totals must exclude `proximity_context` rows unless that scenario is explicitly selected.
- Large-country population estimates require explicit population data; default proportional placeholders are not allowed.
- Markdown, Excel, Word, and map outputs must show full-event scope and per-country national/admin1/admin2 sections where possible.

---

## 5. Script Specifications

All scripts live in `scripts/`. They read event metadata from `config/events.json`.

| Script | Input | Output | CLI |
|---|---|---|---|
| `download_sdr.py` | events.json, ReliefWeb API | data/sdr/{slug}/ | `python scripts/download_sdr.py [slug]` |
| `download_boundaries.py` | events.json, HDX/geoBoundaries | data/boundaries/ | `python scripts/download_boundaries.py` |
| `init_db.py` | events.json, data/*/ | db/sa_events.db | `python scripts/init_db.py [--info]` |
| `analyze_ida.py` | IDA CSV | IDA_Analysis.xlsx | `python scripts/analyze_ida.py` |
| `export_excel.py` | CSV data | formatted XLSX | `python scripts/export_excel.py {type}` |
| `generate_*_maps.py` | boundaries, severity, track | output/{slug}/maps/ | `python scripts/generate_*_maps.py` |
| `improve_report.py` | draft .docx | improved .docx | `python scripts/improve_report.py in.docx out.docx` |
| `update_severity_from_sdr.py` | SDR PDFs, severity CSV | updated severity CSV | `python scripts/update_severity_from_sdr.py` |

### Script Naming

- Event-specific generators: `generate_{territory}_maps.py` (e.g., `generate_chuuk_maps.py`)
- Utility/helper scripts prefixed with `_`: `_check_docx.py`, `_spot_check.py`
- Tests prefixed with `test_`: `test_analyze_ida.py`

---

## 6. Workflow: Adding a New Event

1. **Register** the event in `config/events.json`
2. **Create folders:**
   ```
   data/events/{slug}/track/
   data/events/{slug}/severity/
   data/events/{slug}/needs-assessment/
   data/sdr/{slug}/
   docs/events/{slug}/
   output/{slug}/maps/
   output/{slug}/reports/
   output/{slug}/text/
   output/{slug}/archive/
   ```
3. **Download boundaries:** `python scripts/download_boundaries.py`
4. **Download SDR:** `python scripts/download_sdr.py {slug}`
5. **Prepare track data** from GDACS/JTWC
6. **Create** `docs/events/{slug}/llm-prompt.md` and `sa-template.md`
7. **Generate SA** via LLM (manual or API)
8. **Assign severity** to `data/events/{slug}/severity/`
9. **Generate maps:** `python scripts/generate_*_maps.py`
10. **Post-process:** `python scripts/improve_report.py`

---

## 7. Deprecated Patterns (DO NOT USE)

| Old Pattern | Replacement |
|---|---|
| `docs/cyclone-{name}/` | `docs/events/{slug}/` |
| `docs/cyclone-{name}-{Territory}/` | `docs/events/{slug}/{sub}/` |
| `output/output-{name}/` | `output/{slug}/` |
| `output/maps/{cyclone-name}/` | `output/{slug}/maps/` |
| `data/needs-assessment/` (root) | `data/events/{slug}/needs-assessment/` |
| Event-specific filenames (`LLM_Prompt_Chuuk_SA.md`) | Standard names (`llm-prompt.md`) |

---

## 8. Current Restructuring Notes

The active codebase contains working event-specific pipelines that should not be renamed or merged during an emergency response cycle. After operations stabilize, the following specs should be formalized:

- **Event schema:** generic `hazard_type`, `analysis_units`, `assessment_forms`, `severity_policy`, and enabled `products`.
- **Assessment form mapping:** YAML/JSON mapping from KoBo/ODK headers to canonical fields.
- **Severity policy:** hazard-specific pillar weights, thresholds, confidence rules, and merge order.
- **Source document index:** title, source, date, URL, local path, disaster relevance, and citation notes for every SDR item.
- **Product contracts:** required inputs and outputs for workbook, GIS export, maps, affected-population scenarios, analytical report, and situation analysis.
- **Script classification:** production, diagnostic, test, deprecated, or one-off.
- **Dynamic event system:** automated cyclone event discovery, source ingestion, exposure harmonisation, initial impact, SDR/source indexing, mapping updates, and analysis packs are specified in `docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`.

Known inconsistencies to resolve after the current cycle:

- `data/SDR` and `data/sdr` both exist.
- `need-assessment` and `needs-assessment` both exist.
- Several report, IDA, and mapping modules duplicate concepts across Sinlaku and Maila.
- Many scripts still hardcode event slugs or geography.

---

## 9. Dynamic Event Target

The next target is a dynamic event system for new typhoons and cyclones. The repository should detect candidate events, harmonise identifiers across GDACS, ADAM, CHD, IBTrACS/ATCF/JTWC, GLIDE, and ReliefWeb, then run configured products without adding event-specific scripts.

The target product sequence is:

```text
event discovery
  -> source ingestion and SDR index
  -> storm identity harmonisation
  -> track and exposure harmonisation
  -> initial impact
  -> IDA/assessment when available
  -> severity and affected-population scenarios
  -> mapping
  -> analysis pack for OCHA RAG SA generation
```

The final SA narrative is out of scope for this repository. This repo should produce structured evidence packs, source text, citations, maps, and data gaps for the separate OCHA RAG system.
