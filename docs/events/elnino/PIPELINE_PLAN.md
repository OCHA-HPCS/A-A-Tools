# El Niño Analysis Pipeline — OCHA ROAP

## Overview

Regional analysis pipeline for OCHA Regional Office for Asia and the Pacific (ROAP) El Niño / La Niña humanitarian impact assessment covering 21 countries.

**Scope:** ROAP-21 countries (primary focus), with 27 Asia-Pacific countries as extended dataset.

**Output:** Branded OCHA Word document matching existing ROAP report template, with maps, charts, and data-driven country briefs.

---

## Country Scope

### ROAP-21 (Primary — Report Focus)

| # | ISO3 | Country | Sub-region |
|---|------|---------|------------|
| 1 | AFG | Afghanistan | South Asia |
| 2 | BGD | Bangladesh | South Asia |
| 3 | BTN | Bhutan | South Asia |
| 4 | KHM | Cambodia | Southeast Asia |
| 5 | CHN | China | East Asia |
| 6 | IND | India | South Asia |
| 7 | IDN | Indonesia | Southeast Asia |
| 8 | JPN | Japan | East Asia |
| 9 | LAO | Lao PDR | Southeast Asia |
| 10 | MYS | Malaysia | Southeast Asia |
| 11 | MDV | Maldives | South Asia |
| 12 | MNG | Mongolia | East Asia |
| 13 | MMR | Myanmar | Southeast Asia |
| 14 | NPL | Nepal | South Asia |
| 15 | PAK | Pakistan | South Asia |
| 16 | PHL | Philippines | Southeast Asia |
| 17 | PRK | DPRK (North Korea) | East Asia |
| 18 | LKA | Sri Lanka | South Asia |
| 19 | THA | Thailand | Southeast Asia |
| 20 | TLS | Timor-Leste | Southeast Asia |
| 21 | VNM | Viet Nam | Southeast Asia |

### Pacific Islands (Extended — 15 countries, retained for reference)

FJI, PNG, SLB, VUT, WSM, TON, KIR, TUV, MHL, FSM, PLW, NRU, COK, NIU, TKL

---

## Report Structure (Target)

Aligned with OCHA ROAP "El Niño / La Niña Response Monthly Update" format:

```
1. Cover Page
   - OCHA ROAP logo + partner logos
   - Title: "El Niño Humanitarian Impact Analysis — Asia-Pacific"
   - Date, version

2. Executive Summary / Key Messages (1 page)
   - 3-5 bullet key findings
   - Regional risk snapshot table

3. ENSO Forecast & Climate Outlook
   - Current ENSO state (ONI value, phase determination)
   - IRI probabilistic forecast (chart)
   - SST anomaly map (regional)
   - Rainfall outlook / anomaly maps

4. Regional Humanitarian Impact Overview
   - MAP: Regional risk/vulnerability overview (21 countries)
   - TABLE: Country-level summary (population, risk score, key impacts)
   - Composite Risk Score methodology note

5. Country-by-Country Analysis (21 countries × ~½ page each)
   - Risk indicators (traffic-light)
   - Key impacts (drought/flood/food security)
   - Population at risk
   - Response status / anticipatory action

6. Sector Analysis (cross-cutting)
   - Food Security & Agriculture
   - WASH / Water Scarcity
   - Health (vector-borne disease, malnutrition)
   - Displacement & Shelter

7. Funding & Response
   - CERF allocations
   - Flash Appeal status
   - Anticipatory Action triggers activated

8. Data Sources & Methodology
   - Data sources table
   - Scoring methodology
   - Limitations & caveats
```

---

## Pipeline Architecture

