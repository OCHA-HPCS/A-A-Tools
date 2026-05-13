# IDA Solomon Islands — Analysis Methodology

## 1. Overview

This document describes the methodology used for the Initial Damage Assessment (IDA) analysis of Tropical Cyclone Maila's impact on the Solomon Islands. The analysis processes KoboToolbox field data from community-level and household-level assessments, producing severity scores, aggregated statistics, and Excel/Word reporting products.

**Event**: TC Maila (WX042603), Category 4, April 4–11, 2026  
**Affected territories**: Solomon Islands (primary), PNG, AUS  
**Data collection period**: April 16 – ongoing (daily Kobo submissions)  
**Assessment form**: Initial Damage Assessment — WX042603 TC Maila  
**Data source**: KoboToolbox (eu.kobotoolbox.org), NDMO Solomon Islands

---

## 2. Data Collection Design

### 2.1 Dual Assessment Approach

The IDA form supports two assessment types collected simultaneously:

| Type | Unit | Purpose | Records per village |
|------|------|---------|---------------------|
| **Community Assessment** | Village | Rapid census-style overview of entire village impact | 1 per village |
| **Household Assessment** | Household | Detailed sectoral impact interview per household | Multiple (sample) |

**Key distinction**: A community assessment reports village-wide totals (population, all houses, all damage). A household assessment reports data for a single family unit.

### 2.2 Geographic Hierarchy

```
Solomon Islands (ADM0: SLB)
  └── Province (ADM1): Choiseul, Western, Isabel
       └── Constituency (ADM2): 12 assessed
            └── Ward (ADM3): 29 assessed
                 └── Village: 777+ assessed
```

### 2.3 Form Structure

**Geography & Metadata** (Q1–Q5):
- Location affected status, assessment type
- Province / Constituency / Ward / Village
- GPS coordinates (community-level and household-level)
- Assessor and focal point details

**Community-Level Sections** (Q6–Q25):
- Q6–Q8: Population, households, dwelling houses (with age/gender breakdown)
- Q9: Human impact — injured, missing, deceased by gender
- Q10: Housing damage — four levels: minor, moderate, significant, destroyed
- Q11–Q13: Kitchen damage, evacuation centres
- Q14–Q20: Infrastructure — schools, health facilities, roads, churches, wharves, water, bridges
- Q21–Q25: Livelihoods — food gardens, livestock, cash crops, fisheries, services access matrix

**Household-Level Sections** (Q9–Q49):
- Demographics, disability, pregnant/breastfeeding
- Food security & income
- Health, WASH, Education, Protection
- Relief received and providers

---

## 3. Data Processing Pipeline

### 3.1 Download & Ingestion

1. **API Export**: Kobo CSV export (semicolon-delimited, all versions, labels)
2. **Column Remapping**: 179 KoBo header substrings → standardized internal field names
3. **Filtering**: Only `affected=Yes` records; discard test/dummy submissions before April 16, 2026
4. **HH Translation**: Household records get population derived from age/sex breakdown; damage mapped from categorical text to numeric counts

### 3.2 Deduplication (Type-Aware)

The dedup algorithm applies different strategies per assessment type:

**Community–Community** (threshold: 0.60):
- Same ward + same village name = strong signal (0.50 score)
- GPS proximity (<100m), same date, numeric field match
- Purpose: catch re-submissions of the same village assessment

**Household–Household** (threshold: 0.85):
- GPS very close (<30m) + high numeric match (>80%) required
- Same date only contributes if GPS already close
- Village name is NOT a dedup signal (multiple HH per village is expected)
- Purpose: catch same-household submitted twice, not different households

**Community–Household**: Never flagged (different data granularity)

### 3.3 Aggregation (Community-First, No Double-Counting)

For each ward+village combination:

1. **If community record exists**: Use community figures for population, households, houses, and damage totals (these are village-wide figures that encompass all households)
2. **If HH-only village**: Sum individual household populations and damage
3. **Casualties in overlapping villages**: If community record reports zero casualties, add HH-reported casualties; otherwise use community figure (conservative approach)
4. **Duplicate exclusion**: Records flagged `is_duplicate=True` are excluded before aggregation

---

## 4. Severity Scoring

### 4.1 Framework

Solomon Islands–adapted JIAF (Joint Intersectoral Analysis Framework) using 6 pillars with field-data indicators:

