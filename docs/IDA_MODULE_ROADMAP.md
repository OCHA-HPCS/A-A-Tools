# IDA Module — Roadmap & Specs

> Living document tracking the evolution of the IDA analysis pipeline.
> Last updated: 2026-04-23

## Assessment Methodology — MIRA Context

This IDA pipeline follows a **Multi-cluster/sector Initial Rapid Assessment (MIRA)**-aligned methodology. Key implications:

- **Single-record municipalities are expected and valid.** In rapid initial assessments, one IDA record per municipality is the standard data collection pattern, not a data quality concern.
- **Confidence reflects data sufficiency, not statistical significance.** Three tiers:
  - **High** — ≥2 records and ≥100 assessed population (corroborated data)
  - **Indicative** — ≥1 record and ≥50 assessed population (standard MIRA)
  - **Low** — below indicative thresholds (insufficient data)
- **Severity thresholds and weights are configurable** via `config/ida_severity_policy.json` so analysts can tune per-event without code changes.
- **IDA-derived severity is a cross-check only** — it does not overwrite SDR-assigned phases.

---

## Current State (v1)

### Pipeline Summary

```
KoBo CSV → load_ida() → P-code match → quality flags → multi-signal dedup
    → aggregation (deduplicated) → severity derivation → 13-sheet Excel workbook
```

### Module Layout (`scripts/ida/`)

| Module | Purpose |
|---|---|
| `core.py` | Constants, styles, helpers, data loading, quality flags |
| `severity.py` | JIAF severity derivation (6 pillars, weighted composite) |
| `dedup.py` | Multi-signal duplicate detection (GPS + date + name + fields) |
| `sheet_dashboard.py` | Sheet 1: KPIs, municipality pie, bar |
| `sheet_all_data.py` | Sheet 2: Full Sinlaku record dump |
| `sheet_detail.py` | Sheet 3: Field-level data with phase colouring |
| `sheet_coverage.py` | Sheet 4: P-code coverage gaps |
| `sheet_quality.py` | Sheet 5: Quality flags and flagged records |
| `sheet_housing.py` | Sheet 6: Housing damage breakdown |
| `sheet_wash.py` | Sheet 7: Water/sanitation/hygiene |
| `sheet_food.py` | Sheet 8: Food security & agriculture |
| `sheet_displacement.py` | Sheet 9: Displaced population |
| `sheet_health.py` | Sheet 10: Health & wellbeing |
| `sheet_crosstab.py` | Sheet 11: Cross tabulations |
| `sheet_severity.py` | Sheet 12: Severity derivation methodology |
| `sheet_metadata.py` | Sheet 13: Metadata & methodology |
| `sheet_satellite.py` | Sheet 14: Copernicus satellite damage comparison |
| `satellite.py` | Copernicus data loading, spatial join, aggregation |

### Severity Model

- 6 pillars: Housing (25%), Displacement (20%), WASH (20%), Food Security (15%), Health (10%), Mortality (10%)
- Each pillar scored 1–5 from IDA indicators using hardcoded thresholds
- Weighted composite → derived phase (clamped 1–5)
- Confidence: high (≥2 records & ≥100 pop), indicative (≥1 record & ≥50 pop), low (otherwise) — MIRA-aligned
- Thresholds and weights loaded from `config/ida_severity_policy.json` (falls back to built-in defaults)
- IDA-derived phase shown alongside SDR baseline as cross-check; SDR is **not** overwritten

### Deduplication Model (v2 — Phase 4 enhanced)

Multi-signal pairwise scoring within each municipality (configurable via `config/ida_severity_policy.json`):

| Signal | Weight | Logic |
|---|---|---|
| GPS proximity | 0.30 | Full weight if < 100m, 30% if < 500m; GPS must be in Chuuk bbox |
| Same assessment date | 0.10 | Exact date match |
| Village name similarity | 0.15 | Token overlap (normalised) |
| Numeric field match | 0.25 | 10 key fields compared; full weight if ≥ 80%, partial if ≥ 50% |
| Reporter identity | 0.20 | Same non-empty reporter field on both records |
| **Threshold** | **0.60** | Score above this → LIKELY_DUPLICATE |

Additional detection modes:
- **Temporal clustering:** 3+ records in same municipality within 24h → TEMPORAL_CLUSTER flag
- **Cross-municipality GPS:** Records in different municipalities < 50m apart → CROSS_MUNI_GPS flag

All weights, thresholds, and bounding box are configurable via `config/ida_severity_policy.json` `"dedup"` section.

Flagged duplicates are **excluded** from aggregation and severity computation, but remain visible in the Data Quality sheet.

### Quality Flags

| Flag | Severity | Description |
|---|---|---|
| DUPLICATE | Warning | Same municipality + village + date appears >1 time |
| LIKELY_DUPLICATE | Warning | Multi-signal scoring detected probable duplicate |
| PCODE_MISMATCH | Error | Municipality name not in COD-AB P-code list |
| PCODE_FUZZY | Info | Municipality matched via partial/fuzzy name |
| NO_DATE | Error | Assessment date is empty |
| LOW_SAMPLE_SIZE | Warning | Only one Sinlaku assessment for municipality |
| HIGH_POP_RATIO | Warning | Population/HH ratio > 15 |
| DEAD_GT_POP | Error | Deaths exceed reported population |
| DISP_GT_POP | Warning | Displaced exceeds reported population |
| DISP_HH_GT_HH | Warning | Displaced households exceed total households |
| HOUSES_GT_3xHH | Warning | Total houses > 3× households |
| FEMALE_GT_POP | Error | Female count exceeds reported population |
| MALE_GT_POP | Error | Male count exceeds reported population |
| GENDER_SUM_MISMATCH | Info | Female + Male ≠ Population (diff > 2) |
| MISSING_CORE_TOTALS | Warning | Population or households value missing |
| GPS_MISSING | Info | No GPS coordinates recorded |
| GPS_BOGUS | Error | GPS coordinates outside Chuuk bounding box |
| TEMPORAL_CLUSTER | Warning | 3+ records from same municipality within 24h window |
| CROSS_MUNI_GPS | Warning | Record GPS within 50m of record in different municipality |