```
scripts/elnino/
├── __init__.py
├── core.py                  # Config: ROAP-21 + Pacific-15, paths, search terms
│
│ ── DATA ACQUISITION ──
├── download_cod.py          # HDX COD-AB (boundaries) + COD-PS (population)
├── download_reliefweb.py    # ReliefWeb PDF reports by keyword
├── download_climate.py      # NOAA ENSO datasets (ONI, SOI, SST, forecasts)
├── download_boundaries.py   # geoBoundaries fallback (superseded by COD)
│
│ ── DATA PROCESSING ──
├── extract_sources.py       # Parse PDFs → source registry (orgs, URLs, datasets)
├── build_profiles.py        # Country profiles (restcountries + World Bank + INFORM)
├── analyze_enso.py          # Parse ONI/SOI → ENSO state + forecast + timeline ✅
├── score_countries.py       # Composite risk scoring (4-component formula) ✅
├── build_country_briefs.py  # Per-country impact summaries from all data sources
│
│ ── OUTPUT GENERATION ──
├── generate_maps.py         # Regional choropleth + country risk maps (.shp/.geojson) ✅
├── generate_charts.py       # ENSO timeline, risk matrix, sector charts ✅
├── export_roap_report.py    # Final DOCX assembly (OCHA-branded) ✅
│
│ ── DOCUMENT INTELLIGENCE ──
├── extract_content.py       # PDF text extraction + GPT-4o structured parsing ✅
├── graph_index.py           # [DEPRECATED] Basic document-to-country/sector graph
├── graph_rag.py             # Enhanced Graph-RAG: PPR, communities, multi-hop ✅ (NEW)
├── query_facts.py           # Retrieve facts via dict lookup + Graph-RAG ✅
│
│ ── UTILITIES ──
├── _test_hdx_avail.py      # HDX availability checker (utility)
│
tests/
├── test_elnino_pipeline.py  # 109 tests (core pipeline) ✅
└── test_elnino_maps_charts.py # 24 tests (maps + charts) ✅
```

---

## Data Sources

| Source | Type | API/URL | Status |
|--------|------|---------|--------|
| HDX COD-AB | Admin boundaries (SHP) | `data.humdata.org/api/3/action/package_show?id=cod-ab-{iso3}` | ✅ 27 done |
| HDX COD-PS | Population statistics | `data.humdata.org/api/3/action/package_show?id=cod-ps-{iso3}` | ✅ 22 done |
| geoBoundaries | Boundary fallback | `geoboundaries.org/api/current/gbOpen/{iso3}/{level}/` | ✅ Fallback |
| NOAA/CPC | ENSO climate data | Multiple (ONI, SOI, SST, MEI, IRI) | ✅ 10 datasets |
| ReliefWeb | Reports/PDFs | `api.reliefweb.int/v2/reports` | ✅ 100+ reports |
| restcountries.com | Country metadata | `restcountries.com/v3.1/alpha?codes=` | ✅ 27 profiles |
| World Bank | Economic indicators | `api.worldbank.org/v2/country/{codes}/indicator/` | ✅ GDP, Ag% |
| INFORM Risk Index | Risk/vulnerability | Embedded scores (2024) | ✅ Embedded |
| OpenAI GPT-4o | Content extraction + structured data | `api.openai.com/v1/` | ✅ Key configured |

---

## Scoring Framework

### Composite El Niño Risk Score

```
Country Risk = (INFORM_Risk × 0.30) + (El_Nino_Exposure × 0.35) + (Ag_Dependence × 0.20) + (Historical_Impact × 0.15)
```

**Components:**

1. **INFORM Risk (0-10)** — Existing index: hazard + vulnerability + lack of coping capacity
2. **El Niño Exposure (0-10)** — Based on:
   - Historical El Niño correlation with drought/flood
   - Geographic position (equatorial proximity, ENSO teleconnection strength)
   - Coastal vs inland exposure
3. **Agriculture Dependence (0-10)** — % GDP from agriculture, % workforce, food import dependency
4. **Historical Impact (0-10)** — EM-DAT / past El Niño events (2015-16, 2023-24)

### Severity Classification

| Score | Level | Label | Action |
|-------|-------|-------|--------|
| 8.0-10 | 5 | Critical | Immediate response |
| 6.0-7.9 | 4 | Severe | Enhanced monitoring + preparedness |
| 4.0-5.9 | 3 | Moderate | Standard monitoring |
| 2.0-3.9 | 2 | Low | Awareness |
| 0-1.9 | 1 | Minimal | No action needed |

---

## Document Intelligence & Data Extraction

### Purpose
Extract qualitative narratives and quantitative data from downloaded PDFs, combine with API-sourced quantitative data, and merge all into structured report content.

### Data Layers

