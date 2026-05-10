# II-02 Stage Runner And CLI Spec

> Last updated: 10 May 2026

## Scope

Roadmap IDs: `II-02.01`, `II-02.02`.

Provide a stage runner and analyst-friendly CLI so non-programmers can run operational analysis one step at a time.

## EPIC Reference

EPIC uses:

- `AnalysisProgress` in `epic_core/src/models.rs`;
- `analysis_jobs` table in migrations;
- coordinator/worker separation in `epic_coordinator` and `epic_worker`.

A-A-Tools MVP should use filesystem stage state first. Later it can move to NATS and Postgres.

## Stage Contract

Each stage has:

```yaml
stage:
  id: string
  name: string
  activation_levels: list[A0|A1|A2|SD]
  dependencies: list[string]
  command: string
  outputs: list[path]
  rerunnable: bool
```

Stage status file:

```text
data/events/{slug}/stage_status.json
```

Status record:

```yaml
stage_status:
  stage_id: string
  status: pending|running|completed|failed|skipped
  started_at: datetime|null
  completed_at: datetime|null
  message: string
  outputs: list[path]
  error: string|null
```

## Initial Stage IDs

| Stage | Command |
|---|---|
| `00-discover` | `discover-events` |
| `01-select-event` | `select-event` |
| `02-activate-cell` | `activate-cell` |
| `03-download-sdr` | `download-sdr` |
| `04-fetch-geometry` | `fetch-geometry` |
| `05-select-countries` | `select-countries` |
| `06-prepare-baseline` | `prepare-baseline` |
| `07-run-exposure` | `run-exposure` |
| `08-make-map` | `make-map` |
| `09-status` | `status` |

## CLI Rules

- Use plain commands with ISO3 and slug arguments.
- Print output paths at the end of every successful command.
- Support `--dry-run` for network/download commands.
- Support `--replace` only where overwriting is safe and explicit.
- Fail with a useful message when dependencies are missing.
- Record failures in `stage_status.json`.

## Acceptance

- `list-stages` prints stage IDs, dependencies, and activation level.
- `status {slug}` reads event status without running analysis.
- `run-stage {slug} 07-run-exposure` runs only one stage after dependency checks.
- Failed stages are visible to analysts and rerunnable.
