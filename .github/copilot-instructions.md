<!-- BEGIN A-A-TOOLS PROJECT INSTRUCTIONS -->
# A-A-Tools Copilot Instructions

These instructions are repo-owned. The `PROJECTMEMORY` block below may be regenerated automatically and should be treated as supporting context only.

## Current Development Focus

The active development direction is the dynamic event and initial-impact system for A&A Cell activation workflows.

Start from:

- `docs/INITIAL_IMPACT_ROADMAP.md`
- `docs/DYNAMIC_EVENT_SYSTEM_SPEC.md`
- `docs/modules/initial-impact.md`
- `docs/modules/initial-impact/README.md`

Implementation work should reference a roadmap work package ID such as `II-01.03` or `II-06.03`. The roadmap owns sequencing and progress. Detailed specs under `docs/modules/initial-impact/` own technical behavior and acceptance checks.

## Required Workflow Order

Follow the operational order:

```text
event discovery or manual event registration
  -> event selection
  -> A&A Cell activation gate
  -> SDR/source indexing
  -> hazard geometry
  -> country selection
  -> selected-country baselines
  -> exposure and initial impact outputs
```

Do not design workflows that download/process every bbox country by default. Selected countries control COD-AB, COD-PS, WorldPop, and OSM processing.

## Implementation Principles

- Keep A-A-Tools as the incubation repo. Do not create a new platform repo unless the roadmap says to.
- Implement the initial-impact worker in Python first under `scripts/initial_impact/`.
- Use EPIC as a design reference only. Do not port Rust directly unless a future Rust boundary work package is active.
- Keep modules small and composable: providers, baseline adapters, stage runner, SDR/source index, geometry parser, country selection, exposure engine, outputs.
- Preserve existing Sinlaku/Maila SDR and event-folder conventions while adding structured indexes.
- Every downloaded source should record URL, retrieval time, local path, and checksum where practical.
- Every analyst-facing command should be rerunnable and write clear status/errors.
- Prefer fixtures and unit tests for parsers and geospatial logic. Tests should not require live network access unless explicitly marked integration.

## Files And Directories To Avoid

Do not modify or suggest committing ProjectMemory support/cache directories:

- `.projectmemory/`
- `.github/copilot-space/projectmemory/`

These are local programming support artifacts and are intentionally ignored by Git.

Avoid committing generated or downloaded operational data unless a spec explicitly calls for a small fixture:

- `data/`
- `output/`
- `external_research/`
- large geospatial files, PDFs, Office files, rasters, and archives

## Spec Discipline

Before implementing a roadmap item:

1. Open the matching detailed spec in `docs/modules/initial-impact/`.
2. Follow its contracts, commands, outputs, and acceptance checks.
3. If implementation requires behavior not covered by the spec, update the spec in the same PR.
4. Keep backward compatibility with current assessment, SDR, mapping, severity, and affected-population workflows.

<!-- END A-A-TOOLS PROJECT INSTRUCTIONS -->

<!-- BEGIN PROJECTMEMORY -->
# Copilot Instructions - ProjectMemory

## Architecture Context
- Project: project
- Files: 242
- Drift score: 3.0 (GREEN)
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
- ...and 73 more

## Risky Contracts (high-centrality modules)
- scripts/_export_housing_scenarios.py (centrality: 0.001)
- scripts/analyze_ida.py (centrality: 0.001)
- scripts/process_copernicus.py (centrality: 0.000)
- scripts/report/core.py (centrality: 0.000)
- scripts/affected_pop_maila/core.py (centrality: 0.000)

Generated at: 2026-05-10T17:25:10.243Z
<!-- END PROJECTMEMORY -->