| Layer | Source | Type | Examples |
|-------|--------|------|----------|
| Qualitative text | PDFs (ReliefWeb reports) | Narrative | Situation descriptions, impact analysis, response context |
| Quantitative (PDFs) | PDFs (tables, figures, text) | Numbers | Affected population, damage %, food insecurity rates |
| Quantitative (APIs) | World Bank, NOAA, INFORM, COD-PS | Structured | GDP, population, ONI index, INFORM scores |

### Architecture
```
                    ┌─────────────────────────────────────────┐
                    │         DOCUMENT INTELLIGENCE           │
                    │                                         │
  ReliefWeb PDFs ──→│  PyMuPDF text extraction                │
                    │  GPT-4o structured extraction            │
                    │    → qualitative summaries (per country) │
                    │    → quantitative facts (numbers/tables) │
                    └────────────────┬────────────────────────┘
                                     │
                    ┌────────────────▼────────────────────────┐
                    │         DATA STORE (SQLite/JSON)         │
                    │                                         │
                    │  Indexed by: country × sector × indicator│
                    │                                         │
                    │  qualitative_facts:                      │
                    │    {country, sector, text, source, date} │
                    │                                         │
                    │  quantitative_facts:                     │
                    │    {country, indicator, value, unit,      │
                    │     source, date, confidence}            │
                    └────────────────┬────────────────────────┘
                                     │
  API Data ─────────────────────────→│
    World Bank (GDP, Ag%)            │
    NOAA (ONI, SOI, SST)            │
    INFORM (risk scores)             │
    COD-PS (population)              │
                                     │
                    ┌────────────────▼────────────────────────┐
                    │         REPORT ASSEMBLY                  │
                    │                                         │
                    │  Per country: merge qualitative +        │
                    │  quantitative into structured brief      │
                    │                                         │
                    │  Cross-cutting: sector analysis from     │
                    │  aggregated facts across countries       │
                    └─────────────────────────────────────────┘
```

### Extraction Pipeline

1. **PDF text extraction** — PyMuPDF (`fitz`) full-text + page-level chunking
2. **LLM structured extraction** — GPT-4o with prompts to extract:
   - Country-tagged qualitative summaries
   - Quantitative facts (affected population, damage figures, food prices, etc.)
   - Table data (parse tables into structured rows)
3. **API data integration** — merge with existing structured data:
   - Population (COD-PS), GDP (World Bank), INFORM scores, ENSO indices
4. **Graph index** — document-to-country/sector links for multi-hop retrieval
   (which documents mention which countries × which sectors)
5. **Report query** — retrieve all facts for a given country or sector,
   ranked by recency and source authority

### Why Graph (Not Just Similarity)
Previous experience showed vector similarity alone produces poor retrieval for this domain.
Graph structure captures:
- Document → mentions → Country relationships
- Document → covers → Sector relationships
- Indicator → measured_in → Country × time relationships
- Navigating "all documents about PHL food security" is a graph traversal, not a similarity search

**Validated in Phase 5:** Enhanced Graph-RAG with PPR retrieval (119 nodes, 720 edges,
24 communities) outperforms raw dict lookup by surfacing cross-entity connections and
providing confidence-weighted ranking. See `scripts/elnino/graph_rag.py`.

---

## Template & Branding

### OCHA Brand Elements
- **Primary color:** OCHA Blue `#009EDB`
- **Font:** Roboto (fallback: Calibri)
- **Logo:** OCHA ROAP horizontal logo (header)
- **Page:** A4, portrait, 2cm margins
- **Headers/Footers:** Page numbers, document title, date

### Word Template Strategy
1. Create `templates/ocha_roap_elnino.docx` base template with:
   - Pre-set styles (Heading 1-3, Body, Caption, Source)
   - Header with OCHA logo
   - Footer with page numbers
   - Cover page layout
2. Use `python-docx` `Document('template.docx')` to populate
3. Insert charts/maps as inline images with captions

---

## Implementation Roadmap

### Phase 1: Data Foundation ✅ COMPLETE
- [x] Core config & paths
- [x] Climate data download (10 NOAA datasets)
- [x] ReliefWeb report download (100+ reports)
- [x] Source extraction from PDFs
- [x] COD-AB/PS download (27 countries)
- [x] Country profiles (27 countries)
- [x] **Update core.py with ROAP-21 scope** (21 ROAP + 15 Pacific = 36 countries)
- [ ] Download COD for 9 missing ROAP countries
- [ ] Rebuild profiles for all ROAP-21 + Pacific

