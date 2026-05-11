# II-07 Population And Buildings Spec

> Last updated: 11 May 2026

## Scope

Roadmap IDs: `II-07.01`, `II-07.02`, `II-07.03`, `II-07.04`, `II-07.05`.

Estimate population and building exposure by selected admin unit and hazard band.

## EPIC Reference

EPIC file:

- `epic_core/src/services/worldpop.rs`

Useful EPIC behavior:

- constructs WorldPop URLs from ISO3;
- clips raster reads to hazard bbox;
- keeps raster values, width, height, transform, and inverse transform in memory;
- performs polygon zonal sums by checking pixel centers;
- reuses the same raster service interface for population and building counts.

## Inputs

- `country_selection.json`;
- `hazard_geometry.json`;
- selected-country `baseline_index.json`;
- processed COD-AB boundaries;
- WorldPop population raster;
- optional building-count raster.

## WorldPop Baseline

Store:

```text
data/baseline/{ISO3}/worldpop/raw/
data/baseline/{ISO3}/worldpop/processed/
```

Registry fields must include:

- year;
- resolution;
- constrained/unconstrained flag where known;
- source URL;
- local path;
- clip bbox;
- checksum;
- no-data policy.

### R2025A Resolution Selection (II-07.04)

WorldPop R2025A provides both 100m and 1km constrained rasters. Resolution
selection is critical for accuracy on small island developing states (SIDS).

| Resolution | URL pattern | Best for |
|---|---|---|
| 100m R2025A | `.../R2025A/{year}/{ISO3}/v1/100m/constrained/...` | SIDS — atolls < 1 km² |
| 1km R2025A | `.../R2025A/{year}/{ISO3}/v1/1km_ua/constrained/...` | Large countries — efficient processing |

**Auto-selection logic:**

```python
SIDS_PREFER_100M = {"FSM", "MHL", "PLW", "KIR", "TUV", "NRU", "TON",
                     "WSM", "MNP", "GUM", "SLB", "VUT", "FJI"}

def _resolve_resolution(iso3, resolution):
    if resolution in ("100m", "1km"): return resolution
    return "100m" if iso3.upper() in SIDS_PREFER_100M else "1km"
```

**Fallback chain:** 100m constrained → 1km constrained → unconstrained.

**CLI override:** `--worldpop-resolution auto|100m|1km` on `run-exposure`.

**Validated result:** 100m captures more islet pixels for FSM but still undercounts
by ~31% on Chuuk — COD-PS dasymetric adjustment (II-07.05) is required for
accurate SIDS exposure.

### Population Fallback Rules

Population exposure must work beyond Pacific countries where COD-PS may not exist.

| Availability | Required behavior |
|---|---|
| COD-PS available and matched to admin1 | Apply dasymetric scale factors and record factor metadata |
| COD-PS unavailable or unmatched | Use WorldPop TIFF directly and add a COD-PS data gap |
| 100m WorldPop unavailable | Try 1km constrained WorldPop |
| Constrained WorldPop unavailable | Try configured unconstrained WorldPop fallback |
| No WorldPop TIFF available | Fail population exposure for that country with a machine-readable error |

The absence of COD-PS must not block population exposure when a WorldPop TIFF is available.

### SIDS Boundary Simplification

For admin boundary overlays, SIDS countries require finer simplification
tolerance (0.0001°) than mainland countries (0.001°) to preserve atoll
geometry. At 0.001°, Chuuk loses 1.9% of its area.

## COD-PS Dasymetric Population Adjustment (II-07.05)

WorldPop constrained rasters systematically undercount populations on small
islands where many islets fall between pixel centers. The COD-PS dasymetric
adjustment corrects this using official census data.

### Algorithm

Standard dasymetric proportional fitting, per admin1:

```
wp_raw   = WorldPop zonal sum within admin1 boundary
codps    = official census population for admin1
factor   = codps / wp_raw   (clamped to [0.5, 10.0])
adjusted = raw_band_exposure × factor
```

This preserves WorldPop's spatial distribution (where people live within the
admin1 unit) while scaling the magnitude to match official census totals.

### Two-Pass Pipeline

1. **Pass 1:** Compute raw WorldPop zonal sums per admin1 across all bands → derive scale factors.
2. **Pass 2:** For each band×admin1 intersection, multiply raw exposure by the admin1's scale factor.

### Census Data Registry

Hardcoded in `validation/cod_ps.py` with expansion path to HDX COD-PS API:

| Country | Source | Year | Admin1 units |
|---|---|---|---|
| FSM | FSM 2023 Census (stats.gov.fm) | 2023 | Yap, Chuuk, Pohnpei, Kosrae |
| GUM | US Census Bureau 2020 | 2020 | Guam (single unit) |
| MNP | US Census Bureau 2020 | 2020 | Saipan, Tinian, Rota |
| MHL | US Census Bureau 2020 | 2020 | Majuro, Ebeye |
| PLW | US Census Bureau 2020 | 2020 | Palau (single unit) |

### Validated Factors

| Country | Admin1 | Census | WorldPop 100m | Factor |
|---|---|---:|---:|---:|
| FSM | Yap | 10,739 | 8,205 | 1.309 |
| FSM | Chuuk | 33,885 | 23,222 | 1.459 |
| FSM | Pohnpei | 26,102 | 36,656 | 0.712 |
| FSM | Kosrae | 5,092 | 7,054 | 0.722 |

**CLI option:** `--no-codps` disables the adjustment.

## Exposure Calculation

For each selected admin unit and disjoint band:

1. Intersect admin geometry with band geometry.
2. **Clip intersection to raster footprint** to avoid out-of-bounds errors.
3. Sum positive population values using `all_touched=True` to capture edge pixels on atolls.
4. **Apply COD-PS scale factor** if available for the country/admin1.
5. Repeat for building raster when available.
6. Round final values, but preserve processing notes.

## Output Columns

Add to `initial_impact_admin.csv`:

- `population_wind_34kt_exclusive`;
- `population_wind_50kt_exclusive`;
- `population_wind_64kt_exclusive`;
- `population_wind_34kt_cumulative`;
- `population_wind_50kt_cumulative`;
- `population_wind_64kt_cumulative`;
- `buildings_wind_34kt_exclusive`;
- `buildings_wind_50kt_exclusive`;
- `buildings_wind_64kt_exclusive`.

## Acceptance

- Raster clipping uses selected event bbox, not full global rasters.
- Population exposure is computed for selected countries only.
- Missing building raster does not fail population exposure.
- Missing COD-PS does not fail population exposure when WorldPop exists.
- Missing WorldPop for a selected country fails population exposure for that country with a clear data gap.
- Source URL and raster year are recorded in source index or baseline index.
