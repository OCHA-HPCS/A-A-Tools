"""Download El Niño related reports from ReliefWeb API v2.

Usage:
    python scripts/elnino/download_reliefweb.py                     # Download Asia-Pacific reports
    python scripts/elnino/download_reliefweb.py --region global     # Download all El Niño reports
    python scripts/elnino/download_reliefweb.py --list              # Dry run — list without downloading
    python scripts/elnino/download_reliefweb.py --limit 50          # Limit number of reports

Since El Niño is not registered as a ReliefWeb disaster, this script searches
by keyword in report titles (El Nino, ENSO, La Nina) and filters by region/country.
"""

import json
import os
import re
import sys
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import REGIONS, RELIEFWEB_SEARCH, region_data_dir

APPNAME = os.getenv("RELIEFWEB_API_APPNAME", "")
API_BASE = os.getenv("RELIEFWEB_API_BASE_URL", "https://api.reliefweb.int/v2")
HEADERS = {"Content-Type": "application/json; charset=utf-8", "User-Agent": "A-A-Tools/1.0"}


def rw_api_post(endpoint, payload):
    """POST to ReliefWeb API v2 and return parsed JSON."""
    url = f"{API_BASE}/{endpoint}?appname={urllib.parse.quote(APPNAME)}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def build_filter(region_key):
    """Build ReliefWeb filter for El Niño reports by region."""
    # Keyword filter — match any El Niño related term in title
    keyword_conditions = [
        {"field": "title", "value": kw}
        for kw in RELIEFWEB_SEARCH["keywords"]
    ]
    keyword_filter = {"operator": "OR", "conditions": keyword_conditions}

    # Date filter
    date_range = RELIEFWEB_SEARCH["date_range"]
    date_filter = {
        "field": "date.original",
        "value": {
            "from": f"{date_range['from']}T00:00:00+00:00",
            "to": f"{date_range['to']}T23:59:59+00:00",
        },
    }

    conditions = [keyword_filter, date_filter]

    # Country filter for regional searches
    if region_key != "global":
        region_cfg = REGIONS.get(region_key, {})
        countries = list(region_cfg.get("countries", {}).keys())
        if countries:
            country_filter = {
                "operator": "OR",
                "conditions": [
                    {"field": "country.iso3", "value": iso3}
                    for iso3 in countries
                ],
            }
            conditions.append(country_filter)

    return {"operator": "AND", "conditions": conditions}


def fetch_reports(region_key, limit=100):
    """Fetch El Niño reports from ReliefWeb for a given region."""
    filter_spec = build_filter(region_key)

    payload = {
        "limit": min(limit, 100),
        "filter": filter_spec,
        "fields": {
            "include": [
                "title",
                "date.original",
                "source.name",
                "format.name",
                "primary_country.iso3",
                "primary_country.name",
                "country.iso3",
                "country.name",
                "file.url",
                "file.filename",
                "file.mimetype",
                "url_alias",
            ]
        },
        "sort": ["date.original:desc"],
    }

    result = rw_api_post("reports", payload)
    total = result.get("totalCount", 0)
    data = result.get("data", [])

    # Paginate if needed
    if total > limit:
        total = limit  # Cap at requested limit
    while len(data) < total:
        payload["offset"] = len(data)
        payload["limit"] = min(100, total - len(data))
        page = rw_api_post("reports", payload)
        page_data = page.get("data", [])
        if not page_data:
            break
        data.extend(page_data)

    return data, total


def sanitize_filename(name, max_len=120):
    """Create a safe filename from a title string."""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", "_", name)
    name = re.sub(r"_+", "_", name).strip("_")
    if len(name) > max_len:
        name = name[:max_len].rstrip("_")
    return name


def download_file(url, dest_path):
    """Download a file if it doesn't already exist."""
    if dest_path.exists():
        return "skipped"
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(dest_path, "wb") as f:
                f.write(resp.read())
        return "downloaded"
    except Exception as e:
        print(f"  FAILED: {e}")
        return "failed"


def determine_subfolder(fields, region_key):
    """Determine subfolder based on primary country or 'general'."""
    primary_iso3 = fields.get("primary_country", {}).get("iso3", "")
    if region_key != "global" and primary_iso3:
        region_countries = REGIONS.get(region_key, {}).get("countries", {})
        if primary_iso3 in region_countries:
            return primary_iso3.lower()
    return "general"


