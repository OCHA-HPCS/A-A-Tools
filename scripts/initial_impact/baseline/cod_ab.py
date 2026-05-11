"""COD-AB (Common Operational Dataset - Administrative Boundaries) adapter.

Downloads COD-AB boundaries from HDX for selected countries and normalizes
them into a standard schema for exposure analysis.

Roadmap ID: II-06.03
"""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..paths import baseline_dir, ensure_baseline
from ..schemas import _write_json
from .registry import load_baseline_index, register_dataset, save_baseline_index

logger = logging.getLogger(__name__)


def download_cod_ab(
    iso3: str,
    resource_url: str,
    resource_format: str = "gpkg",
    http_getter=None,
) -> Path | None:
    """Download a COD-AB resource file for a country.

    Args:
        iso3: ISO3 country code.
        resource_url: Direct download URL from HDX.
        resource_format: File format (gpkg, shp, geojson, gdb).
        http_getter: Optional HTTP getter (url -> bytes) for testing.

    Returns:
        Path to the downloaded file, or None on failure.
    """
    getter = http_getter or _default_download
    ensure_baseline(iso3)
    dest_dir = baseline_dir(iso3) / "cod-ab"
    dest_dir.mkdir(parents=True, exist_ok=True)

    ext = resource_format.lower()
    if ext == "shp":
        ext = "zip"  # SHP typically comes as ZIP
    filename = f"cod-ab-{iso3.lower()}.{ext}"
    dest_path = dest_dir / filename

    try:
        data = getter(resource_url)
        dest_path.write_bytes(data)
        checksum = hashlib.sha256(data).hexdigest()

        # Register in baseline index
        register_dataset(
            iso3=iso3,
            dataset_id=f"cod-ab-{iso3.lower()}",
            dataset_type="cod-ab",
            status="downloaded",
            source_url=resource_url,
            local_path=str(dest_path),
            checksum=checksum,
            notes=f"Format: {resource_format}",
        )

        logger.info("Downloaded COD-AB for %s -> %s", iso3, dest_path)
        return dest_path

    except Exception as e:
        logger.error("Failed to download COD-AB for %s: %s", iso3, e)

        # Register failure
        register_dataset(
            iso3=iso3,
            dataset_id=f"cod-ab-{iso3.lower()}",
            dataset_type="cod-ab",
            status="failed",
            source_url=resource_url,
            notes=f"Download failed: {e}",
        )
        return None


def normalize_cod_ab_metadata(
    iso3: str,
    dataset_info: dict,
    resource_info: dict,
) -> dict:
    """Build a normalized metadata record for a COD-AB dataset.

    Returns a dict with standard fields that can be stored alongside
    the downloaded file for provenance tracking.
    """
    return {
        "iso3": iso3.upper(),
        "dataset_name": dataset_info.get("name", ""),
        "dataset_title": dataset_info.get("title", ""),
        "dataset_url": dataset_info.get("url", ""),
        "organization": dataset_info.get("organization", ""),
        "cod_level": dataset_info.get("cod_level"),
        "resource_id": resource_info.get("id", ""),
        "resource_format": resource_info.get("format", ""),
        "download_url": resource_info.get("download_url", ""),
        "last_modified": resource_info.get("last_modified", ""),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


def write_cod_ab_metadata(iso3: str, metadata: dict) -> Path:
    """Write COD-AB metadata JSON alongside the downloaded data.

    Returns the path to the metadata file.
    """
    ensure_baseline(iso3)
    meta_dir = baseline_dir(iso3) / "cod-ab"
    meta_dir.mkdir(parents=True, exist_ok=True)
    meta_path = meta_dir / "metadata.json"
    _write_json(metadata, meta_path)
    return meta_path


# Admin-level field normalization schema
# These are the standard field names expected by downstream exposure analysis
NORMALIZED_FIELDS = {
    "iso3": "ISO3 country code",
    "admin_level": "Administrative level (0, 1, 2, ...)",
    "admin_name": "Administrative unit name",
    "admin_pcode": "P-code of the admin unit",
    "parent_pcode": "P-code of the parent admin unit",
}

# Common COD-AB field patterns → normalized field names
FIELD_MAPPING_PATTERNS: dict[str, list[str]] = {
    "admin_name": [
        "ADM{level}_EN", "ADM{level}_NAME", "admin{level}Name_en",
        "NAME_{level}", "adm{level}_name",
    ],
    "admin_pcode": [
        "ADM{level}_PCODE", "admin{level}Pcode", "PCODE_{level}",
        "adm{level}_pcode",
    ],
    "parent_pcode": [
        "ADM{parent}_PCODE", "admin{parent}Pcode", "PCODE_{parent}",
    ],
}


def detect_admin_fields(
    field_names: list[str],
    admin_level: int,
) -> dict[str, str | None]:
    """Map actual GIS field names to normalized field names.

    Args:
        field_names: List of field names from the GIS file.
        admin_level: The administrative level being processed.

    Returns:
        Dict mapping normalized field names → detected actual field names.
    """
    result: dict[str, str | None] = {
        "admin_name": None,
        "admin_pcode": None,
        "parent_pcode": None,
    }
    parent_level = admin_level - 1

    fields_upper = {f.upper(): f for f in field_names}

    for norm_key, patterns in FIELD_MAPPING_PATTERNS.items():
        for pattern in patterns:
            level_val = admin_level if norm_key != "parent_pcode" else parent_level
            candidate = pattern.format(level=level_val, parent=parent_level)
            if candidate.upper() in fields_upper:
                result[norm_key] = fields_upper[candidate.upper()]
                break

    return result


def _default_download(url: str) -> bytes:
    """Default HTTP download returning bytes."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()