---

## Roadmap

### Phase 2 — Configurable Severity Thresholds ✅ COMPLETE

**Goal:** Replace hardcoded pillar thresholds and weights with a JSON policy file.

**Why:** Thresholds may need tuning per-event or per-context. Hardcoded values prevent rapid adjustment by analysts who don't read Python.

**Implementation:**

- `config/ida_severity_policy.json` — configurable weights, thresholds, MIRA confidence tiers
- `severity.py` loads policy at startup via `_load_policy()`, falls back to built-in defaults if missing
- All 6 scoring functions use `_pct_score()`/`_rate_score()` generic threshold lookups
- Confidence tiers: high/indicative/low (MIRA-aligned)
- `sev_results` dict now includes `"notes"` list field

### Phase 3 — Confidence-Weighted Dashboards ✅ COMPLETE

**Goal:** Visually de-emphasise low-confidence municipalities so analysts focus on well-evidenced data.

**Implementation:**

- Dashboard (Sheet 1): Confidence column added to municipality records + detail tables; low-confidence rows greyed + italic, indicative rows lighter text
- Cross Tabulations (Sheet 11): Confidence column added to municipality pivot; same styling
- Severity Derivation (Sheet 12): Updated methodology text for MIRA context; notes use `sr["notes"]` list; row styling by confidence tier
- All three sheets accept `sev_results` parameter from orchestrator

### Phase 4 — Enhanced Municipality-Level Deduplication ✅ COMPLETE

**Goal:** Extend deduplication heuristics beyond pairwise scoring with configurable weights.

**Implementation:**

- **5-signal scoring model:** GPS proximity + date + village name + numeric fields + **reporter identity** (new). Weights configurable via `config/ida_severity_policy.json` `"dedup"` section.
- **Temporal clustering:** Flags 3+ records from same municipality within 24h window as `TEMPORAL_CLUSTER`. Window size and minimum cluster size configurable.
- **Cross-municipality GPS:** Flags records in *different* municipalities with GPS < 50m apart as `CROSS_MUNI_GPS`. Threshold configurable.
- **Reporter-based signal:** Same `reporter` field on two records adds 0.20 to duplicate score.
- **Configurable thresholds:** All weights (`gps`, `date`, `village`, `numeric`, `reporter`), distance thresholds (`gps_close_m`, `gps_far_m`), numeric match levels (`numeric_high`, `numeric_partial`), and bounding box are loaded from policy JSON at module init with built-in fallback defaults.
- **New functions:** `detect_temporal_clusters()`, `detect_cross_municipality_gps()`, `_reporter_match()`, `_load_dedup_policy()`.
- **Orchestrator updated:** `analyze_ida.py` calls all three detection functions and prints cluster/cross-muni diagnostics.

### Phase 5 — Copernicus Satellite Data Triangulation ✅ COMPLETE

**Goal:** Integrate Copernicus EMS satellite damage grading to triangulate IDA self-reported damage.

**Implementation:**

- **New module `ida/satellite.py`:** Loads processed Copernicus builtup damage CSV, performs spatial join to ADM2 municipality boundaries (via geopandas point-in-polygon), aggregates damage by municipality, builds IDA vs satellite comparison table.
- **Spatial join:** 413 satellite points → 406 matched to 5 municipalities (Fefen, Weno, Tonoas, Uman, Parem); 7 coastal/reef edge cases unmatched (expected).
- **Divergence detection:** Flags municipalities where IDA and satellite destroyed counts differ by >3x as `DIVERGENT`.
- **New sheet `ida/sheet_satellite.py`:** "Satellite Comparison" (Sheet 14) with KPI summary, comparison table (IDA records/pop/destroyed vs satellite total/destroyed/damaged/possibly damaged), divergence flags, confidence styling, bar chart, methodology notes.
- **Orchestrator integration:** `analyze_ida.py` loads satellite data, runs spatial join, builds comparison, and generates sheet 14.
- **Graceful fallback:** If satellite data or geopandas not available, sheet is simply skipped.

---

## Test Coverage

| Test file | Focus |
|---|---|
| `test_analyze_ida.py` | End-to-end: data loading, categorisation, P-code matching, aggregation, 14-sheet Excel output (85 tests) |
| `test_ida_module.py` | Unit: severity confidence, quality flags, dedup scoring, GPS validation, pipeline integrity (19 tests) |
| `test_phase4_phase5.py` | Phase 4+5: reporter dedup, temporal clusters, cross-muni GPS, policy loading, satellite loading, spatial join, aggregation, comparison, sheet generation, edge cases (93 tests) |
| `test_copernicus.py` | Copernicus EMS data processing pipeline (62 tests) |

Current: **197 tests passing** across `test_analyze_ida.py`, `test_ida_module.py`, `test_phase4_phase5.py`
