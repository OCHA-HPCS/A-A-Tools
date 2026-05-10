# Initial Impact Roadmap

> Last updated: 10 May 2026

## Decision

Start inside A-A-Tools. Do not create a new platform repository yet.

Reason: the current repo already contains event folders, SDR, mapping, IDA, affected-population, severity, tests, and operational outputs. The hard problem is not repo scaffolding; it is proving that initial impact estimation can be reliable enough for A&A Cell activation workflows.

Implementation starts in Python. EPIC remains a reference implementation. Rust is a future optimization boundary after schemas and outputs stabilize.

## Target Outcome

Create a working initial-impact module that can:

1. detect or register an event from event details, a known source ID, or a merged event candidate;
2. support an A&A Cell activation gate before operational analysis starts;
3. discover cyclone candidates from more than one source;
4. merge event records across GDACS, ReliefWeb, and later ADAM/JTWC/IBTrACS/national sources;
5. create the event workspace and SDR when the event is selected for analysis;
6. fetch cyclone geometry from the best available geometry source, starting with GDACS;
7. identify candidate impacted countries;
8. let the operator select countries for detailed analysis;
9. prepare selected-country baselines, starting with HDX COD-AB and COD-PS;
10. download/cache only the baselines needed for selected countries;
11. estimate population, building, health, education, and road exposure;
12. produce `initial_impact.json`, admin CSV, SDR manifest/source index, and a first map.

## Development Tracking Model

Use stable work package IDs in issues, branches, PRs, commits, and status notes.

ID format:

```text
II-{milestone}.{work-package}

Examples:
II-01.03 = GDACS provider
II-03.02 = ReliefWeb SDR downloader
II-06.04 = hazard/admin overlay
```

Status values:

| Status | Meaning |
|---|---|
| `not-started` | No implementation has started |
| `in-progress` | Developer is actively implementing |
| `blocked` | Work cannot continue without a decision, credential, data source, or dependency |
| `review` | Code exists and needs review/testing |
| `done` | Code, tests, docs, and acceptance checks are complete |

Every work package should track:

```yaml
work_package:
  id: II-00.00
  title: string
  status: not-started|in-progress|blocked|review|done
  owner: string|null
  dependencies: list[string]
  outputs: list[path]
  acceptance: list[string]
```

Definition of done:

1. CLI command or module entry point exists.
2. Output path and schema are documented.
3. Unit or fixture test exists for parser/logic work.
4. Command can be rerun without corrupting existing event outputs.
5. Errors produce a clear analyst-readable message and a machine-readable status.
6. Source URLs, retrieval timestamps, and local paths are recorded where data is downloaded.

## Numbered Delivery Sequence

This is the recommended development sequence. Developers should complete P0 packages before moving to P1 unless a package is explicitly blocked.

Detailed technical specs are stored under `docs/modules/initial-impact/`. The roadmap owns sequencing and progress; the linked specs own implementation details and acceptance checks.

