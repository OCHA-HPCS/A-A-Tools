<!-- BEGIN PROJECTMEMORY -->
# Copilot Instructions - ProjectMemory

## Architecture Context
- Project: project
- Files: 340
- Drift score: 4.0 (GREEN)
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
- scripts/affected_pop_maila/coverage_gap.py: .population_baseline
- scripts/affected_pop_maila/export_coverage.py: .population_baseline
- scripts/affected_pop_maila/export_docx.py: .core
- scripts/affected_pop_maila/export_docx.py: .coverage_gap
- scripts/affected_pop_maila/export_docx.py: .population_baseline
- scripts/affected_pop_maila/export_excel.py: .core
- scripts/affected_pop_maila/export_excel.py: .population_baseline
- scripts/affected_pop_maila/export_severity.py: .core
- ...and 151 more

## Risky Contracts (high-centrality modules)
- scripts/diagnostics/sinlaku/_export_housing_scenarios.py (centrality: 0.001)
- scripts/analyze_ida.py (centrality: 0.000)
- scripts/initial_impact/run_pipeline.py (centrality: 0.000)
- scripts/initial_impact/providers/gdacs.py (centrality: 0.000)
- scripts/process_copernicus.py (centrality: 0.000)

Generated at: 2026-05-13T07:02:35.921Z
<!-- END PROJECTMEMORY -->
