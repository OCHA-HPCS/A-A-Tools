"""SDR (Situation/Document Review) downloader and source index manager.

Downloads ReliefWeb reports/documents for selected events.
Manages the source index to track all downloaded sources.
"""

from __future__ import annotations

import hashlib
import logging
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .paths import (
    sdr_dir,
    sdr_manifest_file,
    source_index_file,
    event_sources_dir,
)
from .schemas import (
    SourceRecord,
    _read_json,
    _write_json,
    compute_checksum,
)

logger = logging.getLogger(__name__)


def download_sdr_documents(
    slug: str,
    sources: list[SourceRecord],
    http_getter=None,
) -> tuple[list[SourceRecord], int, int, int]:
    """Download SDR documents from discovered ReliefWeb sources.

    Args:
        slug: Event slug.
        sources: SourceRecord list from ReliefWeb product discovery.
        http_getter: Optional HTTP getter for testing (url -> bytes).

    Returns:
        Tuple of (updated_sources, downloaded_count, skipped_count, failed_count).
    """
    getter = http_getter or _default_download
    dest_root = sdr_dir(slug)
    dest_root.mkdir(parents=True, exist_ok=True)

    downloaded = 0
    skipped = 0
    failed = 0
    updated_sources: list[SourceRecord] = []

    for source in sources:
        if not source.url:
            updated_sources.append(source)
            continue

        # Build safe filename
        safe_title = _sanitize_filename(source.title or "untitled")
        ext = _ext_from_url(source.url)
        date_prefix = (source.published_at or "")[:10]
        if date_prefix:
            filename = f"{date_prefix}_{safe_title}{ext}"
        else:
            filename = f"{safe_title}{ext}"

        dest_path = dest_root / filename

        if dest_path.exists():
            skipped += 1
            source.local_path = str(dest_path)
            try:
                source.checksum = compute_checksum(dest_path)
            except Exception:
                pass
            updated_sources.append(source)
            continue

        try:
            data = getter(source.url)
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_bytes(data)
            source.local_path = str(dest_path)
            source.retrieved_at = datetime.now(timezone.utc).isoformat()
            source.checksum = hashlib.sha256(data).hexdigest()
            downloaded += 1
        except Exception as e:
            logger.warning("Failed to download %s: %s", source.url, e)
            failed += 1

        updated_sources.append(source)

    return updated_sources, downloaded, skipped, failed


def write_sdr_manifest(slug: str, sources: list[SourceRecord]) -> Path:
    """Write SDR manifest JSON."""
    manifest_path = sdr_manifest_file(slug)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(
        {
            "schema_version": "1.0",
            "event_slug": slug,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "report_count": len(sources),
            "reports": [s.to_dict() for s in sources],
        },
        manifest_path,
    )
    return manifest_path


def append_to_source_index(slug: str, sources: list[SourceRecord]) -> Path:
    """Append source records to the event source index, deduplicating by source_id.

    Returns the path to the source index file.
    """
    idx_path = source_index_file(slug)
    idx_path.parent.mkdir(parents=True, exist_ok=True)

    if idx_path.exists():
        data = _read_json(idx_path)
    else:
        data = {"schema_version": "1.0", "event_slug": slug, "sources": []}

    existing_ids = {s.get("source_id") for s in data["sources"]}

    for source in sources:
        if source.source_id not in existing_ids:
            data["sources"].append(source.to_dict())
            existing_ids.add(source.source_id)

    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_json(data, idx_path)
    return idx_path


def _default_download(url: str) -> bytes:
    """Default HTTP download implementation."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def _sanitize_filename(name: str, max_len: int = 100) -> str:
    """Create a safe filename from a title string."""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", "_", name)
    name = re.sub(r"_+", "_", name).strip("_")
    if len(name) > max_len:
        name = name[:max_len].rstrip("_")
    return name


def _ext_from_url(url: str) -> str:
    """Extract file extension from a URL."""
    path = url.split("?")[0].split("#")[0]
    if "." in path.split("/")[-1]:
        ext = "." + path.split("/")[-1].rsplit(".", 1)[-1].lower()
        if len(ext) <= 5:
            return ext
    return ".pdf"
