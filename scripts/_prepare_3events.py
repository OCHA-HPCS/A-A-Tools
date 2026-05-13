"""One-time helper: fetch GDACS RSMC/JTWC track data for 3 new TC events.

Downloads track CSVs and COD-AB boundaries for:
1. MELISSA-25 — Jamaica/Haiti (NA basin), GDACS 1001230
2. FUNG-WONG-25 — Philippines (WP basin), GDACS 1001234
3. KALMAEGI-25 — Vietnam/Cambodia (WP basin), GDACS 1001233
"""
import csv
import io
import json
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

EVENTS = [
    {
        "slug": "melissa-jam",
        "gdacs_id": 1001230,
        "episode_id": 41,
        "source": "NOAA",
        "storm_name": "MELISSA",
        "iso3_list": ["JAM", "HTI"],
        "primary_iso3": "JAM",
        "hdx_boundary_url": None,  # We'll use natural earth or download separately
    },
    {
        "slug": "fungwong-phl",
        "gdacs_id": 1001234,
        "episode_id": 38,
        "source": "JTWC",
        "storm_name": "FUNG-WONG",
        "iso3_list": ["PHL"],
        "primary_iso3": "PHL",
        "hdx_boundary_url": None,
    },
    {
        "slug": "kalmaegi-vnm",
        "gdacs_id": 1001233,
        "episode_id": 22,
        "source": "JTWC",
        "storm_name": "KALMAEGI",
        "iso3_list": ["VNM", "KHM"],
        "primary_iso3": "VNM",
        "hdx_boundary_url": None,
    },
]

# HDX COD-AB boundary URLs (shapefiles)
HDX_BOUNDARIES = {
    "JAM": {
        "url": "https://data.humdata.org/dataset/4d671deb-0e53-405b-a3c7-82b3591ddc56/resource/7c56c2d8-62ef-46c5-9cb7-3b87a1e9802b/download/jam_adm_nsdmd_20240313_shp.zip",
        "adm2_pattern": "jam_admbnda_adm2",
        "adm1_pattern": "jam_admbnda_adm1",
        "adm0_pattern": "jam_admbnda_adm0",
    },
    "PHL": {
        "url": "https://data.humdata.org/dataset/caf116df-f984-4deb-85ca-41b349d3e638/resource/12457689-6a86-4474-8032-5ca9bf54c4e6/download/phl_adm_psa_namria_20231106_shp.zip",
        "adm2_pattern": "phl_admbnda_adm2",
        "adm1_pattern": "phl_admbnda_adm1",
        "adm0_pattern": "phl_admbnda_adm0",
    },
    "VNM": {
        "url": "https://data.humdata.org/dataset/a5e0d6a0-9329-4b09-8f39-85a8d3e82c7f/resource/9d95b1cb-4f6e-4cf0-ba6c-18e5e77a7686/download/vnm_adm_gov_ocha_20250117_shp.zip",
        "adm2_pattern": "vnm_admbnda_adm2",
        "adm1_pattern": "vnm_admbnda_adm1",
        "adm0_pattern": "vnm_admbnda_adm0",
    },
}


