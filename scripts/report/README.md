# Sinlaku Report Module

DOCX/PDF report generation for Typhoon Sinlaku (FSM) Situation Analysis.

## Files

| File | Purpose |
|------|---------|
| `core.py` | Report data loaders and aggregation |
| `analysis_geographic.py` | Geographic analysis (region, subgroup, island) |
| `analysis_sectoral.py` | Sectoral analysis (housing, displacement, WASH, food, health) |
| `analysis_questionnaire.py` | Questionnaire dimension analysis |
| `charts.py` | Chart generators (bar, pie, heatmap) |
| `export_report.py` | DOCX builder with cover page, TOC, formatting |

## Entry Point

```bash
py scripts/generate_report.py
```

## Tests

- `tests/test_report.py`
- `tests/test_report_sinlaku.py`
- `tests/test_consistency.py`
