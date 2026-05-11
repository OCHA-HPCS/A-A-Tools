"""Baseline registry: track available/missing datasets per country."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ..paths import baseline_dir, baseline_index_file, ensure_baseline
from ..schemas import (
    BaselineDataset,
    BaselineIndex,
    _read_json,
    _write_json,
)


def load_baseline_index(iso3: str) -> BaselineIndex:
    """Load the baseline index for a country."""
    path = baseline_index_file(iso3)
    if not path.exists():
        return BaselineIndex(iso3=iso3.upper())
    data = _read_json(path)
    return BaselineIndex.from_dict(data)


def save_baseline_index(index: BaselineIndex) -> Path:
    """Save the baseline index for a country."""
    ensure_baseline(index.iso3)
    path = baseline_index_file(index.iso3)
    index.last_updated = datetime.now(timezone.utc).isoformat()
    _write_json(index.to_dict(), path)
    return path


def register_dataset(
    iso3: str,
    dataset_id: str,
    dataset_type: str,
    status: str = "available",
    source_url: str | None = None,
    local_path: str | None = None,
    checksum: str | None = None,
    notes: str | None = None,
) -> BaselineDataset:
    """Register or update a baseline dataset for a country."""
    index = load_baseline_index(iso3)

    # Check if dataset already exists
    existing = None
    for i, ds in enumerate(index.datasets):
        if ds.get("dataset_id") == dataset_id:
            existing = i
            break

    dataset = BaselineDataset(
        dataset_id=dataset_id,
        dataset_type=dataset_type,
        iso3=iso3.upper(),
        status=status,
        source_url=source_url,
        local_path=local_path,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        checksum=checksum,
        notes=notes,
    )

    if existing is not None:
        index.datasets[existing] = dataset.to_dict()
    else:
        index.datasets.append(dataset.to_dict())

    save_baseline_index(index)
    return dataset


def check_baseline_status(iso3: str) -> dict[str, str]:
    """Check which baseline datasets are available for a country.

    Returns a dict of dataset_type -> status.
    """
    index = load_baseline_index(iso3)
    result = {}
    for ds in index.datasets:
        result[ds.get("dataset_type", "unknown")] = ds.get("status", "unknown")
    return result