| ID | Priority | Work package | Depends on | Main output | Status |
|---|---|---|---|---|---|
| II-00.01 | P0 | Repo package skeleton and config paths | none | `scripts/initial_impact/` | not-started |
| II-00.02 | P0 | Core schemas and JSON validators | II-00.01 | `schemas.py`, schema tests | not-started |
| II-00.03 | P0 | Fixture strategy and sample event files | II-00.01 | `tests/fixtures/initial_impact/` | not-started |
| II-01.01 | P0 | Provider base interfaces | II-00.02 | `providers/base.py` | not-started |
| II-01.02 | P0 | Candidate registry writer | II-00.02 | `data/events/_registry/candidates.json` | not-started |
| II-01.03 | P0 | GDACS event provider | II-01.01 | candidate records with GDACS IDs | not-started |
| II-01.04 | P0 | ReliefWeb event provider | II-01.01 | candidate records with ReliefWeb IDs | not-started |
| II-01.05 | P0 | Candidate merge and provenance | II-01.02, II-01.03, II-01.04 | merged candidate records | not-started |
| II-01.06 | P0 | Event selection workspace | II-01.05 | `data/events/{slug}/` folders | not-started |
| II-01.07 | P0 | A&A Cell activation gate | II-01.06 | `activation.json`, stage checklist | not-started |
| II-02.01 | P0 | Stage runner and status files | II-01.07 | `stage_status.json` | not-started |
| II-02.02 | P0 | Analyst CLI shell | II-02.01 | `cli.py list-stages/status/run-stage` | not-started |
| II-03.01 | P0 | Source index writer | II-01.06 | `source_index.json` | not-started |
| II-03.02 | P0 | ReliefWeb SDR downloader | II-03.01, II-01.04 | `data/sdr/{slug}/manifest.json` | not-started |
| II-04.01 | P0 | GDACS hazard product downloader | II-01.03 | raw KML/GeoJSON files | not-started |
| II-04.02 | P0 | GDACS geometry parser | II-04.01, II-00.03 | `hazard_geometry.json` | not-started |
| II-05.01 | P0 | ADM0 candidate country detection | II-04.02 | candidate ISO3 list | not-started |
| II-05.02 | P0 | Operator country selection | II-05.01 | `country_selection.json` | not-started |
| II-06.01 | P0 | Baseline registry | II-00.02 | `baseline_index.json` | not-started |
| II-06.02 | P0 | HDX dataset search/download helper | II-06.01 | HDX metadata records | not-started |
| II-06.03 | P0 | COD-AB baseline adapter | II-06.02, II-05.02 | processed admin boundaries | not-started |
| II-06.04 | P1 | Hazard/admin overlay and disjoint bands | II-04.02, II-06.03 | `exposure_admin.csv` geometry fields | not-started |
| II-07.01 | P1 | WorldPop baseline adapter | II-06.01, II-05.02 | population raster index | not-started |
| II-07.02 | P1 | Population exposure by admin/band | II-06.04, II-07.01 | population columns in outputs | not-started |
| II-07.03 | P2 | Building exposure | II-07.02 | building exposure columns | not-started |
| II-08.01 | P1 | COD-PS baseline adapter | II-06.02, II-05.02 | processed COD-PS layers | not-started |
| II-08.02 | P1 | OSM fallback adapter | II-06.01, II-05.02 | OSM infrastructure cache | not-started |
| II-08.03 | P1 | Infrastructure exposure | II-06.04, II-08.01 | health, education, road exposure | not-started |
| II-09.01 | P1 | Initial impact result writer | II-07.02, II-08.03 | `initial_impact.json` | not-started |
| II-09.02 | P1 | Confidence and data-gap scoring | II-09.01 | confidence fields | not-started |
| II-09.03 | P2 | Map output profile | II-09.01 | `initial_impact.png` | not-started |
| II-09.04 | P2 | OCHA-DAP/GDACS/ADAM comparison adapter | II-09.01 | source disagreement report | not-started |
| II-10.01 | P3 | Historical event validation run 1 | II-09.02 | validation notes | not-started |
| II-10.02 | P3 | Historical event validation run 2 | II-10.01 | extraction decision input | not-started |
| II-10.03 | P3 | Rust boundary evaluation | II-10.02 | performance recommendation | not-started |

## Detailed Technical Spec Links

| Roadmap area | Work package IDs | Spec |
|---|---|---|
| Contracts and fixtures | II-00.* | `docs/modules/initial-impact/00-contracts-fixtures.md` |
| Event discovery and activation | II-01.* | `docs/modules/initial-impact/01-event-discovery-activation.md` |
| Stage runner and analyst CLI | II-02.* | `docs/modules/initial-impact/02-stage-runner-cli.md` |
| SDR and source index | II-03.* | `docs/modules/initial-impact/03-sdr-source-index.md` |
| Hazard geometry | II-04.* | `docs/modules/initial-impact/04-hazard-geometry.md` |
| Country selection | II-05.* | `docs/modules/initial-impact/05-country-selection.md` |
| Baseline and admin overlay | II-06.* | `docs/modules/initial-impact/06-baseline-admin-overlay.md` |
| Population and buildings | II-07.* | `docs/modules/initial-impact/07-population-buildings.md` |
| Infrastructure exposure | II-08.* | `docs/modules/initial-impact/08-infrastructure-exposure.md` |
| Impact outputs, confidence, maps | II-09.* | `docs/modules/initial-impact/09-impact-products-confidence.md` |

Developer rule: every implementation PR should reference at least one roadmap ID and one detailed spec file.

## Milestones

### Milestone 0 - Specs And Fixtures

Status: ready to start.

Deliverables:

- `docs/modules/initial-impact.md`
- JSON schema draft for initial-impact outputs
- GDACS KML fixtures from one existing event
- ReliefWeb discovery fixture or saved API response for one matching event
- sample event details file
- initial work package tracker copied from the numbered delivery sequence

Acceptance:

- Output contracts are clear enough to code against.
- Fixtures are small and committed or documented if too large.

### Milestone 1 - Event Discovery And Activation Gate

Goal: event first, then A&A Cell activation, then staged operational analysis.

Tasks:

- Create `scripts/initial_impact/`.
- Add provider base interfaces: event discovery, hazard geometry, product discovery.
- Add `providers/gdacs.py` for GDACS RSS/API direct lookup.
- Add `providers/reliefweb.py` for ReliefWeb disaster/report discovery.
- Add `event_finder.py` to run multiple providers.
- Add candidate merge rules using stable IDs first and fuzzy matching only as candidate support.
- Preserve `provider_records` for source provenance.
- Write candidate registry output.
- Add `select-event` flow that creates the canonical event workspace.
- Add `activate-cell` flow that writes `activation.json`, activation level, selected modules, and the stage checklist.
- Capture ReliefWeb disaster/report IDs needed for later SDR download.

Acceptance:

- `python scripts/initial_impact/cli.py discover-events --hazard TC --provider gdacs,reliefweb` writes candidate events.
- A GDACS event and matching ReliefWeb disaster/report evidence can be represented as one candidate.
- `python scripts/initial_impact/cli.py select-event --candidate-id ... --slug ...` creates the event workspace.
- `python scripts/initial_impact/cli.py activate-cell {slug} --level A1` creates an activation record and enables staged work.
- Source provenance is preserved even when records merge.

### Milestone 2 - Modular Stage Runner And Baseline Foundation

Goal: create reusable stage and baseline modules that run after activation and country selection, with optional pre-caching.

Tasks:

- Add `stages.py` for stage definitions, status files, and rerun rules.
- Create `scripts/initial_impact/baseline/`.
- Add baseline registry contract and writer.
- Add HDX client helper for dataset discovery and download metadata.
- Add `baseline/cod_ab.py` for COD-AB boundary retrieval and processing.
- Add `baseline/cod_ps.py` for COD-PS operational dataset retrieval and processing.
- Add placeholder adapters for WorldPop and OSM so the contract is stable.
- Add `prepare-baseline`, `check-baseline`, `list-baselines`, and `list-stages` CLI commands.
- Store outputs under `data/baseline/{ISO3}/`.
- Record available, missing, failed, and manual-required datasets in `baseline_index.json`.

Acceptance:

- `python scripts/initial_impact/cli.py prepare-baseline --event sinlaku-fsm --cod-ab --cod-ps` prepares baselines for selected countries.
- `python scripts/initial_impact/cli.py prepare-baseline --iso3 FSM --cod-ab --cod-ps` works as optional pre-cache.
- `python scripts/initial_impact/cli.py check-baseline --event sinlaku-fsm` reports what is ready, missing, or stale.
- COD-AB and COD-PS are independently runnable and can be rerun without deleting analyst edits.
- New baseline sources can be added without changing event discovery code.

### Milestone 3 - Event Selection And SDR Bootstrap

Goal: when an event is selected for analysis, create the canonical event folders and populate the SDR from ReliefWeb.

Tasks:

- Add `select-event` flow that creates the canonical folder structure for the selected candidate.
- Add `sdr.py` or reuse/refactor `scripts/download_sdr.py` logic for ReliefWeb report download.
- Download ReliefWeb reports/maps into `data/sdr/{slug}/`, matching the Sinlaku/Maila working pattern.
- Create `data/events/{slug}/sources/source_index.json`.
- Record ReliefWeb report metadata, local paths, URLs, formats, published dates, and retrieval time.
- Create `data/events/{slug}/sources/reliefweb/` or store pointers to `data/sdr/{slug}/` consistently.
- Leave hooks for extracted text under `data/events/{slug}/sources/extracted_text/`.

Acceptance:

- `python scripts/initial_impact/cli.py select-event --candidate-id ... --slug ...` creates event folders.
- ReliefWeb SDR documents are downloaded into `data/sdr/{slug}/`.
- `source_index.json` includes every downloaded ReliefWeb item.
- Existing Sinlaku/Maila-style SDR folder convention remains supported.

### Milestone 4 - Hazard Geometry

Goal: turn a selected candidate or GDACS event ID into normalized hazard geometry.

