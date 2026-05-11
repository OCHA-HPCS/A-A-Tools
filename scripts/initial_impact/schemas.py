"""Core data schemas for the initial-impact module.

Uses Python dataclasses with JSON serialization helpers.
Each schema has a to_dict(), from_dict(), and validate() method.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any


# --- Enums ---


class HazardType(str, Enum):
    TC = "TC"
    EQ = "EQ"
    FL = "FL"
    VO = "VO"
    DR = "DR"
    TS = "TS"


class ActivationLevel(str, Enum):
    A0 = "A0"
    A1 = "A1"
    A2 = "A2"
    SD = "SD"


class ActivationStatus(str, Enum):
    ACTIVE = "active"
    MONITORING = "monitoring"
    CLOSED = "closed"


class StageState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_WARNINGS = "completed_with_warnings"
    FAILED = "failed"
    SKIPPED = "skipped"


class SourceType(str, Enum):
    RELIEFWEB = "reliefweb"
    GDACS = "gdacs"
    HDX = "hdx"
    WORLDPOP = "worldpop"
    OSM = "osm"
    MANUAL = "manual"
    ASSESSMENT = "assessment"
    SATELLITE = "satellite"


class FileType(str, Enum):
    PDF = "pdf"
    HTML = "html"
    DOCX = "docx"
    XLSX = "xlsx"
    CSV = "csv"
    GEOJSON = "geojson"
    SHP = "shp"
    GPKG = "gpkg"
    TIF = "tif"
    JSON = "json"
    KML = "kml"
    UNKNOWN = "unknown"


class Reliability(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    UNVERIFIED = "unverified"
    UNKNOWN = "unknown"


class Relevance(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    ARCHIVE = "archive"


class SourceDisagreementState(str, Enum):
    """State of source disagreement for external exposure estimates."""
    MATCHED = "matched"
    NO_EXTERNAL_ESTIMATE = "no_external_estimate"
    NOT_COMPARABLE = "not_comparable"
    CONFLICT = "conflict"


class MergeConfidence(str, Enum):
    EXACT_GLIDE = "exact_glide"
    EXACT_GDACS_ID = "exact_gdacs_id"
    EXACT_ATCF_ID = "exact_atcf_id"
    RELIEFWEB_LINKED = "reliefweb_linked"
    FUZZY = "fuzzy"


# --- Serialization helpers ---


def _serialize(obj: Any) -> Any:
    """Recursively serialize dataclass fields for JSON."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize(v) for v in obj]
    return obj


def _to_dict(instance) -> dict:
    """Convert a dataclass instance to a JSON-serializable dict."""
    raw = asdict(instance)
    return _serialize(raw)


def _write_json(data: Any, path: Path) -> None:
    """Write JSON data to a file, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _read_json(path: Path) -> Any:
    """Read and parse a JSON file."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_candidate_id() -> str:
    """Generate a unique candidate ID."""
    return f"CAND-{uuid.uuid4().hex[:12].upper()}"


