# Initial Impact Code And Test Hardening Review

> Review date: 11 May 2026  
> Scope: `scripts/initial_impact/`, `scripts/validation/`, `tests/test_initial_impact.py`, `tests/test_validation.py`, and linked Initial Impact documentation.

## Executive Summary

The Initial Impact project has moved well beyond the first three roadmap milestones. The repository now has event discovery, activation, SDR download, hazard geometry, country selection, COD-AB/COD-PS/WorldPop/OSM baseline adapters, exposure calculation, map output, GDACS comparison, historical collection, validation, and confidence calibration modules.

The current Initial Impact unit and fixture suite passes:

```text
pytest tests/test_initial_impact.py tests/test_validation.py tests/test_hardening_hr3_hr5_hr6.py -q
302 passed, 604 warnings
```

The main risk is not missing code volume. The risk is operational hardening: missing data should be treated as normal, stage status must reflect reality, output paths must match specs, tests need broader geography and provider edge cases, and confidence scoring must not overstate certainty when optional sources are absent.

## Implementation Update - 11 May 2026

The first hardening fixes have been implemented and verified with the focused test suite:

- `hazard_geometry.json` and `country_selection.json` now resolve under `data/events/{slug}/impact/`.
- `completed_with_warnings` is available as a stage state and satisfies dependencies.
- Automatable stages are wired into `run-stage`; interactive stages now provide usage hints.
- COD-PS adjustment logic moved from validation code into production initial-impact baseline code.
- Generated validation caches and debug scratch files are covered by ignore rules.
- Commit `fa643a5` adds the HR-2/HR-4.02 follow-up: structured data gaps, evidence metadata, graceful fallbacks, optional CHD/OCHA comparison handling, COD-PS fallback to WorldPop, source disagreement states, and confidence evidence accuracy.
- Commit `a7296f8` completes HR-3, HR-5, and HR-6: non-Pacific fixtures, geospatial edge-case tests, end-to-end workflow/status tests, and the database sink specification.

The findings below are retained as review history. All documented Initial Impact hardening rounds are now complete; future work should be tracked as new roadmap items rather than HR follow-up.

## Reality Check

| Area | Current reality | Action needed |
|---|---|---|
| Roadmap sequence | Work packages through II-10.03 are marked done and code exists for most of them | Add hardening rounds before P3 platform extraction/Rust work |
| Progress document | `docs/INITIAL_IMPACT_PROGRESS.md` is stale in places and reports older test counts such as 220 tests | Normalize progress to the current 268-test baseline and remove stale sprint totals |
| Test suite | Strong fixture coverage, no network required, fast execution | Add integration/contract tests and more geography/provider diversity |
| Missing data | Some modules already degrade gracefully, but behavior is not consistently represented in stage status, confidence, and outputs | Define explicit fallback and data-gap rules |
| Stage runner | Stage definitions exist, but newer commands are not fully wired into `run-stage` | Make `run-stage` the primary analyst workflow |
| Output contracts | Some helper paths differ from linked specs | Align file locations or update specs and tests together |

## Key Findings

### High: Output Path Contracts Drift From Specs

The detailed specs say `hazard_geometry.json` and `country_selection.json` should live under `data/events/{slug}/impact/`, but `scripts/initial_impact/paths.py` currently resolves them at the event root. This can break dashboards, downstream APIs, and any developer coding against the spec rather than the helper.

Recommended fix: decide one canonical location, update `paths.py`, specs, tests, and any existing migration/compatibility reader in the same hardening round.

### High: Stage Status Can Become Misleading

`run-overlay` updates `06-prepare-baseline` with an overlay completion message, while the exposure work belongs under `07-run-exposure` or a dedicated overlay substage. Several newer operations also run outside the stage model. This makes the analyst status file less reliable than the CLI output.

Recommended fix: treat `stage_status.json` as an operational contract. Each CLI command should set the correct stage to `running`, `completed`, `completed_with_warnings`, `skipped`, or `failed`.

