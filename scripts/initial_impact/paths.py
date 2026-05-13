"""Canonical path helpers for initial-impact module.

Generates standard directory structures without hardcoding paths.
All paths are relative to the project root (repo root).
"""

import re
from pathlib import Path

# Project root: two levels up from this file (scripts/initial_impact/ -> repo root)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Top-level data directories
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_DIR = PROJECT_ROOT / "config"
OUTPUT_DIR = PROJECT_ROOT / "output"

# Event directories
EVENTS_DIR = DATA_DIR / "events"
REGISTRY_DIR = EVENTS_DIR / "_registry"
SDR_DIR = DATA_DIR / "sdr"
BASELINE_DIR = DATA_DIR / "baseline"

# Validation patterns
_SLUG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}$")
_ISO3_RE = re.compile(r"^[A-Za-z]{3}$")


def _validate_slug(slug: str) -> str:
    """Validate slug contains only safe characters (no path traversal)."""
    if not slug or not _SLUG_RE.match(slug):
        raise ValueError(
            f"Invalid slug {slug!r}: must be 1-100 alphanumeric/dash/underscore "
            "characters, starting with alphanumeric"
        )
    return slug


def _validate_iso3(iso3: str) -> str:
    """Validate ISO3 country code is exactly 3 alpha characters."""
    if not iso3 or not _ISO3_RE.match(iso3):
        raise ValueError(f"Invalid ISO3 code {iso3!r}: must be exactly 3 letters")
    return iso3.upper()


def registry_path() -> Path:
    """Path to the global candidate registry directory."""
    return REGISTRY_DIR


def candidates_file() -> Path:
    """Path to the candidates registry JSON."""
    return REGISTRY_DIR / "candidates.json"


def event_dir(slug: str) -> Path:
    """Root directory for a selected event workspace."""
    _validate_slug(slug)
    return EVENTS_DIR / slug


def event_identity_dir(slug: str) -> Path:
    """Identity folder: event_details.json, activation.json."""
    return event_dir(slug) / "identity"


def event_details_file(slug: str) -> Path:
    """Path to event_details.json for a selected event."""
    return event_identity_dir(slug) / "event_details.json"


def activation_file(slug: str) -> Path:
    """Path to activation.json for a selected event."""
    return event_dir(slug) / "activation.json"


def stage_status_file(slug: str) -> Path:
    """Path to stage_status.json for a selected event."""
    return event_dir(slug) / "stage_status.json"


def event_impact_dir(slug: str) -> Path:
    """Impact outputs: initial_impact.json, exposure CSVs."""
    return event_dir(slug) / "impact"


def event_sources_dir(slug: str) -> Path:
    """Sources directory for downloaded evidence."""
    return event_dir(slug) / "sources"


def source_index_file(slug: str) -> Path:
    """Source index JSON for all downloaded sources."""
    return event_sources_dir(slug) / "source_index.json"


def extracted_text_dir(slug: str) -> Path:
    """Directory for extracted text from PDFs/HTML."""
    return event_sources_dir(slug) / "extracted_text"


def sdr_dir(slug: str) -> Path:
    """SDR folder for ReliefWeb situation reports."""
    _validate_slug(slug)
    return SDR_DIR / slug


def sdr_manifest_file(slug: str) -> Path:
    """SDR manifest JSON."""
    return sdr_dir(slug) / "manifest.json"


def baseline_dir(iso3: str) -> Path:
    """Baseline data directory for a country (by ISO3)."""
    return BASELINE_DIR / _validate_iso3(iso3)


def baseline_index_file(iso3: str) -> Path:
    """Baseline index JSON for a country."""
    return baseline_dir(iso3) / "baseline_index.json"


def exposure_admin_csv(slug: str) -> Path:
    """Path to exposure_admin.csv for a selected event."""
    return event_impact_dir(slug) / "exposure_admin.csv"


def exposure_admin_geojson(slug: str) -> Path:
    """Path to exposure_admin.geojson for a selected event."""
    return event_impact_dir(slug) / "exposure_admin.geojson"


def worldpop_dir(iso3: str) -> Path:
    """WorldPop data directory for a country."""
    return baseline_dir(iso3) / "worldpop"


def worldpop_raw_dir(iso3: str) -> Path:
    """WorldPop raw download directory."""
    return worldpop_dir(iso3) / "raw"


def worldpop_processed_dir(iso3: str) -> Path:
    """WorldPop processed output directory."""
    return worldpop_dir(iso3) / "processed"


def output_maps_dir(slug: str) -> Path:
    """Map output directory for a selected event."""
    _validate_slug(slug)
    return OUTPUT_DIR / slug / "maps"


def output_reports_dir(slug: str) -> Path:
    """Report output directory for a selected event."""
    _validate_slug(slug)
    return OUTPUT_DIR / slug / "reports"


def country_selection_file(slug: str) -> Path:
    """Country selection JSON for a selected event."""
    return event_impact_dir(slug) / "country_selection.json"


def hazard_geometry_file(slug: str) -> Path:
    """Hazard geometry JSON for a selected event."""
    return event_impact_dir(slug) / "hazard_geometry.json"


def ensure_event_workspace(slug: str) -> dict[str, Path]:
    """Create all standard directories for an event workspace.

    Returns a dict of directory names to their paths.
    """
    dirs = {
        "event": event_dir(slug),
        "identity": event_identity_dir(slug),
        "impact": event_impact_dir(slug),
        "sources": event_sources_dir(slug),
        "extracted_text": extracted_text_dir(slug),
        "sdr": sdr_dir(slug),
        "maps": output_maps_dir(slug),
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    return dirs


def ensure_registry() -> Path:
    """Ensure the registry directory exists."""
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    return REGISTRY_DIR


def ensure_baseline(iso3: str) -> Path:
    """Ensure a country baseline directory exists."""
    d = baseline_dir(iso3)
    d.mkdir(parents=True, exist_ok=True)
    return d
