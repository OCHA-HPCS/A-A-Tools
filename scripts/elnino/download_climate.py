"""Download ENSO climate data from NOAA, IRI, and other open sources.

Usage:
    python scripts/elnino/download_climate.py                  # Download all climate datasets
    python scripts/elnino/download_climate.py --dataset oni    # Download ONI only
    python scripts/elnino/download_climate.py --list           # List available datasets

Downloads:
    - NOAA ONI (Oceanic Niño Index) — monthly SST anomalies in Niño 3.4
    - NOAA SOI (Southern Oscillation Index)
    - NOAA SST anomalies (Niño regions 1+2, 3, 3.4, 4)
    - NOAA MEI (Multivariate ENSO Index)
    - IRI ENSO forecast plume
    - CPC ENSO diagnostic discussion (text)
    - NOAA global SST anomaly map data

All data saved to: data/events/elnino/{region}/climate_data/
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import DATA_DIR

CLIMATE_DIR = DATA_DIR / "global" / "climate_data"
HEADERS = {"User-Agent": "A-A-Tools/1.0 (OCHA Humanitarian Analysis)"}

# ---------------------------------------------------------------------------
# Dataset definitions — all public/open data sources
# ---------------------------------------------------------------------------

DATASETS = {
    "oni": {
        "name": "Oceanic Niño Index (ONI)",
        "description": "3-month running mean of SST anomalies in Niño 3.4 region (5°N-5°S, 170°W-120°W)",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
        "filename": "oni.txt",
        "format": "text/ascii",
        "update_freq": "monthly",
    },
    "soi": {
        "name": "Southern Oscillation Index (SOI)",
        "description": "Standardized Tahiti - Darwin sea level pressure difference",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/soi",
        "filename": "soi.txt",
        "format": "text/ascii",
        "update_freq": "monthly",
    },
    "nino_regions": {
        "name": "Niño Region SST Indices",
        "description": "Weekly SST anomalies for Niño 1+2, 3, 3.4, and 4 regions",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for",
        "filename": "nino_weekly_sst.txt",
        "format": "text/fortran",
        "update_freq": "weekly",
    },
    "mei": {
        "name": "Multivariate ENSO Index (MEI.v2)",
        "description": "Bimonthly MEI values combining SLP, SST, surface wind, and OLR",
        "source": "NOAA Physical Sciences Laboratory",
        "url": "https://psl.noaa.gov/enso/mei/data/meiv2.data",
        "filename": "mei_v2.txt",
        "format": "text/ascii",
        "update_freq": "bimonthly",
    },
    "enso_alert": {
        "name": "CPC ENSO Alert System Status",
        "description": "Current ENSO alert status and diagnostic discussion",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml",
        "filename": "enso_diagnostic_discussion.html",
        "format": "text/html",
        "update_freq": "monthly",
    },
    "oni_monthly": {
        "name": "ERSSTv5 Niño 3.4 Monthly",
        "description": "Monthly Niño 3.4 index from ERSSTv5",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/detrend.nino34.ascii.txt",
        "filename": "nino34_monthly.txt",
        "format": "text/ascii",
        "update_freq": "monthly",
    },
    "iri_forecast": {
        "name": "IRI ENSO Forecast",
        "description": "IRI/CPC official ENSO probability forecast",
        "source": "IRI Columbia University",
        "url": "https://iri.columbia.edu/our-expertise/climate/forecasts/enso/current/",
        "filename": "iri_enso_forecast.html",
        "format": "text/html",
        "update_freq": "monthly",
    },
    "iod": {
        "name": "Indian Ocean Dipole (DMI)",
        "description": "Dipole Mode Index — SST difference between western and eastern Indian Ocean",
        "source": "NOAA Physical Sciences Laboratory",
        "url": "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data",
        "filename": "dmi_iod.txt",
        "format": "text/ascii",
        "update_freq": "monthly",
    },
    "global_sst_anom": {
        "name": "Global SST Anomaly (Latest)",
        "description": "Current global SST anomaly analysis",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php",
        "filename": "oni_v5_current.html",
        "format": "text/html",
        "update_freq": "monthly",
    },
    "nino34_forecast": {
        "name": "CPC Niño 3.4 SST Forecast",
        "description": "Official CPC consolidated Niño 3.4 SST forecast",
        "source": "NOAA Climate Prediction Center",
        "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/lanina/enso_evolution-status-fcsts-web.pdf",
        "filename": "enso_evolution_status_forecast.pdf",
        "format": "application/pdf",
        "update_freq": "monthly",
    },
}


def download_file(url, dest_path, overwrite=False):
    """Download a file from URL to dest_path."""
    if dest_path.exists() and not overwrite:
        return "exists"
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read()
            with open(dest_path, "wb") as f:
                f.write(content)
        return "downloaded"
    except urllib.error.HTTPError as e:
        return f"http_error_{e.code}"
    except Exception as e:
        return f"error: {e}"


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Download ENSO climate data")
    parser.add_argument("--dataset", default=None, choices=list(DATASETS.keys()),
                        help="Download a specific dataset only")
    parser.add_argument("--list", action="store_true",
                        help="List available datasets without downloading")
    parser.add_argument("--refresh", action="store_true",
                        help="Re-download even if files exist (for updates)")
    args = parser.parse_args()

    if args.list:
        print(f"\n{'Dataset':<16} {'Name':<40} {'Source':<30} {'Freq'}")
        print("-" * 100)
        for key, ds in DATASETS.items():
            print(f"{key:<16} {ds['name']:<40} {ds['source']:<30} {ds['update_freq']}")
        print(f"\nTotal: {len(DATASETS)} datasets available")
        return

    datasets_to_download = {args.dataset: DATASETS[args.dataset]} if args.dataset else DATASETS

    print(f"\n{'='*60}")
    print(f"ENSO Climate Data Download")
    print(f"Destination: {CLIMATE_DIR.relative_to(BASE_DIR)}")
    print(f"Datasets: {len(datasets_to_download)}")
    print(f"Mode: {'refresh' if args.refresh else 'skip existing'}")
    print(f"{'='*60}\n")

    results = {"downloaded": [], "exists": [], "failed": []}

    for key, ds in datasets_to_download.items():
        dest = CLIMATE_DIR / ds["filename"]
        print(f"  [{key}] {ds['name']}")
        print(f"    Source: {ds['source']}")
        print(f"    URL: {ds['url'][:80]}")

        status = download_file(ds["url"], dest, overwrite=args.refresh)

        if status == "downloaded":
            size_kb = dest.stat().st_size / 1024
            print(f"    ✓ Downloaded ({size_kb:.1f} KB)")
            results["downloaded"].append(key)
        elif status == "exists":
            size_kb = dest.stat().st_size / 1024
            print(f"    — Already exists ({size_kb:.1f} KB)")
            results["exists"].append(key)
        else:
            print(f"    ✗ FAILED: {status}")
            results["failed"].append({"dataset": key, "error": status})
        print()

    # Write download manifest
    manifest = {
        "downloaded_at": datetime.now().isoformat(),
        "datasets": {},
        "results": results,
    }
    for key, ds in DATASETS.items():
        dest = CLIMATE_DIR / ds["filename"]
        manifest["datasets"][key] = {
            **ds,
            "local_path": str(dest.relative_to(BASE_DIR)),
            "exists": dest.exists(),
            "size_bytes": dest.stat().st_size if dest.exists() else 0,
        }

    manifest_path = CLIMATE_DIR / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"{'='*60}")
    print(f"Summary: {len(results['downloaded'])} downloaded, "
          f"{len(results['exists'])} already existed, "
          f"{len(results['failed'])} failed")
    if results["failed"]:
        print(f"\nFailed datasets:")
        for item in results["failed"]:
            print(f"  - {item['dataset']}: {item['error']}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
