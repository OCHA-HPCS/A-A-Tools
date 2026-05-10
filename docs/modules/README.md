# Module Specs

> Last updated: 28 April 2026

This folder contains the deeper restructuring specs for each major module family. These are not implementation changes; they are the technical plan for restructuring once the current emergency response pressure is lower.

## Spec Index

| Spec | Scope |
|---|---|
| `assessment-pipelines.md` | `scripts/ida/`, `scripts/ida_maila/`, `analyze_ida*.py`, assessment data contracts |
| `severity-quality-dedup.md` | Severity policies, quality flags, deduplication, confidence, merge rules |
| `reporting-products.md` | `scripts/report/`, `scripts/report_maila/`, DOCX/PDF, charts, report contracts |
| `mapping-geography.md` | `scripts/mapping/`, boundary handling, P-codes, spatial joins, map products |
| `source-ingestion.md` | ReliefWeb/SDR, KoBo, GDACS, Copernicus/WFP/Vantor, boundaries |
| `affected-population.md` | Affected-population scenario engine and methodology outputs |
| `initial-impact.md` | First dynamic cyclone initial-impact worker, EPIC-derived exposure workflow, Python-first/Rust-later boundary |
| `initial-impact/README.md` | Detailed developer specs linked to the initial impact roadmap work-package IDs |
| `configuration-data-contracts.md` | Event schema, form mappings, source index, paths, outputs |
| `target-package-design.md` | Proposed future `sa/` package boundaries, CLI, migration strategy |
| `../DYNAMIC_EVENT_SYSTEM_SPEC.md` | Dynamic event discovery, exposure harmonisation, initial impact, SDR, mapping, and analysis-pack target |

## How To Use These Specs

Use these documents as the review checklist before changing code:

1. Confirm the current behavior and outputs.
2. Identify hardcoded assumptions.
3. Extract reusable contracts and config.
4. Add tests around the existing behavior.
5. Move or refactor only one module family at a time.

For initial impact implementation, start with `../INITIAL_IMPACT_ROADMAP.md`, then open the detailed spec for the relevant work package under `initial-impact/`.
