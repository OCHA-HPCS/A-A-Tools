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
| `configuration-data-contracts.md` | Event schema, form mappings, source index, paths, outputs |
| `target-package-design.md` | Proposed future `sa/` package boundaries, CLI, migration strategy |

## How To Use These Specs

Use these documents as the review checklist before changing code:

1. Confirm the current behavior and outputs.
2. Identify hardcoded assumptions.
3. Extract reusable contracts and config.
4. Add tests around the existing behavior.
5. Move or refactor only one module family at a time.

