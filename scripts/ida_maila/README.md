# Maila IDA Module — Cyclone Maila (SLB)

IDA (Initial Damage Assessment) analysis pipeline for Cyclone Maila, GLIDE `TC-2026-000051-SLB`.

## Territory

Papua New Guinea and Solomon Islands — Choiseul, Western, Isabel, Guadalcanal, Malaita provinces.

## Module Structure

| File | Purpose |
|------|---------|
| `core.py` | Constants, paths, loaders, P-code matching (Ward/Constituency/Village) |
| `dedup.py` | Deduplication |
| `severity.py` | IDA-derived severity scoring (6 pillars) |
| `quality.py` | Quality control |
| `tracking.py` | Province tracking |
| `sheet_*.py` | 21+ Excel workbook sheet generators |

## Entry Point

```bash
py scripts/analyze_ida_maila.py
```

Produces IDA analysis workbook with province-level breakdowns for Solomon Islands.

## Related Files

- **Production scripts**: `scripts/analyze_ida_maila.py`, `scripts/generate_maila_*.py`
- **Report module**: `scripts/report_maila/` (Maila DOCX/PDF report generation)
- **Affected pop**: `scripts/affected_pop_maila/` (Solomon Islands population scenarios)
- **Mapping**: `scripts/mapping_slb/` (SLB-specific mapping)
- **Tests**: `tests/test_ida_maila.py`, `tests/test_ida_maila_consistency.py`, `tests/test_report_accuracy.py`, `tests/test_data_accuracy.py`
- **Diagnostics**: `scripts/diagnostics/maila/` (7 one-off analysis scripts)
- **Data**: `data/events/maila-slb/`, `data/boundaries/slb/`, `data/SDR/maila-slb/`
- **Output**: `output/maila-slb/`
- **Docs**: `docs/events/maila-slb/`
