# IDA Module Specification — Solomon Islands (ida_maila)

## 1. Module Overview

| Property | Value |
|----------|-------|
| Package | `scripts/ida_maila/` |
| Entry point | `scripts/analyze_ida_maila.py` |
| Event | TC Maila (WX042603), Solomon Islands |
| Data source | KoboToolbox (eu.kobotoolbox.org) |
| Output | Multi-sheet Excel workbook + GIS export + province workbooks |
| Dependencies | openpyxl, python-dotenv |

---

## 2. Module Structure

```
scripts/ida_maila/
├── __init__.py              # Package exports
├── core.py                  # Constants, column mapping, load_ida(), aggregation
├── dedup.py                 # Type-aware duplicate detection (Community vs HH)
├── quality.py               # Record-level quality flags
├── severity.py              # JIAF 6-pillar severity scoring
├── tracking.py              # Pipeline run tracking (ida_tracking.json)
├── sheet_dashboard.py       # KPIs, geographic summary
├── sheet_all_data.py        # Full record dump
├── sheet_demographics.py    # Population pyramid
├── sheet_shelter.py         # Housing damage, evacuation
├── sheet_wash.py            # Water, sanitation, hygiene
├── sheet_food.py            # Food gardens, livelihoods
├── sheet_health.py          # Casualties, facility status
├── sheet_education.py       # School functionality
├── sheet_protection.py      # Safety perceptions
├── sheet_infrastructure.py  # Roads, bridges, services
├── sheet_relief.py          # Aid received, providers
├── sheet_severity.py        # Severity derivation table
├── sheet_crosstab.py        # Cross-dimensional aggregates
├── sheet_quality.py         # Quality flags, dedup results
├── sheet_metadata.py        # Methodology notes
├── sheet_field_definitions.py # Data dictionary
├── sheet_gis.py             # GIS/PowerBI export
└── sheet_province_dashboard.py # Per-province tabs
```

---

## 3. Core Functions API

### `core.py`

| Function | Signature | Purpose |
|----------|-----------|---------|
| `load_ida()` | `() -> list[dict]` | Load CSV, remap columns, filter, translate HH records |
| `aggregate_by_ward(recs)` | `(list[dict]) -> dict[str, dict]` | Ward-level aggregation with Community/HH awareness |
| `compute_totals(recs)` | `(list[dict]) -> dict` | Event-wide totals (delegates to aggregate_by_ward) |
| `remap_columns()` | `() -> None` | Auto-detect column indices from CSV header |
| `si(val)` | `(str) -> int|None` | Safe int parse |
| `sf(val)` | `(str) -> float|None` | Safe float parse |

### `dedup.py`

| Function | Signature | Purpose |
|----------|-----------|---------|
| `detect_duplicates(records)` | `(list[dict]) -> list[tuple]` | Type-aware pairwise duplicate scoring |

### `quality.py`

| Function | Signature | Purpose |
|----------|-----------|---------|
| `apply_quality_flags(records)` | `(list[dict]) -> Counter` | Apply 13 quality flags in-place, return ward counts |

### `severity.py`

| Function | Signature | Purpose |
|----------|-----------|---------|
| `compute_severity(recs)` | `(list[dict]) -> dict[str, dict]` | Ward-level 6-pillar severity scoring |

### `tracking.py`

| Function | Signature | Purpose |
|----------|-----------|---------|
| `record_run(recs, ward_agg, totals, sev_results)` | `(...) -> dict|None` | Append run snapshot, return deltas |

---

## 4. Data Flow

```
KoboToolbox API
    │
    ▼ download_kobo.py (--sharepoint)
CSV File (semicolon-delimited, ~330 columns)
    │
    ▼ core.load_ida()
    ├── Column remapping (179 patterns → internal keys)
    ├── Filter: affected=Yes, date >= 2026-04-16
    ├── HH translation (age/sex → pop, damage text → numeric)
    ├── P-code assignment (Province/Constituency/Ward)
    │
    ▼ quality.apply_quality_flags()
    ├── 13 automated quality checks
    │
    ▼ dedup.detect_duplicates()
    ├── Community–Community: threshold 0.60
    ├── Household–Household: threshold 0.85
    ├── Community–HH: never flagged
    │
    ▼ core.aggregate_by_ward()
    ├── Group by ward+village
    ├── Community-first population (no double-count)
    ├── Exclude is_duplicate=True records
    │
    ▼ severity.compute_severity()
    ├── 6 pillars × weight → weighted score
    ├── Phase 1–5 assignment per ward
    ├── Confidence: high/indicative/low
    │
    ▼ sheet_*.write(wb, ...)
    ├── 18+ Excel sheets generated
    │
    ▼ Output
    ├── IDA-Analysis-Solomon-{timestamp}.xlsx
    ├── IDA-GIS-Export-Solomon-{timestamp}.xlsx
    ├── IDA-Analysis-{Province}-{timestamp}.xlsx (×N)
    └── SharePoint copy (if --sharepoint)
```

