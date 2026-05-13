# Six-TC Validation Regression

> Roadmap ID: II-HR11.05  
> Status: not-started  
> Review basis: `docs/reviews/6-tc-tests-review.md`

## Objective

Turn the six-storm review into a regression suite that prevents country leakage, scenario mismatch, unsafe fallback estimates, and report/source comparison divergence from returning.

The suite covers:

- Sinlaku
- Maila
- Gezani
- Fung-Wong
- Kalmaegi
- Melissa

## Regression Manifest

Create a fixture manifest with explicit scenario expectations:

```yaml
events:
  - slug: fungwong-phl
    countries: [PHL]
    default_scenario: gdacs_wind_radii
    expected_direct_population_range:
      min: 50000000
      max: 80000000
    forbidden_scenarios_for_direct_total:
      - proximity_context
```

The manifest should support per-country expectations, expected data gaps, forbidden duplicated P-codes, and scenario-specific population ranges.

## Event Expectations

### Sinlaku

- FSM admin units must not appear under GUM or MNP.
- If GDACS country breakdown excludes FSM, the report must say so instead of forcing a country match.
- A&A Cell estimates must be scenario-labeled and comparable only against the matching source scope.

### Maila

- Solomon Islands wards must not appear under PNG.
- PNG must use real PNG boundaries or be marked as a country-level data gap.
- Local/ground-informed SLB scope must remain separate from the full-event multi-country scope.

### Gezani

- MDG and MOZ must be processed as separate country sections.
- `initial_impact.json` and `source_comparison.json` must reconcile for the selected A&A Cell scenario.
- Population sources must be recorded per country.

### Fung-Wong

- PHL must use GDACS wind-radii geometry by default when GDACS data is available.
- The previous validation expectation is around 66.1M people for the PHL GDACS wind-radii scenario.
- A proximity-only total near the current 366,679 result is a failed regression when reported as direct exposure.

### Kalmaegi

- Viet Nam admin units must not appear under KHM.
- No large-country default proportional estimate is allowed.
- VNM, KHM, PHL, LAO, and THA must be separated into country sections or marked with country-specific data gaps.

### Melissa

- Jamaica admin units must not appear under HTI, CUB, or BHS.
- Initial impact and source comparison totals must reconcile for the selected scenario.
- CHD comparison must be scenario-aware and not silently compared against a different A&A Cell scope.

## Required Tests

Add focused tests before broad end-to-end tests:

| Test | Purpose |
|---|---|
| `test_country_boundary_integrity` | Fails when loaded boundary metadata does not match selected ISO3 |
| `test_no_admin_pcode_cross_iso_duplicates` | Fails when a P-code appears under multiple ISO3s in one output |
| `test_report_country_sections_match_rows` | Verifies every output row is represented in the correct country report section |
| `test_fungwong_validation_regression` | Ensures GDACS wind-radii scenario is selected and population falls in expected range |
| `test_kalmaegi_no_default_population_for_large_country` | Blocks default 50,000/100,000-style large-country estimates |
| `test_source_comparison_consistency` | Ensures source comparison A&A Cell totals equal the report scenario total |
| `test_proximity_not_in_direct_exposed_total` | Keeps proximity context separate from direct wind exposure |
| `test_gdacs_geometry_preferred_when_event_id_exists` | Ensures GDACS-backed events default to GDACS geometry |
| `test_six_tc_regression_manifest` | Runs event-specific expectations from the manifest |

## Acceptance Criteria

- All six events pass the manifest-based regression suite.
- Any country missing valid boundaries or population inputs is reported as a data gap, not filled with another country's data.
- Every exported report contains full-event and per-country sections.
- Direct exposure and proximity context remain separate in JSON, CSV, maps, and reports.
- Source comparison tables use the same A&A Cell scenario as the exported report.
- Regression failures produce analyst-readable messages naming the event, country, scenario, and violated rule.

## Implementation Notes

- Prefer small deterministic fixtures for boundary integrity and scenario selection tests.
- Use full six-event runs only for final regression coverage because they are slower and depend on larger fixture data.
- Keep expected population ranges broad enough to allow data-source updates, but tight enough to catch scenario swaps and fallback estimates.
