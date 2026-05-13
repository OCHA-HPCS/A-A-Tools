# Initial Impact Roadmap

> Last updated: 13 May 2026

## Reality Check - 13 May 2026

The 6 TC review found that the Initial Impact module is functionally broad but not yet operationally reliable for multi-country reporting. The existing work packages through II-12 and II-HR9 remain implemented, but several are now in **review/fix-required** state because generated outputs show country leakage and scenario mismatch.

Review source:

- `docs/reviews/6-tc-tests-review.md`

### What Is Complete

The following capabilities exist and have tests or working module implementations:

- provider framework for GDACS, ReliefWeb, CHD, IBTrACS, JTWC, and HDX;
- event workspace, activation, source index, stage runner, and CLI commands;
- GDACS hazard download/parser and local hazard geometry output;
- baseline registry and COD-AB/COD-PS/WorldPop/OSM adapters;
- disjoint wind-band overlay, population, building, infrastructure, confidence, source comparison, and output writers;
- Markdown, Excel, Word report exports;
- advanced map product generators and manifests;
- GDACS impact endpoint parsing and CHD comparison adapters.

### What Must Be Fixed Before Operational Use

The six-event output review exposed five blocking issues:

1. **Country leakage:** one country's boundary file can be copied/reused for every ISO3 in an event, so admin units are relabeled as other countries.
2. **Country-specific reporting gap:** reports need full-event scope plus country, national, admin1, and admin2 sections with clear data gaps.
3. **Geometry scenario mismatch:** validated GDACS wind-radii geometry is not consistently preferred over synthetic/local track buffers.
4. **Unsafe population fallback:** large-country runs can emit default proportional estimates such as 50,000/100,000 per admin unit.
5. **Source comparison inconsistency:** `source_comparison.json` can disagree with `initial_impact.json` totals.