def fetch_track(event: dict) -> Path | None:
    """Fetch GDACS track data and write CSV."""
    gdacs_id = event["gdacs_id"]
    episode_id = event["episode_id"]
    source = event["source"]
    slug = event["slug"]

    track_dir = ROOT / "data" / "events" / slug / "track"
    track_dir.mkdir(parents=True, exist_ok=True)
    track_csv = track_dir / f"{slug.replace('-', '_')}_track.csv"

    if track_csv.exists():
        print(f"  Track already exists: {track_csv}")
        return track_csv

    # Try JTWC first, then RSMC
    for src in ([source] if source != "NOAA" else ["NOAA"]):
        url = f"https://www.gdacs.org/contentdata/resources/TC/{gdacs_id}/{src}/{episode_id}/all_inpData.txt"
        print(f"  Trying: {url}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                text = resp.read().decode("utf-8", errors="replace")

            if len(text) < 50:
                print(f"    Empty response from {src}")
                continue

            # Parse the GDACS track format
            rows = _parse_gdacs_track(text)
            if not rows:
                print(f"    No valid track rows from {src}")
                continue

            # Write CSV
            fieldnames = ["datetime", "lat", "lon", "wind_kt", "pressure_mb",
                          "r34_ne", "r34_se", "r34_sw", "r34_nw",
                          "r50_ne", "r50_se", "r50_sw", "r50_nw",
                          "r64_ne", "r64_se", "r64_sw", "r64_nw"]
            with open(track_csv, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
                w.writerows(rows)

            print(f"  ✓ Track: {len(rows)} points -> {track_csv}")
            return track_csv

        except Exception as e:
            print(f"    Failed from {src}: {e}")

    # If GDACS track not available, try alternate source path
    for alt_src in ["RSMC", "JTWC", "NOAA"]:
        if alt_src == source:
            continue
        url = f"https://www.gdacs.org/contentdata/resources/TC/{gdacs_id}/{alt_src}/{episode_id}/all_inpData.txt"
        print(f"  Trying alternate: {url}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                text = resp.read().decode("utf-8", errors="replace")

            if len(text) < 50:
                continue

            rows = _parse_gdacs_track(text)
            if not rows:
                continue

            fieldnames = ["datetime", "lat", "lon", "wind_kt", "pressure_mb",
                          "r34_ne", "r34_se", "r34_sw", "r34_nw",
                          "r50_ne", "r50_se", "r50_sw", "r50_nw",
                          "r64_ne", "r64_se", "r64_sw", "r64_nw"]
            with open(track_csv, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
                w.writerows(rows)

            print(f"  ✓ Track ({alt_src}): {len(rows)} points -> {track_csv}")
            return track_csv

        except Exception as e:
            continue

    print(f"  ✗ No track data found for {slug}")
    return None


def _parse_gdacs_track(text: str) -> list[dict]:
    """Parse GDACS inpData.txt format into track rows."""
    rows = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue

        parts = line.split()
        if len(parts) < 4:
            continue

        try:
            # Format: YYYYMMDD HH lat lon vmax [pressure] [r34 radii...] [r50 radii...] [r64 radii...]
            # Or: YYYYMMDDTHH:MM:SSZ lat lon vmax ...
            date_str = parts[0]
            time_str = parts[1] if len(parts[1]) <= 4 and parts[1].isdigit() else "0000"

            if "T" in date_str:
                # ISO format
                dt = date_str
                lat = float(parts[1])
                lon = float(parts[2])
                wind = float(parts[3])
                pressure = float(parts[4]) if len(parts) > 4 else 0
                radii_start = 5
            elif len(date_str) == 8 and date_str.isdigit():
                dt = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}T{time_str[:2]}:{time_str[2:4] if len(time_str) >= 4 else '00'}:00Z"
                lat = float(parts[2])
                lon = float(parts[3])
                wind = float(parts[4]) if len(parts) > 4 else 0
                pressure = float(parts[5]) if len(parts) > 5 else 0
                radii_start = 6
            else:
                continue

            # Validate coordinates
            if abs(lat) > 90 or abs(lon) > 360:
                continue

            # Wind radii
            radii = [0] * 12
            remaining = parts[radii_start:]
            for i, val in enumerate(remaining[:12]):
                try:
                    radii[i] = int(float(val))
                except (ValueError, TypeError):
                    radii[i] = 0

            rows.append({
                "datetime": dt,
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "wind_kt": int(wind),
                "pressure_mb": int(pressure) if pressure > 0 else "",
                "r34_ne": radii[0], "r34_se": radii[1], "r34_sw": radii[2], "r34_nw": radii[3],
                "r50_ne": radii[4], "r50_se": radii[5], "r50_sw": radii[6], "r50_nw": radii[7],
                "r64_ne": radii[8], "r64_se": radii[9], "r64_sw": radii[10], "r64_nw": radii[11],
            })
        except (ValueError, IndexError):
            continue

    return rows


def fetch_boundaries(iso3: str) -> Path | None:
    """Download COD-AB boundaries from HDX."""
    if iso3 not in HDX_BOUNDARIES:
        print(f"  No HDX boundary URL configured for {iso3}")
        return None

    info = HDX_BOUNDARIES[iso3]
    dest_dir = ROOT / "data" / "boundaries" / iso3.lower()

    # Check if already downloaded
    if dest_dir.exists() and any(dest_dir.glob("*.shp")):
        print(f"  Boundaries already exist: {dest_dir}")
        return dest_dir

    dest_dir.mkdir(parents=True, exist_ok=True)
    url = info["url"]
    print(f"  Downloading {iso3} boundaries from HDX...")

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()

        zip_path = dest_dir / "download.zip"
        zip_path.write_bytes(data)

        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(dest_dir)

        zip_path.unlink()
        shp_files = list(dest_dir.rglob("*.shp"))
        print(f"  ✓ {iso3} boundaries: {len(shp_files)} shapefiles in {dest_dir}")
        return dest_dir

    except Exception as e:
        print(f"  ✗ {iso3} boundary download failed: {e}")
        return None


def find_shapefile(base_dir: Path, pattern: str) -> str | None:
    """Find a shapefile matching pattern in directory tree."""
    for shp in base_dir.rglob("*.shp"):
        if pattern in shp.stem:
            return str(shp)
    return None


def main():
    print("=" * 60)
    print("  PREPARING 3 NEW TC EVENTS")
    print("=" * 60)

    for event in EVENTS:
        slug = event["slug"]
        print(f"\n--- {event['storm_name']} ({slug}) ---")

        # 1. Fetch track
        track = fetch_track(event)

        # 2. Fetch boundaries for each country
        for iso3 in event["iso3_list"]:
            fetch_boundaries(iso3)

    # Summary
    print(f"\n{'=' * 60}")
    print("  SUMMARY")
    print(f"{'=' * 60}")
    for event in EVENTS:
        slug = event["slug"]
        track_dir = ROOT / "data" / "events" / slug / "track"
        has_track = any(track_dir.glob("*.csv")) if track_dir.exists() else False

        primary = event["primary_iso3"].lower()
        bnd_dir = ROOT / "data" / "boundaries" / primary
        has_bnd = any(bnd_dir.rglob("*.shp")) if bnd_dir.exists() else False

        status = "✓" if (has_track and has_bnd) else "✗"
        print(f"  {status} {slug}: track={'✓' if has_track else '✗'} boundaries={'✓' if has_bnd else '✗'}")


if __name__ == "__main__":
    main()