### Phase 2: Analysis Framework ✅ COMPLETE
- [x] ENSO analysis module (`analyze_enso.py` — parses ONI/SOI → state + forecast + historical events)
- [x] Country risk scoring (`score_countries.py` — composite formula: INFORM×0.30 + Exposure×0.35 + Ag×0.20 + Historical×0.15)
- [x] Country brief builder (`build_profiles.py` — aggregates all data per country)
- [x] Sector cross-cutting analysis (via `query_facts.py` + `graph_rag.py` global queries)

### Phase 3: Output Generation ✅ COMPLETE
- [x] Map generation (`generate_maps.py` — regional choropleth + 21 country risk maps, supports .shp + .geojson)
- [x] Chart generation (`generate_charts.py` — ENSO timeline, risk matrix, sector impacts, score components)
- [x] DOCX report creation (`export_roap_report.py` — OCHA-branded A4, blue #009EDB, styled sections)
- [x] Report assembly pipeline (title page → executive summary → ENSO → scoring → country profiles → sector analysis → recommendations → methodology annex)

### Phase 4: Document Intelligence ✅ COMPLETE
- [x] PDF content extraction module (`extract_content.py` — PyMuPDF text + page chunking)
- [x] LLM structured extraction (GPT-4o: qualitative findings + quantitative facts → JSON)
- [x] Data store (`fact_store.json` — 144 facts, 31 findings from 13 PDFs, indexed by country × sector)
- [x] Graph index (`graph_index.py` — basic document→country/sector links; now deprecated)
- [x] Report query interface (`query_facts.py` — retrieve all facts for country or sector)

### Phase 5: Enhanced Graph-RAG ✅ COMPLETE (NEW)
- [x] Personalized PageRank retrieval (`graph_rag.py` — HippoRAG-inspired PPR from query entity)
- [x] Community detection (Louvain-inspired 3-level hierarchy: country → sector → global)
- [x] Multi-hop traversal (BFS path discovery between entities, 2-3 hops)
- [x] Typed entity relationships (`causes`, `affects`, `mitigates`, `co_mentioned`, `subsector_of`)
- [x] Dual-mode query (local PPR + global community + hybrid)
- [x] Confidence-weighted ranking (PPR score × fact confidence × severity)
- [x] Incremental update support (add new facts without full rebuild)
- [x] Report generator integration (PPR-ranked facts for profiles, community summaries for sectors)
- [x] Old `graph_index.py` deprecated with compatibility shim

### Phase 6: Testing & Hardening ✅ COMPLETE
- [x] 133 unit tests passing (9.4s)
- [x] Covers: ONI/SOI parsing, ENSO state determination, historical events, scoring, fact querying, graph index, Graph-RAG (PPR, communities, multi-hop, incremental), content extraction, core config, pipeline contracts, map generation, chart generation
- [x] 5 bugs fixed (peak_year, resource leak, dead code, unsafe float, template placeholder)
- [x] Lazy fitz import (tests work without PyMuPDF installed)
- [x] Matplotlib Agg backend (headless rendering, no Tk/display dependency)
- [x] Windows console Unicode fix (ASCII status output)

### Remaining Work
- [ ] Download COD boundaries for 9 missing ROAP countries
- [ ] Rebuild profiles for full ROAP-21 + Pacific-15
- [ ] LLM-powered community summaries (optional, costs tokens)

---

## Running the Pipeline

```bash
# Phase 1: Data acquisition
python scripts/elnino/download_climate.py
python scripts/elnino/download_reliefweb.py
python scripts/elnino/download_cod.py --type both
python scripts/elnino/build_profiles.py
python scripts/elnino/extract_sources.py

# Phase 2: Analysis
python scripts/elnino/analyze_enso.py
python scripts/elnino/score_countries.py

# Phase 4: Document Intelligence
python scripts/elnino/extract_content.py          # PDF → facts (requires PyMuPDF + OpenAI key)

# Phase 5: Graph-RAG
python -m scripts.elnino.graph_rag --build        # Build enhanced graph (PPR, communities)
python -m scripts.elnino.graph_rag --query PHL    # Query with PPR-ranked retrieval
python -m scripts.elnino.graph_rag --query PHL --mode global   # Community-level
python -m scripts.elnino.graph_rag --query PHL --target food_security --mode multihop  # Multi-hop

# Phase 3: Output generation
python scripts/elnino/generate_charts.py          # ENSO timeline, risk matrix, sectors, components
python scripts/elnino/generate_maps.py            # Regional choropleth + 21 country maps
python scripts/elnino/generate_maps.py --country PHL  # Single country map
python scripts/elnino/export_roap_report.py       # Generates OCHA-branded DOCX

# Query interface (all modes)
python scripts/elnino/query_facts.py PHL                     # Dict lookup
python scripts/elnino/query_facts.py --graph PHL             # Graph-RAG local (PPR)
python scripts/elnino/query_facts.py --graph PHL --mode global  # Community-level
python scripts/elnino/query_facts.py --graph PHL --hop food_security  # Multi-hop
python scripts/elnino/query_facts.py --stats                 # Graph statistics

# Tests
python -m pytest tests/test_elnino_pipeline.py tests/test_elnino_maps_charts.py -v  # 133 tests
```

---

## File Outputs

```
output/elnino/asia-pacific/
├── maps/
│   ├── regional_risk_overview.png             ✅
│   └── country/{ISO3}_risk.png (×21)          ✅
├── charts/
│   ├── enso_timeline.png                      ✅
│   ├── risk_matrix.png                        ✅
│   ├── sector_impacts.png                     ✅
│   └── score_components.png                   ✅
├── reports/
│   └── OCHA_ROAP_ElNino_Analysis_{date}.docx  ✅
└── data/
    ├── enso_analysis.json                     ✅ (ENSO state, timeline, forecast)
    ├── country_scores.json                    ✅ (21 countries scored + ranked)
    ├── fact_store.json                        ✅ (144 facts, 31 findings, indexed)
    ├── graph_index.json                       ✅ (119 nodes, 144 edges — legacy)
    └── graph_rag.json                         ✅ (119 nodes, 720 edges, 24 communities — enhanced)
```

---

## Graph-RAG Architecture (Phase 5)

Built from research of 12 leading repositories (Microsoft GraphRAG, LightRAG, HippoRAG,
fast-graphrag, nano-graphrag, KAG, RAPTOR, GLiNER, neo4j-labs/llm-graph-builder, LlamaIndex).

```
                    ┌─────────────────────────────────────────┐
                    │         ENHANCED GRAPH-RAG              │
                    │         (graph_rag.py)                  │
                    │                                         │
  fact_store.json ──→  1. Entity Graph Build                  │
                    │     Document → Country → Sector → Ind.  │
                    │                                         │
                    │  2. Relationship Inference               │
                    │     co_mentioned, causes, affects,       │
                    │     mitigates, subsector_of              │
                    │                                         │
                    │  3. Community Detection (Louvain)        │
                    │     Level 0: Country clusters            │
                    │     Level 1: Sector clusters             │
                    │     Level 2: Global                      │
                    │                                         │
                    │  4. PageRank (dangling-node aware)       │
                    │                                         │
                    │  5. Query Modes:                         │
                    │     • Local: PPR from entity → ranked    │
                    │     • Global: Community summaries        │
                    │     • Hybrid: Local + Global merged      │
                    │     • Multi-hop: BFS path discovery      │
                    └────────────────┬────────────────────────┘
                                     │
                    ┌────────────────▼────────────────────────┐
                    │         REPORT ASSEMBLY                  │
                    │         (export_roap_report.py)          │
                    │                                         │
                    │  Country profiles: PPR-ranked facts      │
                    │  Sector analysis: Community summaries    │
                    │  Cross-refs: Related entities by graph   │
                    └─────────────────────────────────────────┘
```

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| JSON-only storage (no Neo4j/vector DB) | Pipeline runs offline, <200 nodes, no external dependencies |
| Personalized PageRank for retrieval | Outperforms similarity search for structured humanitarian data (HippoRAG finding) |
| Louvain-inspired communities | Enables executive-level global queries without expensive LLM summarization |
| Incremental updates | New documents can be added without full graph rebuild |
| Typed relationships | Domain-specific edges (causes/affects/mitigates) enable semantic traversal |
| Backward-compatible `query_facts.py` | Old dict-lookup API still works; graph features are opt-in |
