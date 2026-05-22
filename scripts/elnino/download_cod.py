"""Download COD-AB (admin boundaries) and COD-PS (population) from HDX for El Niño countries.

Uses the HDX CKAN API to discover datasets, then downloads shapefile ZIPs.
Falls back to geoBoundaries for countries without HDX COD coverage.

Usage:
    python scripts/elnino/download_cod.py                     # Download all
    python scripts/elnino/download_cod.py --country FJI       # Single country
    python scripts/elnino/download_cod.py --list              # Show availability
    python scripts/elnino/download_cod.py --type ab           # Only boundaries
    python scripts/elnino/download_cod.py --type ps           # Only population

Outputs:
    data/events/elnino/asia-pacific/cod_ab/{iso3}/            # Shapefiles
    data/events/elnino/asia-pacific/cod_ps/{iso3}/            # Population CSVs/Excel
"""

import io
import json
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import REGIONS, DATA_DIR

REGION_DIR = DATA_DIR / "asia-pacific"
COD_AB_DIR = REGION_DIR / "cod_ab"
COD_PS_DIR = REGION_DIR / "cod_ps"
HEADERS = {"User-Agent": "A-A-Tools/1.0 (OCHA Humanitarian Analysis)"}
HDX_BASE = "https://data.humdata.org"
CKAN_API = f"{HDX_BASE}/api/3/action"

# Countries without HDX COD coverage — fall back to geoBoundaries
GEOBOUNDARIES_FALLBACK = {"WSM", "TUV", "MHL", "PLW", "NRU", "COK", "NIU", "TKL"}


def hdx_package_show(dataset_id):
    """Fetch dataset metadata from HDX CKAN API."""
    url = f"{CKAN_API}/package_show?id={dataset_id}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if resp.status_code != 200:
        return None
    data = resp.json()
    if not data.get("success"):
        return None
    return data["result"]


def find_best_resource(resources, prefer_formats=None, prefer_keywords=None):
    """Find the best resource from a list, preferring shapefiles with highest admin level."""
    if prefer_formats is None:
        prefer_formats = ["shp", "shapefile", "geojson"]
    if prefer_keywords is None:
        prefer_keywords = []

    candidates = []
    for res in resources:
        fmt = (res.get("format") or "").lower()
        name = (res.get("name") or "").lower()
        desc = (res.get("description") or "").lower()
        url = (res.get("url") or "").lower()

        # Check format match
        format_match = any(f in fmt or f in name for f in prefer_formats)
        if not format_match:
            continue

        # Score by admin level (prefer highest available in one file)
        score = 0
        if "adm3" in name or "adm3" in url:
            score = 3
        elif "adm2" in name or "adm2" in url:
            score = 2
        elif "adm1" in name or "adm1" in url:
            score = 1
        # Prefer "all levels" bundles
        if "admin_boundaries" in name or "admbnda" not in name:
            score += 0.5

        # Keyword bonus
        for kw in prefer_keywords:
            if kw in name or kw in desc:
                score += 1

        candidates.append((score, res))

    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def download_and_extract(url, dest_dir, label):
    """Download a file (ZIP or direct) and extract/save it."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, headers=HEADERS, timeout=180, stream=True)
    resp.raise_for_status()

    content = resp.content
    size_mb = len(content) / (1024 * 1024)

    # Check if it's a ZIP
    if url.endswith(".zip") or content[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                zf.extractall(dest_dir)
            return f"extracted ZIP ({size_mb:.1f} MB, {len(zipfile.ZipFile(io.BytesIO(content)).namelist())} files)"
        except zipfile.BadZipFile:
            pass

    # Save as-is (GeoJSON, CSV, Excel)
    filename = url.split("/")[-1].split("?")[0]
    if not filename:
        filename = f"{label}.dat"
    out_path = dest_dir / filename
    out_path.write_bytes(content)
    return f"saved {filename} ({size_mb:.1f} MB)"


def download_geoboundaries(iso3, dest_dir):
    """Fallback: download from geoBoundaries API."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for adm_level in ["ADM0", "ADM1"]:
        api_url = f"https://www.geoboundaries.org/api/current/gbOpen/{iso3}/{adm_level}/"
        try:
            resp = requests.get(api_url, timeout=30)
            meta = resp.json()
            geojson_url = meta.get("gjDownloadURL")
            if not geojson_url:
                continue
            resp = requests.get(geojson_url, timeout=120)
            resp.raise_for_status()
            out_path = dest_dir / f"{iso3.lower()}_{adm_level.lower()}.geojson"
            out_path.write_bytes(resp.content)
            results.append(adm_level)
        except Exception:
            continue
    return results


