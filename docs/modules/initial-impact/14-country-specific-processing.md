# Country-Specific Processing And Output Scope

> Roadmap IDs: II-HR10.*, II-HR11.01-II-HR11.04  
> Status: not-started  
> Review basis: `docs/reviews/6-tc-tests-review.md`

## Objective

Fix the multi-country processing and reporting defects found in the six-TC review. The module must produce a full-event view and country-specific views without relabeling one country's admin units as another country's exposure.

## Problems To Fix

The review found blocking issues in generated outputs:

- Sinlaku shows Weno, Chuuk, and other FSM admin units under FSM, GUM, and MNP.
- Maila shows Solomon Islands admin units under both SLB and PNG.
- Kalmaegi shows Viet Nam admin units under VNM and KHM, with large default population-style estimates.
- Melissa shows Jamaica admin units under JAM, HTI, CUB, and BHS.
- Fung-Wong PHL is far below the previous validation estimate because the run used a proximity/local scenario rather than the validated GDACS wind-radii scenario.

These failures mean the output can look complete while being country-invalid.

## Required Output Scope

Every completed run must expose these scopes:

```yaml
event_summary:
  countries_in_scope: []
  countries_processed: []
  countries_with_data_gaps: []
  direct_exposure_total: 0
  proximity_context_total: 0
  selected_geometry_scenario: string
country_impacts:
  - iso3: string
    country_name: string
    processing_status: complete|complete_with_warnings|failed|not_selected
    selected_for_analysis: true
    boundary_source: string
    population_source: string
    geometry_scenarios: []
    national_summary: {}
    admin1_impacts: []
    admin2_impacts: []
    data_gaps: []
```

`event_summary` is the full-scope event view. `country_impacts[]` is the authoritative per-country view used by reports, exports, and maps.

## Boundary Contract

Implement II-HR10.01-II-HR10.03 as a hard contract:

- Baseline config must be keyed by `iso3` and `admin_level`.
- Event-level shapefiles must not be copied into every country baseline directory.
- Every loaded boundary feature must preserve `source_iso3`, `admin_level`, `pcode`, `parent_pcode`, `admin_name`, and source metadata.
- The loader must reject features when the configured ISO3 conflicts with source ADM0, source file metadata, COD P-code prefix, or ADM0 intersection.
- A single admin P-code must not appear under multiple ISO3s in one event output.
- If a selected country has no valid boundary, mark that country failed or data-gapped. Do not borrow another country's boundaries.

## Hazard Scenario Selection

Implement II-HR10.04 and II-HR10.05:

- If `gdacs_event_id` is present, GDACS wind radii are the default hazard geometry.
- Synthetic or local track buffers are allowed only as explicit fallback scenarios.
- Proximity/admin-at-risk output is a context scenario and must not be included in direct wind-exposure totals.

Use explicit scenario labels:

- `gdacs_wind_radii`
- `jtwc_observed_radii`
- `synthetic_track_buffer`
- `proximity_context`

Reports and source comparison must always name the selected scenario.

## Population Fallback Rules

Implement II-HR10.06:

- WorldPop or another explicit population raster/table is required for large-country population estimates.
- COD-PS adjustment is enabled by default when COD-PS is available and valid.
- Census-supplement fallback is allowed only for small-island contexts and must be flagged in confidence and data gaps.
- Default proportional estimates such as 50,000 or 100,000 per admin unit are not allowed for large countries.

If population data is unavailable, emit a data gap and withhold population totals for that country.

## Source Reconciliation

Implement II-HR10.07:

- `initial_impact.json`, `source_comparison.json`, and report exports must use the same selected scenario.
- A&A Cell totals in source comparison must equal the exported report scenario total.
- External sources such as GDACS or CHD may have separate country coverage, but that difference must be explicit.

## Reporting And Maps

Implement II-HR11.01-II-HR11.04:

- Markdown, Excel, and Word exports must include full-event scope, country sections, national summaries, admin1/admin2 tables, and data gaps.
- For multi-country events, maps must include one full-event overview and country-specific admin1/admin2 products where valid boundaries exist.
- When a country cannot be processed, reports must show the country as in scope with a clear data-gap reason.

## Acceptance Criteria

- Sinlaku has no FSM P-codes duplicated under GUM or MNP.
- Maila has no SLB wards duplicated under PNG.
- Kalmaegi has no VNM admin units under KHM and no default population estimates for large countries.
- Melissa has no Jamaica admin units under HTI, CUB, or BHS.
- Fung-Wong PHL defaults to GDACS wind-radii geometry when GDACS data is available.
- Source comparison totals reconcile with `initial_impact.json` for the selected A&A Cell scenario.
- Reports show full-event scope and per-country national/admin1/admin2 sections.

## Work Package Detail

| ID | Scope | Expected implementation |
|---|---|---|
| II-HR10.01 | Country-boundary integrity guard | Validate source ISO3, ADM0 relationship, P-code country, and geometry intersection before using boundary rows |
| II-HR10.02 | Per-country baseline config and loader | Load boundary and population inputs from country-specific config only |
| II-HR10.03 | No cross-country admin duplicate validation | Add output validation and tests for duplicate P-codes across ISO3s |
| II-HR10.04 | GDACS-first hazard geometry selection | Prefer GDACS wind radii when a GDACS ID exists |
| II-HR10.05 | Proximity scenario separation | Keep proximity context out of direct exposure totals |
| II-HR10.06 | Large-country fallback block | Fail or gap population estimates when large-country data is missing |
| II-HR10.07 | Initial impact/source comparison reconciliation | Ensure report, source comparison, and JSON outputs use the same selected scenario |
| II-HR11.01 | Country-scoped output schema | Add `country_impacts[]` and full-scope event summary |
| II-HR11.02 | Country-specific report model | Feed exports from country-scoped schema |
| II-HR11.03 | Country-specific report exports | Update Markdown, Excel, and Word exports |
| II-HR11.04 | Country-specific map products | Generate full-event and per-country maps |