Until II-HR10 and II-HR11 below are complete, treat current outputs as diagnostic/prototype outputs, not operational estimates.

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
12. produce `initial_impact.json`, admin CSV, SDR manifest/source index, and a first map;
13. export the final Initial Impact package as Markdown, Excel, and Word products for analysts and coordination briefings.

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
| II-00.01 | P0 | Repo package skeleton and config paths | none | `scripts/initial_impact/` | done |
| II-00.02 | P0 | Core schemas and JSON validators | II-00.01 | `schemas.py`, schema tests | done |
| II-00.03 | P0 | Fixture strategy and sample event files | II-00.01 | `tests/fixtures/initial_impact/` | done |
| II-01.01 | P0 | Provider base interfaces | II-00.02 | `providers/base.py` | done |
| II-01.02 | P0 | Candidate registry writer | II-00.02 | `data/events/_registry/candidates.json` | done |
| II-01.03 | P0 | GDACS event provider | II-01.01 | candidate records with GDACS IDs | done |
| II-01.04 | P0 | ReliefWeb event provider | II-01.01 | candidate records with ReliefWeb IDs | done |
| II-01.05 | P0 | Candidate merge and provenance | II-01.02, II-01.03, II-01.04 | merged candidate records | done |
| II-01.06 | P0 | Event selection workspace | II-01.05 | `data/events/{slug}/` folders | done |
| II-01.07 | P0 | A&A Cell activation gate | II-01.06 | `activation.json`, stage checklist | done |
| II-02.01 | P0 | Stage runner and status files | II-01.07 | `stage_status.json` | done |
| II-02.02 | P0 | Analyst CLI shell | II-02.01 | `cli.py list-stages/status/run-stage` | done |
| II-03.01 | P0 | Source index writer | II-01.06 | `source_index.json` | done |
| II-03.02 | P0 | ReliefWeb SDR downloader | II-03.01, II-01.04 | `data/sdr/{slug}/manifest.json` | done |
| II-04.01 | P0 | GDACS hazard product downloader | II-01.03 | raw KML/GeoJSON files | done |
| II-04.02 | P0 | GDACS geometry parser | II-04.01, II-00.03 | `hazard_geometry.json` | done |
| II-05.01 | P0 | ADM0 candidate country detection | II-04.02 | candidate ISO3 list | done |
| II-05.02 | P0 | Operator country selection | II-05.01 | `country_selection.json` | done |
| II-06.01 | P0 | Baseline registry | II-00.02 | `baseline_index.json` | done |
| II-06.02 | P0 | HDX dataset search/download helper | II-06.01 | HDX metadata records | done |
| II-06.03 | P0 | COD-AB baseline adapter | II-06.02, II-05.02 | processed admin boundaries | done |
| II-06.04 | P1 | Hazard/admin overlay and disjoint bands | II-04.02, II-06.03 | `exposure_admin.csv` geometry fields | done |
| II-07.01 | P1 | WorldPop baseline adapter | II-06.01, II-05.02 | population raster index | done |
| II-07.02 | P1 | Population exposure by admin/band | II-06.04, II-07.01 | population columns in outputs | done |
| II-07.03 | P2 | Building exposure | II-07.02 | building exposure columns | done |
| II-07.04 | P1 | WorldPop 100m constrained raster upgrade | II-07.02 | 100m population exposure | done |
| II-07.05 | P1 | COD-PS dasymetric population adjustment | II-07.04 | census-calibrated SIDS exposure | done |
| II-08.01 | P1 | COD-PS baseline adapter | II-06.02, II-05.02 | processed COD-PS layers | done |
| II-08.02 | P1 | OSM fallback adapter | II-06.01, II-05.02 | OSM infrastructure cache | done |
| II-08.03 | P1 | Infrastructure exposure | II-06.04, II-08.01 | health, education, road exposure | done |
| II-09.01 | P1 | Initial impact result writer | II-07.02, II-08.03 | `initial_impact.json` | done |
| II-09.02 | P1 | Confidence and data-gap scoring | II-09.01 | confidence fields | done |
| II-09.03 | P2 | Map output profile | II-09.01 | `initial_impact.png` | done |
| II-09.04 | P2 | GDACS exposure comparison adapter | II-09.01 | A&A Cell vs GDACS comparison | done |
| II-10.01 | P2 | GDACS historical TC event collector | II-09.01 | `data/events/_historical/` archive | done |
| II-10.02 | P2 | A&A Cell model validation run | II-10.01, II-07.04 | validation report, per-event comparison | done |
| II-10.03 | P2 | Confidence calibration from historical data | II-10.02 | calibrated confidence scoring | done |
| II-10.04 | P3 | Rust boundary evaluation | II-10.03 | performance recommendation | not-started |
| II-11.01 | P0 | Initial Impact report data model | II-09.01, II-HR6.01 | report section model and exporter inputs | done |
| II-11.02 | P0 | Markdown Initial Impact report export | II-11.01 | `initial_impact_report.md` | done |
| II-11.03 | P0 | Excel Initial Impact workbook export | II-11.01 | `initial_impact_workbook.xlsx` | done |
| II-11.04 | P0 | Word Initial Impact report export | II-11.02 | `initial_impact_report.docx` | done |
| II-11.05 | P0 | Final pipeline command and report smoke tests | II-11.02, II-11.03, II-11.04 | `export-report` CLI and `run-stage` integration | done |
| II-12.01 | P1 | Map config and style profiles | II-09.03 | `map_config.py` with profile definitions | done |
| II-12.02 | P1 | Integrate contextily basemaps into Initial Impact maps | II-12.01 | ESRI-basemapped overview map | done |
| II-12.03 | P1 | Saffir-Simpson track detail map | II-12.02 | color-coded track with wind radii and date labels | done |
| II-12.04 | P1 | Population exposure choropleth map | II-12.02 | admin units colored by exposure level | done |
| II-12.05 | P2 | Infrastructure overlay map | II-12.02, II-08.03 | health/education/road point overlay | done |
| II-12.06 | P2 | Confidence/data gap visualization map | II-12.02, II-09.02 | admin units colored by confidence | done |
| II-12.07 | P2 | Inset location map generator | II-12.02 | regional context inset for overview maps | done |
| II-12.08 | P1 | Map manifest and report embed helpers | II-12.02, II-11.01 | `map_manifest.json`, DOCX/Excel image insertion | done |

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
| Historical exposure & model validation | II-10.* | `docs/modules/initial-impact/10-historical-exposure-model.md` |
| Validation results (SINLAKU/FUNG-WONG) | II-10.02 | `docs/VALIDATION_RESULTS.md` |
| Database sink specification | II-HR6.01 | `docs/modules/initial-impact/11-database-sink.md` |
| Final report exports | II-11.* | `docs/modules/initial-impact/12-report-exports.md` |
| Advanced mapping for reports | II-12.* | `docs/modules/initial-impact/13-advanced-mapping.md` |
| Implementation hardening review | II-HR.* | `docs/reviews/initial-impact-hardening-review-2026-05-11.md` |
| Country-specific processing and output scope | II-HR10.*, II-HR11.01-II-HR11.04 | `docs/modules/initial-impact/14-country-specific-processing.md` |
| Six-TC regression validation | II-HR11.05 | `docs/modules/initial-impact/15-six-tc-validation-regression.md` |
| 6 TC test review | II-HR10.*, II-HR11.* | `docs/reviews/6-tc-tests-review.md` |

