"""Download situation reports and maps from ReliefWeb API v2 into SDR folders.

Usage:
    python scripts/download_sdr.py                    # Download for all events
    python scripts/download_sdr.py sinlaku-fsm        # Download for one event
    python scripts/download_sdr.py --list              # List available reports (dry run)

Reads event config from config/events.json and API credentials from .env.
Downloads PDFs/images into data/sdr/{event-slug}/{territory}/.
"""

import json
import os
import re
import sys
import urllib.request
import urllib.parse
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

APPNAME = os.getenv("RELIEFWEB_API_APPNAME", "")
API_BASE = os.getenv("RELIEFWEB_API_BASE_URL", "https://api.reliefweb.int/v2")
EVENTS_JSON = BASE_DIR / "config" / "events.json"
SDR_DIR = BASE_DIR / "data" / "sdr"

HEADERS = {"Content-Type": "application/json", "User-Agent": "A-A-Tools/1.0"}


def load_events(filter_slug=None):
    """Load event definitions from config/events.json."""
    with open(EVENTS_JSON, encoding="utf-8") as f:
        cfg = json.load(f)
    events = cfg["events"]
    if filter_slug:
        if filter_slug not in events:
            print(f"Error: event '{filter_slug}' not found. Available: {list(events.keys())}")
            sys.exit(1)
        return {filter_slug: events[filter_slug]}
    return events


def rw_api_post(endpoint, payload):
    """POST to ReliefWeb API v2 and return parsed JSON."""
    url = f"{API_BASE}/{endpoint}?appname={APPNAME}"
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def fetch_reports(event_cfg, limit=100):
    """Fetch all reports for a ReliefWeb disaster, including attachment URLs.

    Uses disaster.glide for precise filtering when available, falling back to
    disaster.name (which may match multiple events with the same storm name).
    """
    glide = event_cfg.get("glide", "")
    if glide:
        filter_spec = {"field": "disaster.glide", "value": glide}
    else:
        filter_spec = {"field": "disaster.name", "value": event_cfg["name"]}

    payload = {
        "limit": limit,
        "filter": filter_spec,
        "fields": {
            "include": [
                "title", "date.original", "source.name", "format.name",
                "primary_country.iso3", "country.iso3",
                "file.url", "file.filename", "file.mimetype",
                "url_alias"
            ]
        },
        "sort": ["date.original:desc"]
    }
    result = rw_api_post("reports", payload)
    total = result.get("totalCount", 0)
    data = result.get("data", [])
    # Paginate if more than limit
    if total > limit:
        for offset in range(limit, total, limit):
            payload["offset"] = offset
            page = rw_api_post("reports", payload)
            data.extend(page.get("data", []))
    return data


def sanitize_filename(name, max_len=120):
    """Create a safe filename from a title string."""
    # Remove/replace unsafe chars
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', '_', name)
    name = re.sub(r'_+', '_', name).strip('_')
    if len(name) > max_len:
        name = name[:max_len].rstrip('_')
    return name


def territory_from_report(report_fields, event_cfg):
    """Determine which territory subfolder a report belongs to."""
    primary = report_fields.get("primary_country", {}).get("iso3", "").lower()
    countries = [c.get("iso3", "").lower() for c in report_fields.get("country", [])]
    affected = [t.lower() for t in event_cfg.get("affected_territories", [])]

    # Use primary country if it's in our affected list
    if primary in affected:
        return primary
    # Otherwise first matching country
    for c in countries:
        if c in affected:
            return c
    # Fallback: use primary territory
    return event_cfg.get("primary_territory", "other").lower()


def download_file(url, dest_path):
    """Download a file if it doesn't already exist."""
    if dest_path.exists():
        return False  # Already downloaded
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(dest_path, "wb") as f:
                f.write(resp.read())
        return True
    except Exception as e:
        print(f"  FAILED: {e}")
        return False


def process_event(slug, event_cfg, dry_run=False):
    """Download all SDR documents for one event."""
    glide = event_cfg["glide"]
    print(f"\n{'='*60}")
    print(f"Event: {event_cfg['name']} ({slug})")
    print(f"GLIDE: {glide}")
    print(f"ReliefWeb: {event_cfg['reliefweb']['disaster_url']}")
    print(f"{'='*60}")

    reports = fetch_reports(event_cfg)
    print(f"Found {len(reports)} reports on ReliefWeb")

    downloaded, skipped, failed = 0, 0, 0
    manifest = []

    for item in reports:
        fields = item.get("fields", {})
        title = fields.get("title", "Untitled")
        date = fields.get("date", {}).get("original", "")[:10]
        fmt_raw = fields.get("format", [])
        fmt = fmt_raw[0].get("name", "Unknown") if isinstance(fmt_raw, list) and fmt_raw else fmt_raw.get("name", "Unknown") if isinstance(fmt_raw, dict) else "Unknown"
        sources = ", ".join(s.get("name", "") for s in fields.get("source", []))
        territory = territory_from_report(fields, event_cfg)
        files = fields.get("file", [])

        entry = {
            "id": item.get("id"),
            "title": title,
            "date": date,
            "format": fmt,
            "sources": sources,
            "territory": territory,
            "files": []
        }

        if dry_run:
            file_info = f" ({len(files)} files)" if files else " (no attachments)"
            print(f"  [{date}] [{territory.upper()}] {fmt}: {title}{file_info}")
            manifest.append(entry)
            continue

        if not files:
            # No attachments — skip (just a web report)
            manifest.append(entry)
            continue

        for fobj in files:
            file_url = fobj.get("url", "")
            orig_name = fobj.get("filename", "")
            mimetype = fobj.get("mimetype", "")

            if not file_url:
                continue

            # Build filename: date_sanitized-title.ext
            ext = Path(orig_name).suffix if orig_name else ".pdf"
            safe_title = sanitize_filename(title)
            dest_name = f"{date}_{safe_title}{ext}"
            dest_dir = SDR_DIR / slug / territory
            dest_path = dest_dir / dest_name

            if dest_path.exists():
                skipped += 1
                entry["files"].append({"path": str(dest_path.relative_to(BASE_DIR)), "status": "exists"})
            else:
                print(f"  Downloading: {dest_name[:80]}...")
                ok = download_file(file_url, dest_path)
                if ok:
                    downloaded += 1
                    entry["files"].append({"path": str(dest_path.relative_to(BASE_DIR)), "status": "new"})
                else:
                    failed += 1
                    entry["files"].append({"path": dest_name, "status": "failed"})

        manifest.append(entry)

    # Write manifest
    manifest_path = SDR_DIR / slug / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({
            "event_slug": slug,
            "glide": glide,
            "name": event_cfg["name"],
            "reliefweb_url": event_cfg["reliefweb"]["disaster_url"],
            "total_reports": len(reports),
            "downloaded": downloaded,
            "skipped": skipped,
            "failed": failed,
            "reports": manifest
        }, f, indent=2, ensure_ascii=False)

    if not dry_run:
        print(f"\nSummary: {downloaded} new, {skipped} existing, {failed} failed")
    print(f"Manifest: {manifest_path}")


def main():
    if not APPNAME:
        print("Error: RELIEFWEB_API_APPNAME not set in .env")
        sys.exit(1)

    args = sys.argv[1:]
    dry_run = "--list" in args
    args = [a for a in args if a != "--list"]
    filter_slug = args[0] if args else None

    events = load_events(filter_slug)

    for slug, cfg in events.items():
        process_event(slug, cfg, dry_run=dry_run)


if __name__ == "__main__":
    main()
