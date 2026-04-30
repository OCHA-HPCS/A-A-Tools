# Source Ingestion Module Spec

> Last updated: 28 April 2026

## Scope

This spec covers:

- `scripts/download_sdr.py`
- `scripts/download_kobo.py`
- `scripts/download_kobo_fsm.py`
- `scripts/download_boundaries.py`
- `scripts/process_copernicus.py`
- GDACS/JTWC track inputs
- ReliefWeb/SDR document handling
- Source manifests and source indexing

## Current Source Types

| Source | Current use | Current storage |
|---|---|---|
| ReliefWeb | Situation reports, maps, updates | `data/sdr/{slug}/` and `data/SDR/{slug}/` |
| GDACS | Event metadata, track, alert products | `config/events.json`, `data/events/{slug}/track/` |
| JTWC | Best-track data through GDACS | `data/events/{slug}/track/` |
| KoBo | IDA assessment exports | `data/events/{slug}/need(s)-assessment/` |
| HDX/geoboundaries | Admin boundaries | `data/boundaries/{territory}/` |
| Copernicus EMS | Satellite damage layers | `data/events/{slug}/sat-imagery/` |
| WFP/Vantor | AI damage points | `data/events/{slug}/sat-imagery/processed/` |
| Manual documents | Government/UNDAC/WHO/IOM notes | `data/SDR/{slug}/{territory}/` |

## Current Issues

- Source document storage has both `data/sdr` and `data/SDR`.
- KoBo assessment folders use both `need-assessment` and `needs-assessment`.
- Some sources are downloaded, some are manually placed, and the distinction is not always indexed.
- Report modules scan markdown/text SDR context but do not yet use a single source index.
- Source metadata is scattered across manifests, filenames, event config, and manual docs.

## Future Source Index Contract

Every source document or dataset should have an index record:

```yaml
source_record:
  source_id: string
  event_slug: string
  source_type: reliefweb|government|un|ngo|kobo|satellite|boundary|track|manual
  title: string
  publisher: string|null
  published_at: date|null
  retrieved_at: datetime|null
  url: string|null
  local_path: path
  file_type: pdf|md|txt|csv|xlsx|geojson|shp|json|png|docx
  language: string|null
  geography: list[string]
  reliability: primary|secondary|unverified|unknown
  relevance: high|medium|low|archive
  notes: string|null
```

Suggested path:

```text
data/events/{slug}/sources/source_index.json
```

## KoBo Source Contract

KoBo downloader should output:

```yaml
kobo_download:
  event_slug: string
  assessment_name: string
  asset_uid: string
  downloaded_at: datetime
  raw_csv_path: path
  row_count: int
  form_version: string|null
  checksum: string
```

## Satellite Source Contract

Satellite processing should output:

```yaml
satellite_product:
  event_slug: string
  provider: copernicus_ems|wfp_vantor|other
  product_id: string
  processed_at: datetime
  raw_paths: list[path]
  outputs:
    csv: list[path]
    geojson: list[path]
    summary_json: path
  crs: string
  layers:
    - name: builtup_damage
      geometry_type: point
      count: int
    - name: transport_damage
      geometry_type: line
      count: int
```

## Boundary Source Contract

Boundary records should capture:

```yaml
boundary_source:
  country_iso3: string
  admin_level: ADM0|ADM1|ADM2|ADM3
  provider: HDX|geoBoundaries|government|manual
  local_path: path
  source_url: string|null
  downloaded_at: datetime|null
  name_field: string
  pcode_field: string
  crs: string
```

## Refactoring Plan

1. Decide canonical source path for future events.
2. Add source-index writer that can index both existing `SDR` and `sdr` folders.
3. Merge KoBo downloaders into one source adapter.
4. Convert `process_copernicus.py` into a reusable satellite processor.
5. Add checksums and retrieval timestamps for source datasets.
6. Make report and LLM workflows consume the source index.

## Acceptance Criteria

- Every product can list the source files it used.
- Source index includes manual and downloaded files.
- New events do not create both `SDR` and `sdr`.
- KoBo downloads have timestamps, row counts, and checksums.
- Satellite processed outputs include raw-input references.

