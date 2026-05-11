# Sinlaku IDA Module — Typhoon Sinlaku (FSM)

IDA (Initial Damage Assessment) analysis pipeline for Typhoon Sinlaku, GLIDE `TC-2026-000050-FSM`.

## Territory

Federated States of Micronesia (FSM) — Chuuk, Yap, Pohnpei, Kosrae — plus Guam and CNMI.

## Module Structure

| File | Purpose |
|------|---------|
| `core.py` | Constants, paths, styles, loaders, P-code matching, quality flags |
| `dedup.py` | Deduplication and GPS validation |
| `severity.py` | JIAF severity derivation (6 pillars) |
| `satellite.py` | Satellite imagery loading, spatial join, aggregation |
| `corrections.py` | KoBo post-collection corrections |
| `official_data.py` | Official DECEM/IOM validated data |
| `quality.py` | Quality control and flagging |
| `sheet_*.py` | 25+ Excel workbook sheet generators |

## Entry Point

```bash
py scripts/analyze_ida.py
```

Produces `IDA_Analysis.xlsx` with 25+ sheets covering housing, WASH, food, health, displacement, satellite, GIS, and cross-tabulation.

## Related Files

- **Production scripts**: `scripts/analyze_ida.py`, `scripts/generate_sinlaku_*.py`, `scripts/generate_chuuk_*.py`
- **Report module**: `scripts/report/` (Sinlaku DOCX/PDF report generation)
- **Affected pop**: `scripts/affected_pop/` (population scenario analysis)
- **Mapping**: `scripts/mapping/` (shared FSM map generation)
- **Tests**: `tests/test_analyze_ida.py`, `tests/test_ida_module.py`, `tests/test_report_sinlaku.py`, `tests/test_housing_scenarios.py`, `tests/test_phase4_phase5.py`
- **Diagnostics**: `scripts/diagnostics/sinlaku/` (44 one-off analysis scripts)
- **Data**: `data/events/sinlaku-fsm/`, `data/boundaries/fsm/`, `data/SDR/sinlaku-fsm/`
- **Output**: `output/sinlaku-fsm/`
- **Docs**: `docs/events/sinlaku-fsm/`
