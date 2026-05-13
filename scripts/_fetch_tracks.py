"""Fetch GDACS track data for 3 new TC events.

Track format: tab-separated, columns = time lat long vmax 64ne 64se 64sw 64nw 50ne 50se 50sw 50nw 34ne 34se 34sw 34nw notes
Episode ID = 1 for all.
- MELISSA: NOAA source
- FUNG-WONG: JTWC source
- KALMAEGI: JTWC source
"""
import csv
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EVENTS = [
    {
        "slug": "melissa-jam",
        "gdacs_id": 1001230,
        "episode_id": 1,
        "source": "NOAA",
        "event_date": "2025-10-21",
    },
    {
        "slug": "fungwong-phl",
        "gdacs_id": 1001234,
        "episode_id": 1,
        "source": "JTWC",
        "event_date": "2025-11-04",
    },
    {
        "slug": "kalmaegi-vnm",
        "gdacs_id": 1001233,
        "episode_id": 1,
        "source": "JTWC",
        "event_date": "2025-11-01",
    },
]


def parse_gdacs_track(text: str, event_date: str) -> list[dict]:
    """Parse GDACS tab-separated track format.
    
    Columns: time lat long vmax 64ne 64se 64sw 64nw 50ne 50se 50sw 50nw 34ne 34se 34sw 34nw notes
    'time' is hours from start (0, 9, 12, 21, 24, ...)
    """
    rows = []
    lines = text.strip().split("\n")
    
    # Skip header line
    start = 0
    for i, line in enumerate(lines):
        if line.strip().startswith("time"):
            start = i + 1
            break
    
    base_dt = datetime.strptime(event_date, "%Y-%m-%d")
    
    for line in lines[start:]:
        line = line.strip()
        if not line:
            continue
        
        parts = line.split("\t")
        if len(parts) < 4:
            parts = line.split()
        if len(parts) < 4:
            continue
        
        try:
            hours = float(parts[0])
            lat = float(parts[1])
            lon = float(parts[2])
            vmax_ms = float(parts[3])  # m/s
            
            # Convert m/s to knots
            wind_kt = int(vmax_ms / 0.5144)
            
            dt = base_dt + timedelta(hours=hours)
            dt_str = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            
            # Wind radii (in nautical miles)
            def safe_int(idx):
                try:
                    return int(float(parts[idx])) if idx < len(parts) and parts[idx] else 0
                except (ValueError, IndexError):
                    return 0
            
            rows.append({
                "datetime": dt_str,
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "wind_kt": wind_kt,
                "pressure_mb": "",
                "r34_ne": safe_int(12), "r34_se": safe_int(13), "r34_sw": safe_int(14), "r34_nw": safe_int(15),
                "r50_ne": safe_int(8), "r50_se": safe_int(9), "r50_sw": safe_int(10), "r50_nw": safe_int(11),
                "r64_ne": safe_int(4), "r64_se": safe_int(5), "r64_sw": safe_int(6), "r64_nw": safe_int(7),
            })
        except (ValueError, IndexError):
            continue
    
    return rows


def fetch_and_save_track(event: dict) -> Path | None:
    slug = event["slug"]
    gdacs_id = event["gdacs_id"]
    episode_id = event["episode_id"]
    source = event["source"]
    
    track_dir = ROOT / "data" / "events" / slug / "track"
    track_dir.mkdir(parents=True, exist_ok=True)
    track_csv = track_dir / f"{slug.replace('-', '_')}_track.csv"
    
    if track_csv.exists():
        print(f"  Track already exists: {track_csv}")
        return track_csv
    
    url = f"https://www.gdacs.org/contentdata/resources/TC/{gdacs_id}/{source}/{episode_id}/all_inpData.txt"
    print(f"  Fetching: {url}")
    
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        
        # Skip HTML responses
        if "<html" in text.lower():
            print(f"  ✗ Got HTML instead of track data")
            return None
        
        rows = parse_gdacs_track(text, event["event_date"])
        if not rows:
            print(f"  ✗ No valid track rows parsed")
            return None
        
        fieldnames = ["datetime", "lat", "lon", "wind_kt", "pressure_mb",
                      "r34_ne", "r34_se", "r34_sw", "r34_nw",
                      "r50_ne", "r50_se", "r50_sw", "r50_nw",
                      "r64_ne", "r64_se", "r64_sw", "r64_nw"]
        
        with open(track_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)
        
        # Summary
        max_wind = max(r["wind_kt"] for r in rows)
        print(f"  ✓ {len(rows)} track points, max wind={max_wind}kt -> {track_csv}")
        return track_csv
        
    except Exception as e:
        print(f"  ✗ Failed: {e}")
        return None


def main():
    print("=" * 60)
    print("  FETCHING TRACK DATA FOR 3 NEW TC EVENTS")
    print("=" * 60)
    
    for event in EVENTS:
        print(f"\n--- {event['slug']} ---")
        fetch_and_save_track(event)
    
    print(f"\n{'=' * 60}")
    print("  DONE")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