---

## 5. Assessment Types & Aggregation Rules

### 5.1 Record Classification

```python
is_hh = "Household" in record["assess_type"]
is_community = not is_hh
```

### 5.2 Aggregation Strategy (per ward+village)

| Scenario | Population source | Damage source | HH count source |
|----------|-------------------|---------------|-----------------|
| Community only | Community record | Community record | Community record |
| HH only | Sum of HH populations | Sum of HH damage | Count of HH records |
| Both exist | Community record | Community record | Community record |

**Rationale**: Community assessments report village-wide totals that already encompass all households. Summing both would double-count.

### 5.3 Dedup Rules

| Pair type | Threshold | Key signals | Rationale |
|-----------|-----------|-------------|-----------|
| Community–Community | 0.60 | Same village (0.50), GPS, date, numeric | Same village submitted twice |
| Household–Household | 0.85 | GPS <30m (0.40), HH numeric match (0.40), date | Same house submitted twice |
| Community–Household | N/A | Never compared | Different form types |

---

## 6. Severity Pillars (SLB-Adapted)

| Pillar | Weight | Data source | Indicator |
|--------|--------|-------------|-----------|
| Housing | 0.25 | h_signif_n + h_destroyed_n vs total_houses | % significant + destroyed |
| Services Access | 0.20 | svc_* fields (Severe/Moderate/Low/No Problem) | % communities with severe/moderate |
| Food Security | 0.15 | food_garden_damage + svc_food | Composite damage + access |
| Health | 0.15 | health_functioning + svc_health | Composite facility + access |
| Infrastructure | 0.15 | road/bridge/wharf/water_infra condition | % destroyed or inaccessible |
| Mortality | 0.10 | dead_total + missing_total vs total_pop | Per 1,000 population |

### Phase Thresholds (Housing example)

| Phase | Label | Threshold |
|-------|-------|-----------|
| 5 | Critical | ≥80% |
| 4 | High impact | ≥50% |
| 3 | Moderate impact | ≥25% |
| 2 | Low impact | ≥5% |
| 1 | Minimal | <5% |

---

## 7. Column Mapping Reference

The module maps 179 KoBo form fields via substring matching:

**Geography**: affected, assess_type, province, constituency, ward, village, lat/lon (community + HH)  
**Demographics**: total_pop, total_hh, total_houses, pop_m/f_0_5 through 60+  
**Casualties**: injured_f/m, missing_f/m, dead_f/m  
**Housing**: h_minor_n/ppl, h_moderate_n/ppl, h_signif_n/ppl, h_destroyed_n/ppl  
**Evacuation**: evac_centre_exists, evac_ppl_yn, evac_f/m by age bracket, evac_type  
**HH Demographics**: hh_f/m_lt1 through 60p  
**HH Damage**: hh_kitchen_damaged, hh_house_damaged  
**Disability**: disability, seeing, hearing, walking, remembering, selfcare, communicating  
**Food/Livelihoods**: food_garden_damage, livestock_*, cash_*, fisheries_*, hh_food_*, hh_income_*  
**Health**: health_functioning, hh_family_ill, hh_treatment_where, hh_health_time  
**WASH**: hh_water_damaged, hh_clean_water, hh_water_source/walk, hh_toilet_*  
**Education**: school_functioning, hh_school_attend/reason  
**Protection**: hh_feel_safe, hh_fear_reasons  
**Infrastructure**: road_condition, church_condition, wharf_condition, water_infra_condition, bridge_condition  
**Services Matrix**: svc_health, svc_education, svc_water, svc_food, svc_market, svc_cooking, svc_transport, svc_fuel, svc_comms, svc_sanitation  
**Relief**: hh_relief_food/nfi/water/cash/none, hh_provider_govt/ngo/rc/un/wantok/none  
**Metadata**: uuid, submission_time

---

## 8. Configuration

**File**: `config/ida_severity_policy.json`

Configurable parameters:
- Pillar weights
- Phase thresholds (per pillar)
- Confidence criteria (min_records, min_pop)
- Dedup weights, thresholds, GPS distances
- Bounding box for GPS validation