def compute_checksum(file_path: Path) -> str:
    """Compute SHA-256 checksum of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


# --- Provider Record ---


@dataclass
class ProviderRecord:
    """A single record from one event data provider."""

    provider_name: str
    provider_event_id: str
    event_name: str
    hazard_type: str
    iso3_list: list[str] = field(default_factory=list)
    event_date: str | None = None
    glide: str | None = None
    gdacs_event_id: int | None = None
    gdacs_episode_id: int | None = None
    reliefweb_disaster_id: str | None = None
    reliefweb_report_ids: list[str] = field(default_factory=list)
    alert_level: str | None = None
    severity: str | None = None
    event_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    product_urls: dict[str, str] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)
    retrieved_at: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> ProviderRecord:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Event Candidate ---


@dataclass
class EventCandidate:
    """A merged event candidate from one or more providers."""

    candidate_id: str
    event_name: str
    hazard_type: str
    iso3_list: list[str] = field(default_factory=list)
    event_date: str | None = None
    glide: str | None = None
    gdacs_event_id: int | None = None
    gdacs_episode_id: int | None = None
    reliefweb_disaster_id: str | None = None
    alert_level: str | None = None
    severity: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    merge_confidence: str | None = None
    provider_records: list[dict] = field(default_factory=list)
    created_at: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> EventCandidate:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Selected Event ---


@dataclass
class SelectedEvent:
    """An event that has been selected for operational analysis."""

    slug: str
    candidate_id: str
    event_name: str
    hazard_type: str
    iso3_list: list[str] = field(default_factory=list)
    event_date: str | None = None
    glide: str | None = None
    gdacs_event_id: int | None = None
    gdacs_episode_id: int | None = None
    reliefweb_disaster_id: str | None = None
    event_url: str | None = None
    product_urls: dict[str, str] = field(default_factory=dict)
    provider_records: list[dict] = field(default_factory=list)
    selected_at: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> SelectedEvent:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Activation Record ---


@dataclass
class ActivationRecord:
    """A&A Cell activation record for an event."""

    event_slug: str
    activation_level: str
    status: str = ActivationStatus.ACTIVE.value
    activated_at: str | None = None
    activated_by: str | None = None
    enabled_stages: list[str] = field(default_factory=list)
    notes: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> ActivationRecord:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Stage Status ---


@dataclass
class StageStatusRecord:
    """Status of a single analysis stage."""

    stage_id: str
    status: str = StageState.PENDING.value
    started_at: str | None = None
    completed_at: str | None = None
    message: str = ""
    outputs: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> StageStatusRecord:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Source Record ---


@dataclass
class SourceRecord:
    """A downloaded or referenced source document."""

    source_id: str
    event_slug: str
    source_type: str
    title: str
    publisher: str | None = None
    published_at: str | None = None
    retrieved_at: str | None = None
    url: str | None = None
    local_path: str | None = None
    text_path: str | None = None
    file_type: str = FileType.UNKNOWN.value
    geography: list[str] = field(default_factory=list)
    reliability: str = Reliability.UNKNOWN.value
    relevance: str = Relevance.MEDIUM.value
    checksum: str | None = None
    provider_metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> SourceRecord:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Country Selection ---


@dataclass
class CountrySelection:
    """Countries selected for detailed analysis."""

    event_slug: str
    selected_countries: list[str] = field(default_factory=list)
    candidate_countries: list[str] = field(default_factory=list)
    selection_reasons: dict[str, list[str]] = field(default_factory=dict)
    admin_levels: dict[str, str] = field(default_factory=dict)
    selected_at: str | None = None
    selected_by: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> CountrySelection:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Hazard Geometry ---


@dataclass
class HazardGeometry:
    """Normalized hazard geometry from any geometry provider."""

    event_slug: str
    source_provider: str
    geometry_type: str = ""
    track_points: list[dict] = field(default_factory=list)
    wind_radii: list[dict] = field(default_factory=list)
    cones: list[dict] = field(default_factory=list)
    alert_polygons: list[dict] = field(default_factory=list)
    bbox: list[float] = field(default_factory=list)
    retrieved_at: str | None = None
    source_url: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> HazardGeometry:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Baseline Index ---


@dataclass
class BaselineDataset:
    """Metadata for a single baseline dataset."""

    dataset_id: str
    dataset_type: str
    iso3: str
    status: str = "available"
    source_url: str | None = None
    local_path: str | None = None
    retrieved_at: str | None = None
    checksum: str | None = None
    notes: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> BaselineDataset:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class BaselineIndex:
    """Index of all baseline datasets for a country."""

    iso3: str
    datasets: list[dict] = field(default_factory=list)
    last_updated: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> BaselineIndex:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Data Gap and Source Status (II-HR2.01) ---


@dataclass
class DataGap:
    """A structured data-gap record for missing or degraded sources.

    Used in output JSON to give analysts machine-readable information
    about what data was unavailable and how it affected the estimate.
    """

    source: str  # e.g. "cod_ps", "osm", "chd", "worldpop", "cod_ab", "sdr"
    status: str  # e.g. "unavailable", "timeout", "partial", "stale", "not_applicable"
    message: str  # Human-readable analyst message
    iso3: str | None = None  # Country affected (if applicable)
    confidence_penalty: float = 0.0  # Score deduction (0.0 to 0.3)
    fallback_used: str | None = None  # What was used instead (if any)
    retry_attempted: bool = False

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DataGap":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class SourceStatus:
    """Per-source status block for output JSON.

    Records whether each data source was available, what was used,
    and any associated data gaps.
    """

    source: str  # e.g. "worldpop", "cod_ps", "osm", "chd", "cod_ab", "sdr"
    available: bool = True
    used: bool = False
    status: str = "ok"  # ok, unavailable, partial, timeout, stale
    message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "SourceStatus":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class EvidenceMetadata:
    """Actual evidence metadata for confidence scoring (II-HR4.02).

    Instead of boolean flags, confidence scoring now receives explicit
    evidence about what was actually used/applied during the run.
    """

    geometry_source: str = "unknown"  # "gdacs_kml", "gdacs_geojson", "ibtracs", "jtwc", "manual"
    geometry_type: str = "unknown"  # "observed", "best_track", "forecast", "unknown"
    worldpop_resolution: str | None = None  # "100m", "1km", None
    worldpop_year: int | None = None
    codps_applied: bool = False
    codps_countries: list[str] = field(default_factory=list)  # ISO3s where actually applied
    codps_factors: dict[str, float] = field(default_factory=dict)  # admin1->factor
    cod_ab_source: str | None = None  # "hdx_cod_ab", "geoboundaries", None
    cod_ab_level: int | None = None  # admin level used
    infrastructure_source: str | None = None  # "osm", "cod_ps", None
    infrastructure_layers: list[str] = field(default_factory=list)
    sdr_status: str = "not_attempted"  # "downloaded", "no_reports_found", "failed", "not_attempted"
    chd_status: str = "not_attempted"  # "available", "no_external_estimate", "failed", "not_attempted"
    source_disagreement: str = "unknown"  # SourceDisagreementState value
    comparison_ratio: float | None = None
    data_gaps: list[dict] = field(default_factory=list)  # List of DataGap.to_dict()

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "EvidenceMetadata":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- Initial Impact Result ---


@dataclass
class InitialImpactResult:
    """Final initial impact estimation output."""

    event_slug: str
    event_name: str
    hazard_type: str
    selected_countries: list[str] = field(default_factory=list)
    total_population_exposed: int | None = None
    population_by_country: dict[str, int] = field(default_factory=dict)
    population_by_threshold: dict[str, int] = field(default_factory=dict)
    infrastructure_exposure: dict[str, Any] = field(default_factory=dict)
    confidence_score: float | None = None
    data_gaps: list[str] = field(default_factory=list)
    sources_used: list[str] = field(default_factory=list)
    generated_at: str | None = None

    def to_dict(self) -> dict:
        return _to_dict(self)

    @classmethod
    def from_dict(cls, data: dict) -> InitialImpactResult:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# --- JSON I/O helpers ---


def write_schema_json(data: Any, path: Path) -> None:
    """Write a schema object (or list of them) to JSON."""
    if hasattr(data, "to_dict"):
        _write_json(data.to_dict(), path)
    elif isinstance(data, list):
        _write_json([d.to_dict() if hasattr(d, "to_dict") else d for d in data], path)
    else:
        _write_json(data, path)


def read_schema_json(path: Path) -> Any:
    """Read JSON data from a file."""
    return _read_json(path)


# --- Validation ---


_REQUIRED_FIELDS = {
    "EventCandidate": ["candidate_id", "event_name", "hazard_type"],
    "ProviderRecord": ["provider_name", "provider_event_id", "event_name", "hazard_type"],
    "SelectedEvent": ["slug", "candidate_id", "event_name", "hazard_type"],
    "ActivationRecord": ["event_slug", "activation_level", "status"],
    "StageStatusRecord": ["stage_id", "status"],
    "SourceRecord": ["source_id", "event_slug", "source_type", "title"],
    "CountrySelection": ["event_slug", "selected_countries"],
    "HazardGeometry": ["event_slug", "source_provider"],
    "BaselineIndex": ["iso3"],
    "InitialImpactResult": ["event_slug", "event_name", "hazard_type"],
}


def validate_record(record: dict, schema_name: str) -> list[str]:
    """Validate a dict against a named schema's required fields.

    Returns a list of error messages. Empty list means valid.
    """
    errors = []
    required = _REQUIRED_FIELDS.get(schema_name, [])
    for f in required:
        if f not in record or record[f] is None or record[f] == "":
            errors.append(f"Missing required field: {f}")

    if schema_name == "ActivationRecord":
        valid_levels = [lv.value for lv in ActivationLevel]
        level = record.get("activation_level")
        if level and level not in valid_levels:
            errors.append(f"Invalid activation_level: {level}. Must be one of {valid_levels}")
        valid_statuses = [s.value for s in ActivationStatus]
        status = record.get("status")
        if status and status not in valid_statuses:
            errors.append(f"Invalid status: {status}. Must be one of {valid_statuses}")

    if schema_name == "StageStatusRecord":
        valid_states = [s.value for s in StageState]
        status = record.get("status")
        if status and status not in valid_states:
            errors.append(f"Invalid stage status: {status}. Must be one of {valid_states}")

    return errors