### High: Production Initial Impact Code Depends On Validation Code

`scripts/initial_impact/population.py` imports COD-PS adjustment helpers from `scripts.validation.cod_ps`. That reverses the intended dependency direction: validation should test production behavior, not provide production behavior.

Recommended fix: move COD-PS scale-factor logic into `scripts/initial_impact/baseline/` or a shared production module, then let validation import from there.

### High: Missing Data Needs First-Class Handling

Future events outside the Pacific may not have OCHA CHD estimates, COD-PS, complete COD-AB, usable OSM responses, or all requested WorldPop rasters. These should not be treated as unusual failures.

Recommended fallback policy:

| Missing source | Expected behavior |
|---|---|
| CHD/OCHA estimate absent | Continue with local exposure estimate; set `source_disagreement.status = no_external_estimate`; do not penalize the run as failed |
| COD-PS absent | Use WorldPop TIFF population directly; record `codps_adjustment.applied = false`; add a data gap |
| COD-AB absent or unusable | Try alternate HDX resources or cached boundaries; if still missing, block admin exposure and explain which ISO3 failed |
| OSM/Overpass unavailable | Continue population exposure; mark infrastructure layers as unavailable/stale; keep source error in manifest |
| ReliefWeb SDR absent | Continue event analysis with `sdr.status = no_reports_found`; preserve query terms and API response metadata |
| Provider timeout/rate limit | Retry with backoff, use cache if available, and mark output freshness |
| WorldPop TIFF absent | Try configured fallback year/resolution; if none exists, fail population exposure for that country with a clear data gap |

### Medium: `run-stage` Is Not Yet The Main Analyst Workflow

The roadmap says non-programmer analysts should run staged commands, but `run-stage` only handles a subset of stage IDs and several stages require manual command invocation. This gap will slow operational use and make progress tracking inconsistent.

Recommended fix: wire every canonical stage to a command handler, including selected-country baseline preparation, exposure, map output, GDACS comparison, and validation where applicable.

### Medium: Confidence Can Overstate Evidence

Confidence scoring appears to be called without passing actual geometry mode, and COD-PS availability can be inferred from a flag rather than confirmed applied factors. This can produce optimistic confidence when geometry is forecast-only, COD-PS was not available, or infrastructure data failed.

Recommended fix: compute confidence from explicit evidence metadata: geometry source/type, actual WorldPop raster metadata, actual COD-PS factor application, actual COD-AB level, infrastructure layer status, and source disagreement status.

### Medium: SDR And Provider Partial Failures Need Better Status Semantics

Some partial download failures are currently represented in manifests but can still mark the stage as completed. That is acceptable only if the status says `completed_with_warnings` and the warning is machine-readable.

Recommended fix: extend stage states and output schemas for partial success.

### Medium: Tests Are Green But Biased

The suite is valuable, fast, and deterministic, but it leans heavily on mocked services and a small set of Pacific cyclone fixtures. This can miss real-world behavior for other basins, languages, geometry patterns, and provider failures.

Recommended additions:

- Indian Ocean, Caribbean, Philippines, Bangladesh/Myanmar, Madagascar/Mozambique, and Central America cyclone fixtures.
- Antimeridian-crossing geometry tests.
- Southern Hemisphere wind-field and basin naming tests.
- ReliefWeb reports with no file attachment, HTML-only source, duplicate disaster links, and multilingual titles.
- GDACS events with multiple episodes and missing episode IDs.
- OSM timeout/rate-limit/cache fallback tests.
- WorldPop missing raster, nodata, CRS, out-of-bounds, and partial-footprint tests.
- COD-PS unavailable country tests.
- Schema contract tests that assert output locations and field names match documentation.

### Low: Repo Hygiene Issues Should Be Cleaned Before More Feature Work

There are untracked generated files under `data/validation/` and a debug helper `_debug_geom.py`. The progress document also contains mojibake characters in some rendered text. These are not blocking the module but will make review and developer onboarding harder.