| Pillar | Weight | Indicator |
|--------|--------|-----------|
| Housing | 0.25 | % houses significantly damaged or destroyed |
| Services Access | 0.20 | % communities with severe/moderate service access issues |
| Food Security | 0.15 | Composite food garden damage + food service access |
| Health | 0.15 | Composite health facility status + health service access |
| Infrastructure | 0.15 | % infrastructure destroyed or inaccessible |
| Mortality | 0.10 | Deaths + missing per 1,000 population |

### 4.2 Phase Assignment

Each pillar is scored 1–5 using percentage thresholds:

| Phase | Label | Threshold (Housing example) |
|-------|-------|---------------------------|
| Phase 1 | Minimal | <5% damaged |
| Phase 2 | Low impact | 5–25% |
| Phase 3 | Moderate impact | 25–50% |
| Phase 4 | High impact | 50–80% |
| Phase 5 | Critical | >80% |

**Final ward severity** = weighted average of pillar scores, mapped to phase 1–5.

### 4.3 Confidence Classification

| Level | Criteria |
|-------|----------|
| **High** | ≥5 records AND ≥500 population in ward |
| **Indicative** | ≥2 records AND ≥100 population |
| **Low** | Below indicative thresholds |

---

## 5. Quality Assurance

### 5.1 Automated Quality Flags

Applied to every record before analysis:

| Flag | Condition |
|------|-----------|
| `NO_DATE` | Assessment date is empty |
| `LOW_SAMPLE_SIZE` | Only 1 assessment for the entire ward |
| `HIGH_POP_RATIO` | Population/HH ratio >15 |
| `DEAD_GT_POP` | Deaths exceed reported population |
| `HOUSES_GT_3xHH` | Total houses > 3× households |
| `GENDER_SUM_MISMATCH` | Female + male ≠ population (diff > 2) |
| `MISSING_CORE_TOTALS` | Population or households value missing |
| `GPS_MISSING` | No GPS coordinates recorded |
| `GPS_BOGUS` | GPS outside Solomon Islands bounding box (-13 to -4 lat, 155 to 170 lon) |

### 5.2 GPS Validation

Solomon Islands bounding box: lat [-13.0, -4.0], lon [155.0, 170.0]. Records outside this box are flagged but not excluded (may be legitimate outer islands).

---

## 6. Output Products

### 6.1 Excel Workbook (18+ sheets)

| Sheet | Content |
|-------|---------|
| Dashboard | KPIs, geographic summary, impact overview |
| IDA All Data | Full record table with autofilter |
| Demographics | Population pyramid by age/gender |
| Shelter & NFI | Housing damage, kitchen, evacuation |
| WASH Analysis | Water, sanitation, hygiene access |
| Food Security | Garden damage, livelihoods, food access |
| Health & Nutrition | Casualties, facility status |
| Education | School functionality, barriers |
| Protection & Security | Safety perceptions |
| Infrastructure | Roads, bridges, wharves, services matrix |
| Relief & Assistance | Aid tracking, provider analysis |
| Severity Derivation | Pillar scores, phase assignment, confidence |
| Cross-Dimensional Summary | Multi-sector ward aggregates |
| Metadata & Methodology | Data source, limitations |
| Field Definitions | Data dictionary |
| Data Quality | Flags, dedup, confidence breakdown |
| Dashboard-{Province} | Province-specific dashboards |
| Dashboard-All | Consolidated multi-province view |

### 6.2 GIS Export

Standalone PowerBI-ready Excel file with coordinates, P-codes, and administrative boundaries for spatial visualization.

### 6.3 Word Report

OCHA-branded analytical report with:
- Severity choropleths embedded
- Storm track maps
- Sectoral analysis with charts
- Key findings narrative

---

## 7. Limitations & Caveats

1. **Non-probability sampling**: Household assessments are convenience samples, not random
2. **Community assessments rely on focal point estimates**: Population and damage figures are reported by village leaders, not independently verified
3. **Temporal bias**: Some villages assessed early (pre-peak submissions), conditions may have changed
4. **Geographic coverage gaps**: Not all affected wards have data; some wards have only 1–4 records
5. **GPS accuracy**: Field GPS may be imprecise; some assessors may record approximate village centre rather than specific household location
6. **HH-Community overlap**: In villages with both assessment types, the community record's population figure is used (avoids double-counting) but may not perfectly reflect the sampled households' representativeness