Developer rule: every implementation PR should reference at least one roadmap ID and one detailed spec file.

## Next Work Before A Full Operational Pipeline Run

Report exports (II-11.*), advanced mapping (II-12.*), and HR9 source comparison are implemented. The six-TC review shows those features are not enough for operational use until country scoping, hazard scenario selection, population fallback rules, and regression validation are fixed.

Immediate blocking work:

1. `II-HR10.*` — fix country-boundary integrity, per-country baseline loading, GDACS-first geometry selection, proximity scenario separation, unsafe fallback blocking, and source comparison reconciliation.
2. `II-HR11.01`-`II-HR11.04` — create country-scoped output, report, export, and map products.
3. `II-HR11.05` — add six-TC regression validation for Sinlaku, Maila, Gezani, Fung-Wong, Kalmaegi, and Melissa.
4. `II-10.04` — Rust boundary evaluation (P3, **DEFERRED** until Python geospatial processing becomes a measured bottleneck).
5. Platform extraction: PostGIS persistence, NATS workers, broader A&A Cell Activation API — **DEFERRED** until the six-TC validation suite passes and several real activations confirm the local analyst workflow.

> **Deferral rationale (2026-05-12):** The pipeline runs both configured events
> (sinlaku-fsm, maila-slb) end-to-end locally in under 30 seconds each. There is
> no performance bottleneck justifying Rust, and no multi-user concurrency need
> justifying platform extraction. Revisit after 5+ activations or if runtime
> exceeds 5 minutes per event.

The pipeline is feature-complete enough for testing and review, but it is not operationally complete for analyst estimates until II-HR10 and II-HR11 are complete.

## Hardening Rounds Before Platform Extraction

These rounds should happen before Rust optimization, PostGIS persistence, NATS workers, or broader A&A Cell Activation API extraction. The code is already beyond the first prototype stages; the next risk is operational reliability.