def process_reports(region_key, reports, dry_run=False):
    """Download attachments from reports into regional data folder."""
    data_dir = region_data_dir(region_key) / "reliefweb"
    downloaded, skipped, failed = 0, 0, 0
    manifest_entries = []

    for item in reports:
        fields = item.get("fields", {})
        title = fields.get("title", "Untitled")
        date_str = fields.get("date", {}).get("original", "")[:10]
        sources = ", ".join(s.get("name", "") for s in fields.get("source", []))
        primary_country = fields.get("primary_country", {}).get("name", "World")
        subfolder = determine_subfolder(fields, region_key)
        files = fields.get("file", [])

        entry = {
            "title": title,
            "date": date_str,
            "sources": sources,
            "primary_country": primary_country,
            "url_alias": fields.get("url_alias", ""),
            "files_downloaded": [],
        }

        if dry_run:
            fmt = fields.get("format", [])
            fmt_name = fmt[0].get("name", "") if isinstance(fmt, list) and fmt else ""
            print(f"  {date_str} | {primary_country:20s} | {fmt_name:12s} | {title[:80]}")
            manifest_entries.append(entry)
            continue

        if not files:
            # No attachments — record metadata only
            manifest_entries.append(entry)
            continue

        if isinstance(files, dict):
            files = [files]

        for file_info in files:
            url = file_info.get("url", "")
            filename = file_info.get("filename", "")
            if not url:
                continue

            # Build filename: date_sanitized-title.ext
            ext = Path(filename).suffix if filename else ".pdf"
            safe_title = sanitize_filename(title)
            dest_name = f"{date_str}_{safe_title}{ext}"
            dest_path = data_dir / subfolder / dest_name

            status = download_file(url, dest_path)
            if status == "downloaded":
                downloaded += 1
                entry["files_downloaded"].append(str(dest_path.relative_to(BASE_DIR)))
                print(f"  ✓ {dest_name[:80]}")
            elif status == "skipped":
                skipped += 1
            else:
                failed += 1

        manifest_entries.append(entry)

    # Write manifest
    if not dry_run:
        manifest_path = data_dir / "manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)

        # Merge with existing manifest if present
        existing = []
        if manifest_path.exists():
            with open(manifest_path, encoding="utf-8") as f:
                existing_data = json.load(f)
                existing = existing_data.get("reports", [])

        # Deduplicate by title+date
        existing_keys = {(e["title"], e["date"]) for e in existing}
        new_entries = [e for e in manifest_entries if (e["title"], e["date"]) not in existing_keys]
        all_entries = existing + new_entries

        manifest = {
            "region": region_key,
            "last_updated": datetime.utcnow().isoformat() + "Z",
            "total_reports": len(all_entries),
            "search_config": {
                "keywords": RELIEFWEB_SEARCH["keywords"],
                "date_range": RELIEFWEB_SEARCH["date_range"],
            },
            "reports": all_entries,
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        print(f"\n  Manifest: {manifest_path.relative_to(BASE_DIR)} ({len(all_entries)} reports)")

    return downloaded, skipped, failed


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Download El Niño reports from ReliefWeb")
    parser.add_argument("--region", default="asia-pacific",
                        choices=list(REGIONS.keys()),
                        help="Region to download for (default: asia-pacific)")
    parser.add_argument("--list", action="store_true",
                        help="List reports without downloading (dry run)")
    parser.add_argument("--limit", type=int, default=100,
                        help="Max number of reports to fetch (default: 100)")
    args = parser.parse_args()

    if not APPNAME:
        print("Error: RELIEFWEB_API_APPNAME not set in .env")
        sys.exit(1)

    region_cfg = REGIONS[args.region]
    print(f"\n{'='*60}")
    print(f"El Niño ReliefWeb Download — {region_cfg['label']}")
    print(f"Region: {args.region}")
    print(f"Keywords: {', '.join(RELIEFWEB_SEARCH['keywords'])}")
    print(f"Date range: {RELIEFWEB_SEARCH['date_range']['from']} to {RELIEFWEB_SEARCH['date_range']['to']}")
    if args.region != "global":
        print(f"Countries: {len(region_cfg['countries'])} Pacific/Asia nations")
    print(f"{'='*60}\n")

    print("Fetching reports from ReliefWeb API...")
    reports, total = fetch_reports(args.region, limit=args.limit)
    print(f"Found {total} total reports, fetched {len(reports)}\n")

    if not reports:
        print("No reports found matching criteria.")
        return

    if args.list:
        print(f"{'Date':<12} {'Country':<22} {'Format':<14} {'Title'}")
        print("-" * 100)

    downloaded, skipped, failed = process_reports(args.region, reports, dry_run=args.list)

    if not args.list:
        print(f"\n{'='*60}")
        print(f"Summary: {downloaded} downloaded, {skipped} already existed, {failed} failed")
        print(f"{'='*60}")


if __name__ == "__main__":
    main()