def download_cod_ab(iso3, force=False):
    """Download COD-AB for a country."""
    dest_dir = COD_AB_DIR / iso3
    manifest_path = dest_dir / "_manifest.json"

    if manifest_path.exists() and not force:
        return "already downloaded (use --force to re-download)"

    if iso3 in GEOBOUNDARIES_FALLBACK:
        levels = download_geoboundaries(iso3, dest_dir)
        if levels:
            manifest = {
                "iso3": iso3,
                "source": "geoBoundaries",
                "levels": levels,
                "downloaded_at": datetime.now().isoformat(),
            }
            with open(manifest_path, "w") as f:
                json.dump(manifest, f, indent=2)
            return f"geoBoundaries fallback: {', '.join(levels)}"
        return "FAILED: no geoBoundaries data"

    # Try HDX COD-AB
    pkg = hdx_package_show(f"cod-ab-{iso3.lower()}")
    if not pkg:
        # Try fallback
        levels = download_geoboundaries(iso3, dest_dir)
        if levels:
            manifest = {
                "iso3": iso3,
                "source": "geoBoundaries (HDX not available)",
                "levels": levels,
                "downloaded_at": datetime.now().isoformat(),
            }
            with open(manifest_path, "w") as f:
                json.dump(manifest, f, indent=2)
            return f"geoBoundaries fallback (no HDX): {', '.join(levels)}"
        return "FAILED: no HDX or geoBoundaries data"

    resources = pkg.get("resources", [])
    # Prefer SHP format
    best = find_best_resource(resources, prefer_formats=["shp", "shapefile"])
    if not best:
        # Try GeoJSON
        best = find_best_resource(resources, prefer_formats=["geojson", "json"])
    if not best:
        # Just take the first downloadable resource
        best = resources[0] if resources else None

    if not best:
        return "FAILED: no downloadable resources"

    url = best["url"]
    result = download_and_extract(url, dest_dir, f"cod-ab-{iso3}")

    # Also try to get lower-level admin boundaries if available
    # Download all SHP resources (usually bundled by admin level)
    shp_resources = [r for r in resources
                     if "shp" in (r.get("format") or "").lower()
                     or ".shp" in (r.get("url") or "").lower()]

    downloaded_resources = [best["name"]]
    for res in shp_resources:
        if res["id"] == best["id"]:
            continue
        try:
            download_and_extract(res["url"], dest_dir, res.get("name", ""))
            downloaded_resources.append(res.get("name", res["id"]))
        except Exception:
            pass

    manifest = {
        "iso3": iso3,
        "source": "HDX COD-AB",
        "dataset_id": pkg["id"],
        "dataset_title": pkg["title"],
        "resources_downloaded": downloaded_resources,
        "downloaded_at": datetime.now().isoformat(),
        "hdx_url": f"{HDX_BASE}/dataset/cod-ab-{iso3.lower()}",
    }
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    return f"HDX COD-AB: {result} ({len(downloaded_resources)} resources)"


