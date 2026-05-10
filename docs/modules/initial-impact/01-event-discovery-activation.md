# II-01 Event Discovery And Activation Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-01.01` to `II-01.07`.

Detect or register events, merge source records, create an event workspace, and activate the A&A Cell stage before downstream analysis starts.

## EPIC Reference

EPIC files:

- `epic_core/src/traits.rs`
- `epic_core/src/models.rs`
- `epic_provider_gdacs/src/lib.rs`
- `epic_coordinator/src/main.rs`

EPIC separates:

- event discovery;
- hazard detail fetching;
- product discovery;
- coordinator polling and job creation.

A-A-Tools should use the same separation, but with Python classes/protocols and a local candidate registry first.

## Provider Protocols

```python
class EventFinder:
    provider_name: str
    def find_new_events(self, hazard: str, since: datetime | None = None) -> list[EventCandidate]: ...
    def find_event_by_id(self, event_id: str, metadata: dict | None = None) -> EventCandidate | None: ...

class HazardDataProvider:
    provider_name: str
    def fetch_hazard_details(self, selected_event: SelectedEvent) -> HazardGeometry: ...

class ProductDiscovery:
    provider_name: str
    def discover_products(self, selected_event: SelectedEvent) -> list[SourceRecord]: ...
```

## First Providers

### GDACS

Required:

- read active RSS feed;
- support direct event ID lookup with event type, starting with `TC`;
- extract `gdacs_event_id`, `gdacs_episode_id` where available, `glide`, `iso3`, alert/severity, event URL, point, event date;
- expose product URLs for polygons, event data, KML, and CAP.

### ReliefWeb

Required:

- search disasters and reports by storm name, countries, hazard type, GLIDE, and date window;
- extract `reliefweb_disaster_id`, report IDs, titles, source URLs, publishers, dates, country tags;
- provide activation/source-document evidence, not hazard geometry.

## Candidate Merge

Merge confidence order:

1. exact GLIDE match;
2. exact GDACS event ID;
3. exact ATCF/IBTrACS ID when those providers exist;
4. ReliefWeb disaster linked to same GLIDE/country/date;
5. fuzzy name/date/country match as medium-confidence candidate only.

Never discard provider records. Merged candidates must preserve all source records.

## Event Selection

Command:

```bash
python scripts/initial_impact/cli.py select-event --candidate-id CAND-... --slug sinlaku-fsm
```

Outputs:

```text
data/events/{slug}/identity/event_details.json
data/events/{slug}/sources/source_index.json
data/events/{slug}/impact/
data/sdr/{slug}/
output/{slug}/maps/
```

## Activation Gate

Command:

```bash
python scripts/initial_impact/cli.py activate-cell {slug} --level A1
```

Activation levels:

- `A0`: information gathering and monitoring;
- `A1`: preliminary situation awareness and assessment;
- `A2`: analytical and assessment support;
- `SD`: scale-down and transition.

Output:

```text
data/events/{slug}/activation.json
```

Minimum fields:

```yaml
activation:
  event_slug: string
  activation_level: A0|A1|A2|SD
  status: active|monitoring|closed
  activated_at: datetime
  activated_by: string|null
  enabled_stages: list[string]
  notes: string|null
```

## Acceptance

- GDACS and ReliefWeb candidates can be discovered in one command.
- A merged candidate keeps both GDACS and ReliefWeb provenance.
- Selecting an event creates folders and `event_details.json`.
- Activation writes `activation.json` and gates later stage commands.
