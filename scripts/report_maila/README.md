# Maila Report Module

DOCX/PDF report generation for Cyclone Maila (Solomon Islands) Situation Analysis.

## Files

| File | Purpose |
|------|---------|
| `core.py` | Report data loaders and aggregation |
| `analysis_geographic.py` | Geographic analysis |
| `analysis_sectoral.py` | Sectoral analysis |
| `charts.py` | Chart generators |
| `export_report.py` | DOCX builder |

## Entry Point

```bash
py scripts/generate_report_maila.py
```

## Tests

- `tests/test_report_accuracy.py`