Tasks:

- Add `gdacs_geometry.py` for KML/GeoJSON download and parsing.
- Extract track points, wind radii, cones, and alert polygons.
- Filter degenerate polygons.
- Write `hazard_geometry.json`.
- Add tests for parser fixtures.

Acceptance:

- `python scripts/initial_impact/cli.py fetch-geometry {slug}` writes event details and hazard geometry when GDACS geometry is available.
- Direct lookup by GDACS event ID still works through event selection or provider lookup.
- Tests prove wind radii/cones are parsed as polygons and track points as points.

### Milestone 5 - Country Selection

Goal: decide which countries get expensive data downloads.

Tasks:

- Add ADM0 lookup using existing boundaries where available.
- Generate candidate ISO3s from hazard bbox and hazard intersection.
- Include GDACS metadata ISO3 as a candidate reason.
- Add manual country selection file.
- Write `country_selection.json`.

Acceptance:

- Candidate countries are generated automatically.
- Operator can select a subset such as `FSM,GUM,MNP`.
- Unselected bbox countries do not trigger COD/WorldPop/OSM downloads.

### Milestone 6 - Selected-Country Baseline And Admin Overlay

Goal: process only the baselines needed for countries selected for analysis.

Tasks:

- Read selected countries from `country_selection.json`.
- Ensure selected-country COD-AB exists in `data/baseline/{ISO3}/`.
- Ensure selected-country COD-PS exists or record a clear missing/fallback status.
- Add fallback to existing local boundaries or geoBoundaries.
- Normalize admin fields: name, pcode, parent pcode, admin level.
- Overlay hazard bands with admin polygons.
- Build disjoint hazard bands for exclusive exposure.

Acceptance:

- `exposure_admin.csv` contains selected admin units and max wind band.
- Overlapping bands do not double-count exclusive exposure.
- Unselected countries do not trigger COD, WorldPop, or OSM downloads.

### Milestone 7 - Population And Buildings

Goal: estimate exposed population and buildings.

Tasks:

- Download/cache WorldPop population raster for selected countries.
- Clip raster reads to hazard bbox.
- Sum population by disjoint hazard band and admin unit.
- Add building-count raster if available.
- Store exclusive and cumulative values.

Acceptance:

- `initial_impact_admin.csv` has population by 34/50/64 kt threshold.
- Outputs include source URLs and retrieval timestamps.

### Milestone 8 - Infrastructure Exposure

Goal: add operational asset exposure.

Tasks:

- Download/cache COD-PS where available.
- Add OSM/Overpass fallback or supplement.
- Count health and education facilities by band.
- Estimate road kilometers by band.
- Add ports, airports, bridges where available.

Acceptance:

- Initial-impact output includes health, education, and road exposure.
- Missing infrastructure source data is recorded as a data gap.

### Milestone 9 - Confidence And Product Outputs

Goal: produce outputs useful for activation decisions.

Tasks:

- Add confidence scoring.
- Compare against OCHA-DAP/GDACS/ADAM exposure estimates where available.
- Write `initial_impact.json`.
- Generate first `initial_impact.png` map.
- Add source index records for datasets used, including ReliefWeb SDR, COD, WorldPop, OSM/COD-PS, and hazard geometry.

Acceptance:

- Event summary lists selected countries, exposed population, infrastructure exposure, confidence, source disagreement, and data gaps.
- Map and CSV are generated from the same structured output.

### Milestone 10 - Platform Extraction Decision

Goal: decide whether to keep module in A-A-Tools or extract.

Decision criteria:

- Works on at least two historical cyclone events.
- Can rerun deterministically from stored sources.
- Runtime is acceptable for activation use.
- Output contracts are stable.
- The module has tests for parser, country selection, overlay, and output validation.

If yes, extract to:

```text
workers/initial-impact-python/
```

If performance is insufficient, evaluate a Rust overlay engine that keeps the same input/output contracts.

## First Sprint

Recommended first sprint scope:

1. Create `scripts/initial_impact/` skeleton.
2. Add `schemas.py`.
3. Add provider base classes.
4. Add GDACS event lookup.
5. Add ReliefWeb disaster/report lookup.
6. Add event candidate merge/provenance output.
7. Add event folder creation.
8. Add `activate-cell` command and `activation.json`.
9. Add `stages.py` with simple stage status files and rerun rules.
10. Add ReliefWeb SDR download into `data/sdr/{slug}/` and `source_index.json`.
11. Add `baseline/registry.py`.
12. Add HDX helper for dataset search/download metadata.
13. Add COD-AB baseline adapter.
14. Add COD-PS baseline adapter.
15. Add `prepare-baseline` and `check-baseline` CLI commands.
16. Add GDACS KML download and parser fixture if time allows.

Do not start with database, API, NATS, OpenSearch, or Qdrant. Those become useful after the initial-impact output is proven.

## Analyst Runbook

These commands define the first analyst-friendly workflow. Each command should print where it wrote outputs and what the analyst should inspect next.

```bash
python scripts/initial_impact/cli.py list-stages
python scripts/initial_impact/cli.py discover-events --hazard TC --provider gdacs,reliefweb
python scripts/initial_impact/cli.py select-event --candidate-id CAND-... --slug sinlaku-fsm
python scripts/initial_impact/cli.py activate-cell sinlaku-fsm --level A1
python scripts/initial_impact/cli.py download-sdr sinlaku-fsm
python scripts/initial_impact/cli.py fetch-geometry sinlaku-fsm
python scripts/initial_impact/cli.py select-countries sinlaku-fsm --iso3 FSM --admin-level ADM2
python scripts/initial_impact/cli.py prepare-baseline --event sinlaku-fsm --cod-ab --cod-ps
python scripts/initial_impact/cli.py check-baseline --event sinlaku-fsm
python scripts/initial_impact/cli.py run-exposure sinlaku-fsm
python scripts/initial_impact/cli.py make-map sinlaku-fsm
python scripts/initial_impact/cli.py status sinlaku-fsm
```

The same workflow should also support a single-stage rerun:

```bash
python scripts/initial_impact/cli.py run-stage sinlaku-fsm 07-exposure
```

## Progress Tracking Template

Use this table in sprint notes, GitHub issues, or a future `docs/INITIAL_IMPACT_PROGRESS.md`.

| ID | Status | Owner | Current note | Blocker | Last updated |
|---|---|---|---|---|---|
| II-00.01 | not-started |  |  |  |  |
| II-00.02 | not-started |  |  |  |  |
| II-01.03 | not-started |  |  |  |  |

Suggested issue title format:

```text
[II-01.03] GDACS event provider
[II-03.02] ReliefWeb SDR downloader
[II-06.03] COD-AB baseline adapter
```

Suggested branch format:

```text
feature/ii-01-03-gdacs-provider
feature/ii-06-03-cod-ab-baseline
```

Suggested PR checklist:

```text
- [ ] Work package ID included in PR title
- [ ] CLI command or module entry point implemented
- [ ] Output path documented
- [ ] Fixture or unit test added
- [ ] Rerun behavior checked
- [ ] Source metadata recorded for downloaded files
- [ ] Analyst-readable error/status message added
```

## Backlog

| Priority | Item |
|---|---|
| P0 | Stage runner and analyst-friendly CLI |
| P0 | Baseline registry |
| P0 | HDX dataset search/download helper |
| P0 | COD-AB baseline adapter |
| P0 | COD-PS baseline adapter |
| P0 | Baseline status/check command |
| P0 | GDACS direct event lookup |
| P0 | ReliefWeb disaster/report event lookup |
| P0 | Provider base interfaces |
| P0 | Candidate merge and source provenance |
| P0 | Event folder creation on selection |
| P0 | ReliefWeb SDR download to `data/sdr/{slug}/` |
| P0 | Source index for downloaded SDR documents |
| P0 | GDACS KML parser |
| P0 | Hazard geometry output schema |
| P0 | Country candidate selection |
| P1 | JTWC/ATCF provider |
| P1 | Admin overlay and disjoint bands |
| P1 | WorldPop exposure |
| P1 | WorldPop baseline adapter |
| P1 | OSM baseline adapter |
| P2 | ADAM/OCHA-DAP exposure adapter |
| P2 | IBTrACS historical/backfill adapter |
| P2 | National/RSMC advisory adapter |
| P2 | Building raster exposure |
| P2 | COD-PS/OSM infrastructure exposure |
| P2 | Source disagreement scoring |
| P2 | Initial-impact map profile |
| P3 | PostGIS schema |
| P3 | NATS worker wrapper |
| P3 | Rust overlay engine evaluation |