| ID | Priority | Work package | Depends on | Main output | Status |
|---|---|---|---|---|---|
| II-HR0.01 | P0 | Progress and repo hygiene reality sync | II-10.03 | updated progress docs, ignored/generated artifact policy | done |
| II-HR0.02 | P0 | Stale command and encoding cleanup | II-HR0.01 | corrected examples, normalized docs | done |
| II-HR1.01 | P0 | Output path contract alignment | II-04.02, II-05.02 | canonical path tests for geometry and country selection | done |
| II-HR1.02 | P0 | Stage status integrity | II-02.01, II-09.01 | accurate stage transitions and warning states | done |
| II-HR1.03 | P0 | Complete `run-stage` workflow wiring | II-HR1.02 | every canonical stage runnable by stage ID | done |
| II-HR2.01 | P0 | Missing-data fallback policy | II-09.02 | source status and data-gap schema updates | done |
| II-HR2.02 | P0 | CHD/OCHA estimate optional path | II-HR2.01 | exposure run continues without external estimate | done |
| II-HR2.03 | P0 | COD-PS unavailable fallback to WorldPop TIFF | II-HR2.01, II-07.04 | population exposure without COD-PS adjustment | done |
| II-HR2.04 | P0 | COD-AB, OSM, SDR partial-failure handling | II-HR2.01 | completed-with-warnings and clear analyst messages | done |
| II-HR2.05 | P1 | Provider retry, cache, and rate-limit behavior | II-HR2.01 | deterministic fallback tests | done |
| II-HR3.01 | P1 | Non-Pacific cyclone fixture expansion | II-HR1.01 | Indian Ocean, Caribbean, SE Asia fixtures | done |
| II-HR3.02 | P1 | Antimeridian, small-island, and multi-country geometry tests | II-HR3.01 | geospatial edge-case test suite | done |
| II-HR3.03 | P1 | Real small TIFF raster tests | II-HR3.01 | CRS, nodata, footprint, and pixel-edge validation | done |
| II-HR4.01 | P0 | Move COD-PS adjustment out of validation package | II-07.05 | production-owned COD-PS scale-factor module | done |
| II-HR4.02 | P0 | Confidence evidence accuracy | II-HR2.01, II-HR4.01 | confidence uses actual geometry/source/COD-PS metadata | done |
| II-HR4.03 | P1 | Source disagreement state model | II-HR4.02 | matched/no-estimate/not-comparable/conflict states | done |
| II-HR5.01 | P1 | End-to-end analyst workflow test | II-HR1.03, II-HR2.04 | one full offline event run from selection to map | done |
| II-HR5.02 | P1 | Operational status and next-action UX | II-HR5.01 | analyst-readable status command improvements | done |
| II-HR6.01 | P2 | Database sink specification only | II-HR4.02, II-HR5.01 | PostGIS-ready activation/exposure schema draft | done |
| II-HR7.01 | P0 | Report exports hardening (II-11) | II-11.05 | unused import cleanup, path safety, corrupt PNG guard, dedup fix | done |
| II-HR7.02 | P0 | Advanced mapping hardening (II-12) | II-12.08 | global profile mutation fix, zero-wind/coord guards, redundant branch removal | done |
| II-HR8.01 | P0 | Path traversal prevention | II-HR7.02 | slug/ISO3 validation in paths.py, regex guards on all path constructors | done |
| II-HR8.02 | P0 | Provider failure resilience | II-HR8.01 | error aggregation in discover-events, all-provider-failure exit code | done |
| II-HR8.03 | P1 | Registry deduplication | II-HR8.01 | provider record dedup by (provider, event_id) tuple | done |
| II-HR8.04 | P1 | CRS validation warning | II-HR8.01 | population raster CRS != EPSG:4326 warning in RasterReader | done |
| II-HR8.05 | P1 | Overlay failure tracking | II-HR8.01 | intersection failure counter + summary log in overlay | done |
| II-HR8.06 | P2 | Unused import cleanup (cli.py) | II-HR8.01 | removed dead `import json` | done |
| II-HR9.01 | P0 | GDACS impact population via export/getimpact | II-09.04 | per-country and per-buffer population from GDACS TC impact endpoints | done |
| II-HR9.02 | P0 | CHD/GDACS cross-reference in pipeline output | II-HR9.01 | `source_comparison.json` with GDACS, CHD, A&A Cell estimates | done |
| II-HR9.03 | P0 | Report exports show multi-source comparison | II-HR9.02, II-11.* | Markdown/Word/Excel tables with per-country GDACS breakdown | done |
| II-HR9.04 | P0 | GDACS impact endpoint error handling and tests | II-HR9.01 | timeout/404/malformed response guards, hardening test suite | done |
| II-HR9.05 | P1 | CHD adapter failure resilience tests | II-HR9.02 | network failure, malformed JSON, missing fields | done |
| II-HR9.06 | P1 | Source comparison report model hardening | II-HR9.03 | zero-population, partial-data, missing-country edge cases | done |
| II-HR10.01 | P0 | Country-boundary integrity guard | II-06.03, II-06.04 | fail run when boundary ISO3/P-code/ADM0 does not match selected country | not-started |
| II-HR10.02 | P0 | Per-country baseline config and loader | II-HR10.01 | country-specific boundary/raster paths, no event-level shapefile copied across ISO3s | not-started |
| II-HR10.03 | P0 | No cross-country admin duplicate validation | II-HR10.02, II-09.01 | tests ensuring same admin P-code cannot appear under multiple ISO3s | not-started |
| II-HR10.04 | P0 | GDACS-first hazard geometry selection | II-04.02, II-HR9.01 | GDACS wind radii used when GDACS ID exists; synthetic buffers marked fallback | not-started |
| II-HR10.05 | P0 | Proximity scenario separation | II-06.04, II-09.01 | direct exposure totals exclude proximity-only admin units unless selected scenario says otherwise | not-started |
| II-HR10.06 | P0 | Large-country fallback block | II-07.02 | no default proportional estimates for large countries without explicit population source | not-started |
| II-HR10.07 | P0 | Initial impact/source comparison reconciliation | II-HR9.02, II-11.01 | source comparison total equals report scenario total | not-started |
| II-HR11.01 | P0 | Country-scoped output schema | II-09.01 | `country_impacts[]`, national summary, admin1/admin2 sections, data gaps | not-started |
| II-HR11.02 | P0 | Country-specific report model | II-HR11.01, II-11.01 | report model exposes full-scope and per-country sections | not-started |
| II-HR11.03 | P0 | Country-specific report exports | II-HR11.02 | Markdown/Excel/Word include full scope, national, admin1, admin2 and gaps | not-started |
| II-HR11.04 | P1 | Country-specific map products | II-HR11.01, II-12.08 | full-event map plus per-country admin1/admin2 maps | not-started |
| II-HR11.05 | P0 | Six-TC regression suite | II-HR10.*, II-HR11.01 | Sinlaku, Maila, Gezani, Fung-Wong, Kalmaegi, Melissa expected-behavior tests | not-started |