Recommended fix: decide which generated validation artifacts are committed examples and which are ignored; remove debug scratch files or convert them into tests; normalize docs to UTF-8/ASCII where possible.

## Testing Gap Register

| Gap | Why it matters | Suggested test type |
|---|---|---|
| Full analyst workflow | Confirms non-programmers can run stages in order | End-to-end CLI fixture test |
| Output contract drift | Prevents docs/helpers/dashboard mismatch | Schema/path contract tests |
| Missing CHD/COD-PS/OSM/SDR | Normal outside well-covered countries | Unit and CLI fallback tests |
| Real provider contract drift | APIs change over time | Marked integration smoke tests |
| Raster correctness | Mock rasters hide CRS/nodata/pixel-edge issues | Small real TIFF fixtures |
| Geometry correctness | Storm polygons can cross borders and antimeridian | Property and fixture tests |
| Confidence evidence | Prevents overstated scores | Unit tests with explicit missing-source cases |
| Validation independence | Avoids circular production/validation dependencies | Import boundary test |

## Hardening Rounds

### HR-0: Reality Sync And Repo Hygiene

Goal: make repository state understandable before more implementation.

Tasks:

- Update progress documentation to current test count and actual completed modules.
- Add ignore/commit policy for generated validation outputs.
- Remove or convert scratch debug scripts.
- Verify stage examples use current stage IDs such as `07-run-exposure`.
- Normalize documentation encoding.

### HR-1: Contracts, Paths, And Stage Integrity

Goal: make outputs and progress status trustworthy.

Tasks:

- Align `hazard_geometry.json` and `country_selection.json` locations with specs.
- Add schema/path contract tests.
- Add `completed_with_warnings` and `skipped` stage states.
- Wire all canonical stages into `run-stage`.
- Ensure every CLI command updates the correct stage and records machine-readable errors.

### HR-2: Missing-Data And Provider Fallbacks

Goal: make incomplete source availability normal and explainable.

Tasks:

- Implement fallback rules for missing CHD/OCHA estimates, COD-PS, COD-AB, SDR, OSM, and WorldPop.
- Add per-source status blocks in output JSON.
- Ensure WorldPop TIFF is the default population fallback when COD-PS is unavailable.
- Add retry/backoff/cache behavior acceptance tests for providers.
- Add clear analyst messages for each missing-source condition.

### HR-3: Geography And Raster Correctness

Goal: reduce Pacific-only bias and geospatial calculation risk.

Tasks:

- Add non-Pacific cyclone fixtures.
- Add antimeridian, small island, large country, and multi-country tests.
- Validate CRS transformations and area calculations.
- Add real small TIFF fixtures for WorldPop-style raster behavior.
- Test nodata and partial-footprint behavior.

### HR-4: Confidence, Calibration, And Methodology

Goal: make confidence defensible.

Tasks:

- Move COD-PS adjustment logic into production modules.
- Track whether COD-PS factors were actually applied per country/admin unit.
- Pass actual geometry type/source into confidence scoring.
- Represent source disagreement as `matched`, `no_external_estimate`, `not_comparable`, or `conflict`.
- Separate model confidence from data availability confidence.

### HR-5: Operational Readiness

Goal: make the workflow usable by A&A Cell analysts.

Tasks:

- Add one-command dry-run for a selected event.
- Add resumable run behavior using existing cached data.
- Add manifest summary for all sources used and missing.
- Add performance budgets for exposure runs.
- Add an analyst-facing status command that explains next action.

### HR-6: Database Boundary Specification

Goal: prepare for platform/API work without prematurely coupling the prototype.

Tasks:

- Define a database sink spec for activations, events, sources, exposure results, data gaps, and confidence.
- Keep file outputs canonical until the schema is stable.
- Treat PostGIS persistence as a later adapter, not a replacement for local files during hardening.

## Recommendation

Do not start Rust or database implementation before HR-1 through HR-4 are complete. The current Python module is far enough along to harden against real operations. The next development effort should focus on correctness, status integrity, missing-data behavior, and broader test coverage.
