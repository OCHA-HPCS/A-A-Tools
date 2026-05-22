"""Download administrative boundaries for El Niño Asia-Pacific analysis.

Usage:
    python scripts/elnino/download_boundaries.py                  # Download all Pacific nations
    python scripts/elnino/download_boundaries.py --country FJI    # Download one country
    python scripts/elnino/download_boundaries.py --list           # List available countries

Sources:
    - geoBoundaries API (open, global coverage, GeoJSON format)
    - Downloads ADM0 (national) and ADM1 (province/state) for each country

Saves to: data/events/elnino/asia-pacific/boundaries/{iso3}/
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent.parent

sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import REGIONS, DATA_DIR

BOUNDARIES_DIR = DATA_DIR / "asia-pacific" / "boundaries"
HEADERS = {"User-Agent": "A-A-Tools/1.0 (OCHA Humanitarian Analysis)"}

# Pacific Island nations — priority focus for OCHA ROAP
PACIFIC_COUNTRIES = {
    "FJI": "Fiji",
    "PNG": "Papua New Guinea",
    "SLB": "Solomon Islands",
    "VUT": "Vanuatu",
    "WSM": "Samoa",
    "TON": "Tonga",
    "KIR": "Kiribati",
    "TUV": "Tuvalu",
    "MHL": "Marshall Islands",
    "FSM": "Micronesia (Federated States of)",
    "PLW": "Palau",
    "COK": "Cook Islands",
    "PHL": "Philippines",
    "IDN": "Indonesia",
    "TLS": "Timor-Leste",
    "VNM": "Viet Nam",
    "KHM": "Cambodia",
    "MMR": "Myanmar",
    "LAO": "Lao People's Democratic Republic",
    "THA": "Thailand",
    "BGD": "Bangladesh",
    "NPL": "Nepal",
    "PAK": "Pakistan",
}

# Admin levels to download per country
ADM_LEVELS = ["ADM0", "ADM1"]


def download_geoboundaries(iso3, adm_level, dest_folder):
    """Fetch GeoJSON from geoBoundaries API for a country + admin level."""
    api_url = f"https://www.geoboundaries.org/api/current/gbOpen/{iso3}/{adm_level}/"

    try:
        resp = requests.get(api_url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            return f"api_error_{resp.status_code}"
        meta = resp.json()
    except requests.exceptions.Timeout:
        return "timeout"
    except Exception as e:
        return f"error: {e}"

    geojson_url = meta.get("gjDownloadURL")
    if not geojson_url:
        return "no_geojson_url"

    # Download the actual GeoJSON
    try:
        resp = requests.get(geojson_url, headers=HEADERS, timeout=120)
        resp.raise_for_status()
    except Exception as e:
        return f"download_error: {e}"

    dest_folder.mkdir(parents=True, exist_ok=True)
    out_path = dest_folder / f"{iso3.lower()}_{adm_level.lower()}.geojson"
    out_path.write_bytes(resp.content)

    # Also save metadata
    meta_path = dest_folder / f"{iso3.lower()}_{adm_level.lower()}_meta.json"
    meta_info = {
        "iso3": iso3,
        "adm_level": adm_level,
        "source": "geoBoundaries",
        "source_url": api_url,
        "geojson_url": geojson_url,
        "license": meta.get("boundaryLicense", ""),
        "source_name": meta.get("boundarySource-1", ""),
        "downloaded_at": datetime.now().isoformat(),
        "file_size_bytes": out_path.stat().st_size,
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta_info, f, indent=2)

    return out_path.stat().st_size


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Download boundaries for El Niño Pacific analysis")
    parser.add_argument("--country", default=None,
                        help="Download for a specific country (ISO3 code)")
    parser.add_argument("--list", action="store_true",
                        help="List available countries")
    parser.add_argument("--levels", default="ADM0,ADM1",
                        help="Comma-separated admin levels (default: ADM0,ADM1)")
    args = parser.parse_args()

    if args.list:
        print(f"\n{'ISO3':<6} {'Country'}")
        print("-" * 50)
        for iso3, name in sorted(PACIFIC_COUNTRIES.items(), key=lambda x: x[1]):
            print(f"{iso3:<6} {name}")
        print(f"\nTotal: {len(PACIFIC_COUNTRIES)} countries")
        return

    levels = [l.strip().upper() for l in args.levels.split(",")]
    countries = {}
    if args.country:
        iso3 = args.country.upper()
        if iso3 not in PACIFIC_COUNTRIES:
            print(f"Error: '{iso3}' not in Pacific countries list. Use --list to see options.")
            sys.exit(1)
        countries = {iso3: PACIFIC_COUNTRIES[iso3]}
    else:
        countries = PACIFIC_COUNTRIES

    print(f"\n{'='*60}")
    print(f"El Niño Pacific Boundaries Download")
    print(f"Countries: {len(countries)}")
    print(f"Admin levels: {', '.join(levels)}")
    print(f"Destination: {BOUNDARIES_DIR.relative_to(BASE_DIR)}")
    print(f"Source: geoBoundaries API")
    print(f"{'='*60}\n")

    results = {"downloaded": 0, "failed": 0, "skipped": 0}
    manifest = {}

    for iso3, name in countries.items():
        print(f"  {iso3} — {name}")
        manifest[iso3] = {"name": name, "levels": {}}

        for level in levels:
            dest_folder = BOUNDARIES_DIR / iso3.lower()
            out_path = dest_folder / f"{iso3.lower()}_{level.lower()}.geojson"

            if out_path.exists():
                size_kb = out_path.stat().st_size / 1024
                print(f"    {level}: already exists ({size_kb:.0f} KB)")
                results["skipped"] += 1
                manifest[iso3]["levels"][level] = {"status": "exists", "size_kb": round(size_kb)}
                continue

            result = download_geoboundaries(iso3, level, dest_folder)

            if isinstance(result, int):
                size_kb = result / 1024
                print(f"    {level}: ✓ downloaded ({size_kb:.0f} KB)")
                results["downloaded"] += 1
                manifest[iso3]["levels"][level] = {"status": "downloaded", "size_kb": round(size_kb)}
            else:
                print(f"    {level}: ✗ {result}")
                results["failed"] += 1
                manifest[iso3]["levels"][level] = {"status": "failed", "error": result}

    # Save manifest
    manifest_path = BOUNDARIES_DIR / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_data = {
        "downloaded_at": datetime.now().isoformat(),
        "source": "geoBoundaries API (gbOpen)",
        "countries": manifest,
        "results": results,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*60}")
    print(f"Summary: {results['downloaded']} downloaded, "
          f"{results['skipped']} already existed, "
          f"{results['failed']} failed")
    print(f"Manifest: {manifest_path.relative_to(BASE_DIR)}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
