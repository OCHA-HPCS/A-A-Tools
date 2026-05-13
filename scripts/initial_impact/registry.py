"""Candidate registry: read, write, and merge event candidates.

The registry is a JSON file at data/events/_registry/candidates.json
that stores all discovered event candidates with their provider records.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .paths import candidates_file, ensure_registry
from .schemas import (
    EventCandidate,
    MergeConfidence,
    ProviderRecord,
    _read_json,
    _write_json,
    generate_candidate_id,
)


def load_candidates() -> list[EventCandidate]:
    """Load all candidates from the registry file."""
    path = candidates_file()
    if not path.exists():
        return []
    data = _read_json(path)
    candidates = data.get("candidates", [])
    return [EventCandidate.from_dict(c) for c in candidates]


def save_candidates(candidates: list[EventCandidate]) -> Path:
    """Save the full candidate list to the registry file."""
    ensure_registry()
    path = candidates_file()
    data = {
        "schema_version": "1.0",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "candidates": [c.to_dict() for c in candidates],
    }
    _write_json(data, path)
    return path


def find_candidate_by_id(candidate_id: str) -> EventCandidate | None:
    """Find a specific candidate by its ID."""
    for c in load_candidates():
        if c.candidate_id == candidate_id:
            return c
    return None


def _match_glide(existing: EventCandidate, record: ProviderRecord) -> bool:
    """Check if a provider record matches by GLIDE number."""
    if existing.glide and record.glide:
        return existing.glide.upper() == record.glide.upper()
    return False


def _match_gdacs_id(existing: EventCandidate, record: ProviderRecord) -> bool:
    """Check if a provider record matches by GDACS event ID."""
    if existing.gdacs_event_id and record.gdacs_event_id:
        return existing.gdacs_event_id == record.gdacs_event_id
    return False


def _match_reliefweb_disaster(existing: EventCandidate, record: ProviderRecord) -> bool:
    """Check if a provider record matches by ReliefWeb disaster ID."""
    if existing.reliefweb_disaster_id and record.reliefweb_disaster_id:
        return (
            existing.reliefweb_disaster_id.lower()
            == record.reliefweb_disaster_id.lower()
        )
    return False


def _match_fuzzy(existing: EventCandidate, record: ProviderRecord) -> bool:
    """Fuzzy match by name, country, and date window."""
    # Name overlap
    if not existing.event_name or not record.event_name:
        return False
    name_match = (
        existing.event_name.lower().split()[-1]
        == record.event_name.lower().split()[-1]
    )
    if not name_match:
        return False

    # Country overlap
    country_overlap = bool(
        set(existing.iso3_list or []) & set(record.iso3_list or [])
    )

    # Date window (within 7 days)
    date_close = False
    if existing.event_date and record.event_date:
        try:
            d1 = datetime.fromisoformat(existing.event_date)
            d2 = datetime.fromisoformat(record.event_date)
            date_close = abs((d1 - d2).days) <= 7
        except (ValueError, TypeError):
            pass

    return name_match and (country_overlap or date_close)


def merge_record_into_candidates(
    candidates: list[EventCandidate],
    record: ProviderRecord,
) -> tuple[list[EventCandidate], EventCandidate]:
    """Merge a provider record into the candidate list.

    If the record matches an existing candidate, it is merged (provider record
    appended). Otherwise, a new candidate is created.

    Returns:
        Tuple of (updated candidate list, the matched/created candidate).
    """
    record_dict = record.to_dict()

    def _append_provider_record(candidate: EventCandidate, rd: dict) -> None:
        """Append a provider record if not already present (by provider + event ID)."""
        key = (rd.get("provider_name"), rd.get("provider_event_id"))
        for existing in candidate.provider_records:
            if (existing.get("provider_name"), existing.get("provider_event_id")) == key:
                return  # Already present
        candidate.provider_records.append(rd)

    # Try matching in confidence order
    for candidate in candidates:
        if _match_glide(candidate, record):
            _append_provider_record(candidate, record_dict)
            candidate.merge_confidence = MergeConfidence.EXACT_GLIDE.value
            _update_candidate_from_record(candidate, record)
            return candidates, candidate

    for candidate in candidates:
        if _match_gdacs_id(candidate, record):
            _append_provider_record(candidate, record_dict)
            candidate.merge_confidence = MergeConfidence.EXACT_GDACS_ID.value
            _update_candidate_from_record(candidate, record)
            return candidates, candidate

    for candidate in candidates:
        if _match_reliefweb_disaster(candidate, record):
            _append_provider_record(candidate, record_dict)
            candidate.merge_confidence = MergeConfidence.RELIEFWEB_LINKED.value
            _update_candidate_from_record(candidate, record)
            return candidates, candidate

    for candidate in candidates:
        if _match_fuzzy(candidate, record):
            _append_provider_record(candidate, record_dict)
            candidate.merge_confidence = MergeConfidence.FUZZY.value
            _update_candidate_from_record(candidate, record)
            return candidates, candidate

    # No match: create new candidate
    new_candidate = EventCandidate(
        candidate_id=generate_candidate_id(),
        event_name=record.event_name,
        hazard_type=record.hazard_type,
        iso3_list=list(record.iso3_list),
        event_date=record.event_date,
        glide=record.glide,
        gdacs_event_id=record.gdacs_event_id,
        gdacs_episode_id=record.gdacs_episode_id,
        reliefweb_disaster_id=record.reliefweb_disaster_id,
        alert_level=record.alert_level,
        severity=record.severity,
        latitude=record.latitude,
        longitude=record.longitude,
        merge_confidence=None,
        provider_records=[record_dict],
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    candidates.append(new_candidate)
    return candidates, new_candidate


def _update_candidate_from_record(
    candidate: EventCandidate, record: ProviderRecord
) -> None:
    """Enrich candidate with non-null fields from a new provider record."""
    if record.glide and not candidate.glide:
        candidate.glide = record.glide
    if record.gdacs_event_id and not candidate.gdacs_event_id:
        candidate.gdacs_event_id = record.gdacs_event_id
    if record.gdacs_episode_id and not candidate.gdacs_episode_id:
        candidate.gdacs_episode_id = record.gdacs_episode_id
    if record.reliefweb_disaster_id and not candidate.reliefweb_disaster_id:
        candidate.reliefweb_disaster_id = record.reliefweb_disaster_id
    if record.event_date and not candidate.event_date:
        candidate.event_date = record.event_date
    if record.alert_level and not candidate.alert_level:
        candidate.alert_level = record.alert_level
    if record.latitude and not candidate.latitude:
        candidate.latitude = record.latitude
    if record.longitude and not candidate.longitude:
        candidate.longitude = record.longitude

    # Merge ISO3 lists
    for iso3 in record.iso3_list or []:
        if iso3 not in candidate.iso3_list:
            candidate.iso3_list.append(iso3)
