"""COD-PS (Common Operational Dataset - Population Statistics) baseline adapter.

Downloads COD-PS datasets from HDX for selected countries. COD-PS includes
operational infrastructure layers: health facilities, education facilities,
populated places, and other point/line datasets.

Roadmap ID: II-08.01
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..paths import baseline_dir
from ..schemas import _write_json, _read_json
from .registry import register_dataset

logger = logging.getLogger(__name__)

# HDX search patterns for COD-PS datasets
COD_PS_SEARCH_TAGS = ["cod-ps", "common operational dataset"]

# Infrastructure layer classification based on dataset/resource names
LAYER_CLASSIFICATIONS = {
    "health": ["health", "hospital", "clinic", "hfac", "hf_"],
    "education": ["education", "school", "educ", "ef_"],
    "populated_places": ["populated", "place", "settlement", "pop_"],
    "transportation": ["road", "transport", "airport", "port", "bridge"],
}


def search_cod_ps(iso3: str, http_getter=None) -> list[dict]:
    """Search HDX for COD-PS datasets for a country.

    Args:
        iso3: ISO3 country code.
        http_getter: Optional HTTP getter for testing.

    Returns:
        List of dataset metadata dicts from HDX CKAN API.
    """
    import urllib.request

    getter = http_getter or (lambda url: urllib.request.urlopen(url).read().decode())

    query = f"cod-ps+{iso3.lower()}"
    url = (
        f"https://data.humdata.org/api/3/action/package_search"
        f"?q={query}&rows=20&sort=metadata_modified+desc"
    )

    try:
        text = getter(url)
        data = json.loads(text)
        results = data.get("result", {}).get("results", [])
        # Filter to likely COD-PS datasets
        filtered = []
        for ds in results:
            name = (ds.get("name", "") + " " + ds.get("title", "")).lower()
            if iso3.lower() in name and any(t in name for t in ["cod-ps", "operational"]):
                filtered.append(ds)
        return filtered if filtered else results[:5]
    except Exception as e:
        logger.warning("HDX COD-PS search failed for %s: %s", iso3, e)
        return []


def classify_resource(resource: dict) -> str | None:
    """Classify an HDX resource into an infrastructure layer.

    Returns layer name (health, education, etc.) or None if unclassified.
    """
    name = (resource.get("name", "") + " " + resource.get("description", "")).lower()
    for layer, keywords in LAYER_CLASSIFICATIONS.items():
        if any(kw in name for kw in keywords):
            return layer
    return None


def download_cod_ps(
    iso3: str,
    resources: list[dict],
    http_getter=None,
) -> list[dict]:
    """Download COD-PS resources for a country.

    Args:
        iso3: ISO3 country code.
        resources: List of HDX resource dicts with download_url.
        http_getter: Optional HTTP getter (url -> bytes) for testing.

    Returns:
        List of download result dicts with local_path, layer, checksum.
    """
    import urllib.request

    getter = http_getter or _default_download

    cod_ps_dir = baseline_dir(iso3) / "cod-ps"
    cod_ps_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for res in resources:
        url = res.get("download_url") or res.get("url")
        if not url:
            continue

        name = res.get("name", "unknown")
        fmt = res.get("format", "").lower() or _guess_format(url)
        filename = f"{_safe_filename(name)}.{fmt}" if fmt else _safe_filename(name)
        dest = cod_ps_dir / filename

        if dest.exists():
            logger.info("COD-PS resource already exists: %s", dest)
            results.append({
                "name": name,
                "layer": classify_resource(res),
                "local_path": str(dest),
                "url": url,
                "format": fmt,
                "status": "skipped",
            })
            continue

        try:
            data = getter(url)
            dest.write_bytes(data)
            checksum = hashlib.sha256(data).hexdigest()

            layer = classify_resource(res)
            result = {
                "name": name,
                "layer": layer,
                "local_path": str(dest),
                "url": url,
                "format": fmt,
                "checksum": checksum,
                "status": "downloaded",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
            results.append(result)

            # Register in baseline index
            register_dataset(
                iso3=iso3,
                dataset_id=f"cod-ps-{_safe_filename(name)}",
                dataset_type="cod-ps",
                status="available",
                local_path=str(dest),
                source_url=url,
                checksum=checksum,
                notes=f"layer={layer}, format={fmt}",
            )
            logger.info("Downloaded COD-PS: %s -> %s", name, dest)

        except Exception as e:
            logger.warning("COD-PS download failed for %s: %s", name, e)
            results.append({
                "name": name,
                "layer": classify_resource(res),
                "url": url,
                "status": "failed",
                "error": str(e),
            })

    # Write metadata
    meta_path = cod_ps_dir / "metadata.json"
    _write_json({
        "iso3": iso3,
        "dataset_type": "cod-ps",
        "resources": results,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }, meta_path)

    return results


def load_cod_ps_layers(iso3: str) -> dict[str, Path]:
    """Load available COD-PS layers for a country.

    Returns dict mapping layer name -> local file path.
    """
    cod_ps_dir = baseline_dir(iso3) / "cod-ps"
    meta_path = cod_ps_dir / "metadata.json"

    if not meta_path.exists():
        return {}

    meta = _read_json(meta_path)

    layers: dict[str, Path] = {}
    for res in meta.get("resources", []):
        layer = res.get("layer")
        local_path = res.get("local_path")
        if layer and local_path and Path(local_path).exists():
            layers[layer] = Path(local_path)

    return layers


def _default_download(url: str) -> bytes:
    """Default HTTP download returning bytes."""
    import urllib.request
    return urllib.request.urlopen(url).read()


def _safe_filename(name: str) -> str:
    """Convert a resource name to a safe filename."""
    import re
    safe = re.sub(r"[^\w\-.]", "_", name.lower())
    return safe[:80]


def _guess_format(url: str) -> str:
    """Guess format from URL extension."""
    from pathlib import PurePosixPath
    suffix = PurePosixPath(url.split("?")[0]).suffix.lstrip(".")
    return suffix if suffix else "bin"