---

## 9. Known Gaps & Improvement Areas

### 9.1 Data Quality

| Gap | Impact | Suggested Fix |
|-----|--------|---------------|
| No `_uuid`-based exact dedup | Relies on multi-signal scoring only | Add `_uuid` uniqueness check as pre-filter |
| Village name spelling inconsistency | "Mege" vs "Meqe" creates separate village entries | Add fuzzy village name normalisation |
| No inter-ward dedup | Same village split across ward boundaries not detected | Add cross-ward GPS proximity check |

### 9.2 Aggregation & HH Generalization

| Gap | Impact | Suggested Fix |
|-----|--------|---------------|
| **No HH sampling/generalization** | HH sectoral findings (food, health, WASH, education, protection, relief) cannot be generalized to village/ward population — only reported as raw HH sample counts | Implement sampling-aware generalization: calculate coverage ratio (HH assessed / total HH from community record), apply expansion factor, report confidence intervals. Use community pop as universe for extrapolation. |
| HH sectoral data not integrated into severity | Food/Health/WASH/Protection scores only use community-level indicators | Create composite indicators combining community infrastructure status + HH-level experience (e.g., % of HH reporting no clean water feeds into WASH severity) |
| HH sample representativeness unknown | Cannot assess bias (convenience vs random sampling) | Add HH coverage ratio metric (HH assessed / total HH), flag under-sampled villages, report sampling fraction per ward |
| Community record quality varies | Some focal points may over/under-estimate | Cross-validate community totals against HH sample (e.g., if 20 HH surveyed and 5 report damage but community says 0 houses damaged → flag inconsistency) |
| No temporal weighting | Early assessments may be stale | Weight recent records higher or flag stale data |

#### HH Generalization Design (To Implement)

**Current state**: HH Q9–Q49 data (demographics, disability, food security, income, health, WASH, education, protection, relief) is collected per household but only aggregated as raw counts. No extrapolation to village/ward population.

**Target state**: For each ward where both Community and HH assessments exist:
1. Compute **sampling fraction** = HH records assessed / total_hh (from community record)
2. For categorical HH indicators (e.g., "feel safe": Yes/No), compute **proportion** and apply to village population with confidence interval
3. For numeric HH indicators (e.g., meals/day), compute **weighted mean** expandable to village level
4. Report **generalized estimates** with confidence level based on sampling fraction:
   - ≥30% coverage → High confidence generalization
   - 10–30% coverage → Moderate confidence
   - <10% coverage → Indicative only (report raw counts)
5. Integrate generalized HH findings into **severity scoring** (e.g., % HH reporting no clean water → WASH pillar, % HH with food garden impact → Food Security pillar)

### 9.3 Severity

| Gap | Impact | Suggested Fix |
|-----|--------|---------------|
| Services access from community records only | HH WASH/health data not integrated into severity | Create composite score using both community + HH service indicators |
| No displacement pillar (unlike Sinlaku) | Displacement estimated indirectly via evacuation data | Add displacement indicator from evac_ppl + living_elsewhere |
| Single-record wards get severity score | Low confidence but still reported | Add minimum data threshold before severity assignment |

### 9.4 Reporting

| Gap | Impact | Suggested Fix |
|-----|--------|---------------|
| No questionnaire vs analysis comparison | Users cannot see what questions map to what sheets | Add "Questionnaire Coverage" sheet showing form→analysis mapping |
| No trend analysis in workbook | Only available via ida_tracking.json | Add "Trend" sheet with run-over-run comparison |
| No HH vs Community breakdown in dashboard | All records treated equally in KPIs | Add separate counters for assessment types |

### 9.5 Technical

| Gap | Impact | Suggested Fix |
|-----|--------|---------------|
| Pairwise dedup is O(n²) within ward | 506-record ward = 127k comparisons | Add pre-filter (same village OR GPS <500m) before scoring |
| No incremental processing | Full CSV re-read on every run | Track last processed `_id` and only process new records |
| Column mapping is fragile | Header substring changes break mapping | Add fallback to column index + validation report |

---

## 10. Testing

| Test file | Coverage |
|-----------|----------|
| `tests/test_ida_maila.py` | Core loading, aggregation, severity |
| `tests/test_ida_maila_consistency.py` | Cross-module consistency |
| `tests/test_data_accuracy.py` | Output accuracy against raw data |
| `tests/test_report_accuracy.py` | Report figure correctness |

Run: `python -m pytest tests/test_ida_maila*.py tests/test_data_accuracy.py -v`
