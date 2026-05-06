<!-- BEGIN PROJECTMEMORY -->
# Copilot Instructions - ProjectMemory

## Architecture Context
- Project: project
- Files: 185
- Drift score: 0.0 (GREEN)
- Circular dependencies: 0
- Layer violations: 0

## Scan Freshness
- State: fresh (just scanned)

## Engineering Rules
- Prefer preserving existing module boundaries.
- Before refactors, check dependency impact and avoid creating circular dependencies.
- If drift is yellow/red, prioritize architectural simplification over feature expansion.
- Keep schema and interface changes explicit and backward-compatible.

## Known Cycles
- None detected

## Unresolved Import Gaps
- scripts/affected_pop/export_docx.py: .core
- scripts/affected_pop/export_excel.py: .core
- scripts/ida/dedup.py: .core
- scripts/ida/satellite.py: .core
- scripts/ida/severity.py: .core
- scripts/ida/sheet_affected_pop.py: .core
- scripts/ida/sheet_all_data.py: .core
- scripts/ida/sheet_coverage.py: .core
- scripts/ida/sheet_crosstab.py: .core
- scripts/ida/sheet_dashboard.py: .core
- ...and 64 more

## Risky Contracts (high-centrality modules)
- scripts/test_housing_scenarios.py (centrality: 0.002)
- scripts/analyze_ida.py (centrality: 0.001)
- scripts/process_copernicus.py (centrality: 0.000)
- scripts/report/core.py (centrality: 0.000)
- scripts/report/export_report.py (centrality: 0.000)

Generated at: 2026-05-02T10:40:32.647Z
<!-- END PROJECTMEMORY -->
