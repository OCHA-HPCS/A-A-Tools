"""Download administrative boundary shapefiles for both cyclone mapping projects.

Sources:
  - HDX COD-AB for PNG and Solomon Islands (Cyclone Maila)
  - geoBoundaries API for CNMI, Guam, FSM (Typhoon Sinlaku)
"""

import io
import os
import zipfile
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "boundaries"


def download_and_extract_zip(url: str, dest_folder: Path, label: str) -> None:
    """Download a ZIP file and extract it into dest_folder."""
    dest_folder.mkdir(parents=True, exist_ok=True)
    print(f"  Downloading {label} ...")
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        zf.extractall(dest_folder)
    print(f"  Extracted to {dest_folder}")


def download_geoboundaries_geojson(iso3: str, adm_level: str, dest_folder: Path) -> None:
    """Fetch a GeoJSON from the geoBoundaries API."""
    dest_folder.mkdir(parents=True, exist_ok=True)
    api_url = f"https://www.geoboundaries.org/api/current/gbOpen/{iso3}/{adm_level}/"
    print(f"  Fetching geoBoundaries metadata for {iso3} {adm_level} ...")
    resp = requests.get(api_url, timeout=60)
    try:
        meta = resp.json()
    except Exception:
        print(f"  SKIPPED: No {adm_level} data available for {iso3}")
        return
    geojson_url = meta.get("gjDownloadURL")
    if not geojson_url:
        print(f"  SKIPPED: No GeoJSON URL found for {iso3}/{adm_level}")
        return
    print(f"  Downloading GeoJSON from {geojson_url} ...")
    resp = requests.get(geojson_url, timeout=120)
    resp.raise_for_status()
    out_path = dest_folder / f"{iso3.lower()}_{adm_level.lower()}.geojson"
    out_path.write_bytes(resp.content)
    print(f"  Saved to {out_path}")


def main() -> None:
    # ── Cyclone Maila: PNG + Solomon Islands (HDX COD-AB) ──
    print("\n=== Cyclone Maila boundaries ===")
    maila_dir = DATA_DIR / "maila"

    # PNG - shapefiles (ADM0-3 in one ZIP)
    download_and_extract_zip(
        url="https://data.humdata.org/dataset/f260301d-c32f-4e9e-a7d6-05bde2f70b6b/resource/c0386530-3455-45b4-b413-f41ccbdd2215/download/png_admin_boundaries.shp.zip",
        dest_folder=maila_dir / "png_shp",
        label="PNG COD-AB SHP",
    )

    # Solomon Islands - ADM1 shapefile
    download_and_extract_zip(
        url="https://data.humdata.org/dataset/776dd627-a97a-4f86-9b0d-52ce64525120/resource/7df578eb-5cb7-42c1-adad-1d882c0a3322/download/slb_admbnda_adm1.zip",
        dest_folder=maila_dir / "slb_adm1",
        label="Solomon Islands ADM1 SHP",
    )

    # Solomon Islands - ADM0 (for outline)
    download_and_extract_zip(
        url="https://data.humdata.org/dataset/776dd627-a97a-4f86-9b0d-52ce64525120/resource/3d31ed08-f138-4a2e-9c64-6dfb12849676/download/slb_admbnda_adm0.zip",
        dest_folder=maila_dir / "slb_adm0",
        label="Solomon Islands ADM0 SHP",
    )

    # ── Typhoon Sinlaku: CNMI, Guam, FSM (geoBoundaries) ──
    print("\n=== Typhoon Sinlaku boundaries ===")
    sinlaku_dir = DATA_DIR / "sinlaku"

    # ISO 3166-1 alpha-3 codes
    territories = [
        ("MNP", "CNMI"),
        ("GUM", "Guam"),
        ("FSM", "Federated States of Micronesia"),
    ]
    for iso3, name in territories:
        print(f"\n  --- {name} ({iso3}) ---")
        for level in ["ADM0", "ADM1"]:
            download_geoboundaries_geojson(iso3, level, sinlaku_dir)

    print("\n=== All downloads complete ===")
    print(f"Data directory: {DATA_DIR}")


if __name__ == "__main__":
    main()