### 6 TC Review Follow-Up Packages

The II-HR10 and II-HR11 packages supersede the previous "pipeline is operationally complete" statement. Their acceptance criteria are detailed in:

- `docs/modules/initial-impact/14-country-specific-processing.md`
- `docs/modules/initial-impact/15-six-tc-validation-regression.md`

Operational readiness is restored only when:

1. each selected country loads its own validated boundary and population inputs;
2. no admin P-code appears under multiple ISO3s in one output;
3. GDACS geometry is used for GDACS-backed TC events unless an analyst explicitly selects a fallback scenario;
4. proximity/admin-at-risk rows are separated from direct wind-exposure rows;
5. source comparison totals reconcile with the exported report scenario;
6. the six TC regression suite passes.

### Missing-Data Operating Rules

The module must assume source gaps are normal, especially outside the Pacific. A run should fail only when the required minimum data for the requested stage is absent.

| Data source unavailable | Required behavior |
|---|---|
| OCHA CHD or other external exposure estimate | Continue with local exposure estimate; mark source comparison as `no_external_estimate` |
| COD-PS | Use WorldPop TIFF directly; set COD-PS adjustment to not applied; add a data gap |
| COD-AB | Try alternate HDX resource/cache; if no admin boundary exists, fail admin exposure for that country with a clear status |
| OSM/Overpass | Continue population exposure; mark infrastructure layers unavailable and keep retry/cache metadata |
| ReliefWeb SDR | Continue with `sdr.status = no_reports_found`; preserve query metadata |
| WorldPop TIFF | Try configured fallback year/resolution; if no raster exists, fail population exposure for that country |

Acceptance for II-HR2: missing optional sources must produce analyst-readable messages, machine-readable data gaps, and confidence penalties without crashing the full event workflow.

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
- Compare against OCHA CHD/GDACS/ADAM exposure estimates where available.
- Write `initial_impact.json`.
- Generate first `initial_impact.png` map.
- Add source index records for datasets used, including ReliefWeb SDR, COD, WorldPop, OSM/COD-PS, and hazard geometry.

Acceptance:

- Event summary lists selected countries, exposed population, infrastructure exposure, confidence, source disagreement, and data gaps.
- Map and CSV are generated from the same structured output.

### Milestone 10 - Platform Extraction Decision

**STATUS: DEFERRED** (2026-05-12)

Goal: decide whether to keep module in A-A-Tools or extract.

Decision criteria:

- ✓ Works on at least two historical cyclone events (sinlaku-fsm, maila-slb).
- ✓ Can rerun deterministically from stored sources.
- ✓ Runtime is acceptable for activation use (<30s per event).
- ✓ Output contracts are stable.
- ✓ The module has tests for parser, country selection, overlay, and output validation.

**Decision:** Keep in A-A-Tools. Platform extraction is deferred until we have
5+ real activations demonstrating multi-user concurrency needs or performance
limits. The `run_pipeline.py` offline runner provides the analyst workflow.

