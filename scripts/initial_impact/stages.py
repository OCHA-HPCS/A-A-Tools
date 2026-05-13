"""Stage runner: defines analysis stages, tracks status, enforces dependencies.

Each event workspace has a stage_status.json that tracks which stages have run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .paths import stage_status_file
from .schemas import (
    StageState,
    StageStatusRecord,
    _read_json,
    _write_json,
)


@dataclass
class StageDefinition:
    """Definition of an analysis stage."""

    stage_id: str
    name: str
    command: str
    activation_levels: list[str] = field(default_factory=lambda: ["A0", "A1", "A2"])
    dependencies: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    rerunnable: bool = True


# Canonical stage definitions
STAGES: list[StageDefinition] = [
    StageDefinition(
        stage_id="00-discover",
        name="Discover Events",
        command="discover-events",
        activation_levels=["A0", "A1", "A2"],
        dependencies=[],
    ),
    StageDefinition(
        stage_id="01-select-event",
        name="Select Event",
        command="select-event",
        activation_levels=["A0", "A1", "A2"],
        dependencies=["00-discover"],
    ),
    StageDefinition(
        stage_id="02-activate-cell",
        name="Activate A&A Cell",
        command="activate-cell",
        activation_levels=["A0", "A1", "A2"],
        dependencies=["01-select-event"],
    ),
    StageDefinition(
        stage_id="03-download-sdr",
        name="Download SDR",
        command="download-sdr",
        activation_levels=["A1", "A2"],
        dependencies=["02-activate-cell"],
    ),
    StageDefinition(
        stage_id="04-fetch-geometry",
        name="Fetch Hazard Geometry",
        command="fetch-geometry",
        activation_levels=["A1", "A2"],
        dependencies=["02-activate-cell"],
    ),
    StageDefinition(
        stage_id="05-select-countries",
        name="Select Countries",
        command="select-countries",
        activation_levels=["A1", "A2"],
        dependencies=["04-fetch-geometry"],
    ),
    StageDefinition(
        stage_id="06-prepare-baseline",
        name="Prepare Baseline",
        command="prepare-baseline",
        activation_levels=["A1", "A2"],
        dependencies=["05-select-countries"],
    ),
    StageDefinition(
        stage_id="07-run-exposure",
        name="Run Exposure Analysis",
        command="run-exposure",
        activation_levels=["A1", "A2"],
        dependencies=["06-prepare-baseline"],
    ),
    StageDefinition(
        stage_id="08-make-map",
        name="Generate Map",
        command="make-map",
        activation_levels=["A1", "A2"],
        dependencies=["07-run-exposure"],
    ),
    StageDefinition(
        stage_id="09-status",
        name="Event Status",
        command="status",
        activation_levels=["A0", "A1", "A2", "SD"],
        dependencies=[],
    ),
    StageDefinition(
        stage_id="10-export-report",
        name="Export Report",
        command="export-report",
        activation_levels=["A1", "A2"],
        dependencies=["08-make-map"],
    ),
]


def get_stage(stage_id: str) -> StageDefinition | None:
    """Get a stage definition by ID."""
    for s in STAGES:
        if s.stage_id == stage_id:
            return s
    return None


def load_stage_statuses(slug: str) -> dict[str, StageStatusRecord]:
    """Load all stage statuses from the event workspace."""
    path = stage_status_file(slug)
    if not path.exists():
        return {}

    data = _read_json(path)
    statuses = {}
    for entry in data.get("stages", []):
        record = StageStatusRecord.from_dict(entry)
        statuses[record.stage_id] = record
    return statuses


def save_stage_statuses(slug: str, statuses: dict[str, StageStatusRecord]) -> Path:
    """Save all stage statuses to the event workspace."""
    path = stage_status_file(slug)
    data = {
        "schema_version": "1.0",
        "event_slug": slug,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "stages": [s.to_dict() for s in statuses.values()],
    }
    _write_json(data, path)
    return path


def update_stage_status(
    slug: str,
    stage_id: str,
    status: StageState,
    message: str = "",
    outputs: list[str] | None = None,
    error: str | None = None,
) -> StageStatusRecord:
    """Update the status of a single stage."""
    statuses = load_stage_statuses(slug)
    now = datetime.now(timezone.utc).isoformat()

    record = statuses.get(stage_id, StageStatusRecord(stage_id=stage_id))
    record.status = status.value
    record.message = message

    if status == StageState.RUNNING:
        record.started_at = now
    elif status in (StageState.COMPLETED, StageState.COMPLETED_WITH_WARNINGS, StageState.FAILED):
        record.completed_at = now

    if outputs is not None:
        record.outputs = outputs
    if error is not None:
        record.error = error

    statuses[stage_id] = record
    save_stage_statuses(slug, statuses)
    return record


def check_dependencies(slug: str, stage_id: str) -> list[str]:
    """Check if all dependencies for a stage are completed.

    Returns a list of unsatisfied dependency stage IDs.
    """
    stage = get_stage(stage_id)
    if not stage:
        return [f"Unknown stage: {stage_id}"]

    if not stage.dependencies:
        return []

    statuses = load_stage_statuses(slug)
    missing = []
    for dep_id in stage.dependencies:
        dep_status = statuses.get(dep_id)
        if not dep_status or dep_status.status not in (
            StageState.COMPLETED.value,
            StageState.COMPLETED_WITH_WARNINGS.value,
        ):
            missing.append(dep_id)

    return missing


def check_activation_level(slug: str, stage_id: str) -> bool:
    """Check if the current activation level allows this stage.

    Returns True if the stage is allowed at the current activation level.
    """
    from .paths import activation_file
    from .schemas import ActivationRecord

    stage = get_stage(stage_id)
    if not stage:
        return False

    act_path = activation_file(slug)
    if not act_path.exists():
        # No activation record yet; only allow pre-activation stages
        return stage_id in ("00-discover", "01-select-event", "02-activate-cell", "09-status")

    data = _read_json(act_path)
    activation = ActivationRecord.from_dict(data)
    return activation.activation_level in stage.activation_levels
