# II-03 SDR And Source Index Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-03.01`, `II-03.02`.

Create the source index and download ReliefWeb SDR documents for selected events.

## EPIC Reference

EPIC separates product discovery from event discovery through `ProductDiscovery` and stores products with metadata. A-A-Tools should apply that pattern to ReliefWeb documents, GDACS products, baseline datasets, and later manual evidence.

## Source Index

Canonical path:

```text
data/events/{slug}/sources/source_index.json
```

Record:

```yaml
source_record:
  source_id: string
  event_slug: string
  source_type: reliefweb|gdacs|hdx|worldpop|osm|manual|assessment|satellite
  title: string
  publisher: string|null
  published_at: date|null
  retrieved_at: datetime|null
  url: string|null
  local_path: path|null
  text_path: path|null
  file_type: pdf|html|docx|xlsx|csv|geojson|shp|gpkg|tif|json|unknown
  geography: list[string]
  reliability: primary|secondary|unverified|unknown
  relevance: high|medium|low|archive
  checksum: string|null
  provider_metadata: object
```

## ReliefWeb SDR

Command:

```bash
python scripts/initial_impact/cli.py download-sdr {slug}
```

Download strategy:

1. Use `reliefweb_disaster_id` when available.
2. If not available, search by event name, country, GLIDE, hazard, and date window.
3. Download PDFs and HTML snapshots where possible.
4. Store files under `data/sdr/{slug}/`.
5. Write `data/sdr/{slug}/manifest.json`.
6. Add every document to `source_index.json`.

## Existing Workflow Compatibility

Keep the Sinlaku/Maila convention:

```text
data/sdr/{slug}/
```

The new source index references those files rather than moving them.

## Acceptance

- SDR download can run immediately after `select-event`.
- Missing ReliefWeb results become a data gap, not a fatal geometry blocker.
- Every downloaded file has URL, publisher/date when available, local path, retrieved time, and checksum.
- Source index writer can append new source records without duplicating existing records.