---

### Milestone 11 - Enhanced Reporting & Multi-Event Validation

**STATUS: COMPLETE** (2026-05-13)

Goal: enrich reports with external intelligence, charts, and AI narrative; validate pipeline across diverse events.

#### II-11.01 ReliefWeb Report Discovery

| Field | Value |
|---|---|
| Status | `complete` |
| Module | `scripts/initial_impact/reliefweb_download.py` |

- Fetches ReliefWeb reports by country ISO3, event name, GLIDE number, and GDACS ID.
- Catalogues reports in `source_index.json` for downstream use in narrative and background sections.

#### II-11.02 Report Charts

| Field | Value |
|---|---|
| Status | `complete` |
| Module | `scripts/initial_impact/charts.py` |

- Generates 3 chart types: population by wind band, source comparison, admin exposure.
- Output as PNG for embedding in Word/Markdown reports.

#### II-11.03 AI-Powered Narrative Generation

| Field | Value |
|---|---|
| Status | `complete` |
| Module | `scripts/initial_impact/narrative.py` |

- Uses OpenAI API (when `OPENAI_API_KEY` set) to generate situation overview, humanitarian impact, and background context sections.
- Template-based fallback when no API key is available.

#### II-11.04 Enhanced Export (Markdown & Word)

| Field | Value |
|---|---|
| Status | `complete` |
| Modules | `export_markdown.py`, `export_word.py` |

- Added chart embedding, humanitarian impact section, background context section, ReliefWeb reports table.
- Total population exposure row in all report formats.

#### II-11.05 Proximity Inclusion Fix

| Field | Value |
|---|---|
| Status | `complete` |
| Module | `run_pipeline.py` |

- Fixed proximity inclusion to work when zero direct exposure records exist (near-miss storms).
- Added `make_valid()` on band union before buffering.

#### II-11.06 Multi-Event Pipeline Validation

| Field | Value |
|---|---|
| Status | `complete` |

Validated pipeline across 5 events (2 existing + 3 new):

| Event | Basin | Countries | Pop Exposed | Admin Units | Output |
|---|---|---|---|---|---|
| sinlaku-fsm | WP | FSM | ~4,200 | 4 | ✓ |
| maila-slb | SP | SLB | ~24,000 | 12 | ✓ |
| melissa-jam | NA | JAM/HTI | ~34,000 | 6 | ✓ |
| fungwong-phl | WP | PHL | 366,679 | 4 (proximity) | ✓ |
| kalmaegi-vnm | WP | VNM/KHM | 200,000 | 4 | ✓ |

If yes, extract to:

```text
workers/initial-impact-python/
```

If performance is insufficient, evaluate a Rust overlay engine that keeps the same input/output contracts. **NOTE:** Currently not needed — Python with shapely handles the workload in seconds.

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
python scripts/initial_impact/cli.py export-report sinlaku-fsm --formats md,xlsx,docx
python scripts/initial_impact/cli.py status sinlaku-fsm
```

The same workflow should also support a single-stage rerun:

```bash
python scripts/initial_impact/cli.py run-stage sinlaku-fsm 07-run-exposure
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
| P1 | ~~JTWC/ATCF provider~~ (Sprint 8) |
| P1 | ~~Admin overlay and disjoint bands~~ (Sprint 6) |
| P1 | ~~WorldPop exposure~~ (Sprint 6) |
| P1 | ~~WorldPop baseline adapter~~ (Sprint 5) |
| P1 | ~~OSM baseline adapter~~ (Sprint 5) |
| P2 | ~~ADAM/OCHA CHD exposure adapter~~ (Sprint 8) |
| P2 | ~~IBTrACS historical/backfill adapter~~ (Sprint 8) |
| P2 | National/RSMC advisory adapter |
| P2 | ~~Building raster exposure~~ (Sprint 7) |
| P2 | ~~COD-PS/OSM infrastructure exposure~~ (Sprint 6) |
| P2 | Source disagreement scoring |
| P2 | ~~Initial-impact map profile~~ (Sprint 7) |
| P3 | PostGIS schema |
| P3 | NATS worker wrapper |
| P3 | Rust overlay engine evaluation |