def download_cod_ps(iso3, force=False):
    """Download COD-PS for a country."""
    dest_dir = COD_PS_DIR / iso3
    manifest_path = dest_dir / "_manifest.json"

    if manifest_path.exists() and not force:
        return "already downloaded (use --force to re-download)"

    pkg = hdx_package_show(f"cod-ps-{iso3.lower()}")
    if not pkg:
        return "NOT AVAILABLE on HDX"

    resources = pkg.get("resources", [])
    if not resources:
        return "FAILED: no resources"

    dest_dir.mkdir(parents=True, exist_ok=True)

    # Download CSV and Excel resources (population tables)
    downloaded = []
    for res in resources:
        fmt = (res.get("format") or "").lower()
        name = (res.get("name") or "").lower()

        # Prefer CSV/Excel with population data
        if fmt in ("csv", "xlsx", "xls") or any(ext in name for ext in [".csv", ".xlsx", ".xls"]):
            try:
                url = res["url"]
                filename = url.split("/")[-1].split("?")[0]
                resp = requests.get(url, headers=HEADERS, timeout=120)
                resp.raise_for_status()
                out_path = dest_dir / filename
                out_path.write_bytes(resp.content)
                downloaded.append(filename)
            except Exception as e:
                pass

    if not downloaded:
        # Fallback: download whatever is available
        res = resources[0]
        try:
            url = res["url"]
            filename = url.split("/")[-1].split("?")[0]
            resp = requests.get(url, headers=HEADERS, timeout=120)
            resp.raise_for_status()
            out_path = dest_dir / filename
            out_path.write_bytes(resp.content)
            downloaded.append(filename)
        except Exception:
            return "FAILED: download error"

    manifest = {
        "iso3": iso3,
        "source": "HDX COD-PS",
        "dataset_id": pkg["id"],
        "dataset_title": pkg["title"],
        "files_downloaded": downloaded,
        "downloaded_at": datetime.now().isoformat(),
        "hdx_url": f"{HDX_BASE}/dataset/cod-ps-{iso3.lower()}",
    }
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    return f"HDX COD-PS: {len(downloaded)} files"


def check_availability(countries):
    """Check and display COD availability for all countries."""
    print(f"\n{'='*80}")
    print(f"{'ISO3':<5} {'Country':<25} {'COD-AB':<12} {'COD-PS':<12} {'Notes'}")
    print(f"{'-'*80}")

    for iso3, name in countries.items():
        ab_status = "?"
        ps_status = "?"
        notes = ""

        if iso3 in GEOBOUNDARIES_FALLBACK:
            ab_status = "geoBndry"
            ps_status = "—"
            notes = "No HDX COD"
        else:
            pkg_ab = hdx_package_show(f"cod-ab-{iso3.lower()}")
            if pkg_ab:
                n_res = len([r for r in pkg_ab["resources"] if "shp" in (r.get("format") or "").lower()])
                ab_status = f"YES ({n_res})"
            else:
                ab_status = "geoBndry"
                notes = "HDX fallback"

            pkg_ps = hdx_package_show(f"cod-ps-{iso3.lower()}")
            if pkg_ps:
                ps_status = f"YES ({len(pkg_ps['resources'])})"
            else:
                ps_status = "NO"

        print(f"{iso3:<5} {name:<25} {ab_status:<12} {ps_status:<12} {notes}")
        time.sleep(0.3)

    print(f"{'='*80}")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Download COD-AB and COD-PS from HDX")
    parser.add_argument("--country", default=None, help="Single country ISO3")
    parser.add_argument("--type", choices=["ab", "ps", "both"], default="both",
                        help="Download type: ab (boundaries), ps (population), both")
    parser.add_argument("--list", action="store_true", help="Check availability only")
    parser.add_argument("--force", action="store_true", help="Re-download existing")
    args = parser.parse_args()

    countries = REGIONS["asia-pacific"]["countries"]

    if args.country:
        iso3 = args.country.upper()
        if iso3 not in countries:
            print(f"Error: '{iso3}' not in region. Available: {list(countries.keys())}")
            sys.exit(1)
        countries = {iso3: countries[iso3]}

    if args.list:
        check_availability(countries)
        return

    print(f"\n{'='*60}")
    print(f"Downloading COD data — El Niño Asia-Pacific")
    print(f"Countries: {len(countries)} | Type: {args.type}")
    print(f"{'='*60}\n")

    results_ab = {}
    results_ps = {}

    for iso3, name in countries.items():
        print(f"\n  [{iso3}] {name}")

        if args.type in ("ab", "both"):
            print(f"    COD-AB: ", end="", flush=True)
            result = download_cod_ab(iso3, force=args.force)
            print(result)
            results_ab[iso3] = result
            time.sleep(1)

        if args.type in ("ps", "both"):
            print(f"    COD-PS: ", end="", flush=True)
            result = download_cod_ps(iso3, force=args.force)
            print(result)
            results_ps[iso3] = result
            time.sleep(1)

    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'-'*60}")
    if results_ab:
        success = sum(1 for v in results_ab.values() if "FAILED" not in v)
        print(f"  COD-AB: {success}/{len(results_ab)} successful")
    if results_ps:
        success = sum(1 for v in results_ps.values() if "FAILED" not in v and "NOT AVAILABLE" not in v)
        print(f"  COD-PS: {success}/{len(results_ps)} successful")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
