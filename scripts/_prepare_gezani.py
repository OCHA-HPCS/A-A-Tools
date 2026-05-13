"""One-time helper: fetch GDACS RSMC track data for Gezani and create track CSV."""

import csv
import io
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    # Fetch RSMC track data
    url = "https://www.gdacs.org/contentdata/resources/TC/1001256/RSMC/47/all_inpData.txt"
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    resp = urllib.request.urlopen(req, timeout=30)
    text = resp.read().decode("utf-8")

    # Start date from GDACS: 2026-02-06 00:00:00 UTC
    start_dt = datetime(2026, 2, 6, 0, 0, 0, tzinfo=timezone.utc)

    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    rows = []
    for row in reader:
        hours = int(float(row["time"].strip()))
        dt = start_dt + timedelta(hours=hours)
        lat = float(row["lat"].strip())
        lon = float(row["long"].strip())
        wind_ms = float(row["vmax"].strip())
        wind_kmh = round(wind_ms * 3.6)
        wind_kt = round(wind_ms * 1.94384)

        if wind_kt >= 137:
            cat = "C5"
        elif wind_kt >= 113:
            cat = "C4"
        elif wind_kt >= 96:
            cat = "C3"
        elif wind_kt >= 83:
            cat = "C2"
        elif wind_kt >= 64:
            cat = "C1"
        elif wind_kt >= 34:
            cat = "TS"
        else:
            cat = "TD"

        r64 = [int(row.get(f"64{q}", "0").strip()) for q in ["ne", "se", "sw", "nw"]]
        r50 = [int(row.get(f"50{q}", "0").strip()) for q in ["ne", "se", "sw", "nw"]]
        r34 = [int(row.get(f"34{q}", "0").strip()) for q in ["ne", "se", "sw", "nw"]]

        rows.append({
            "datetime": dt.strftime("%Y-%m-%d %H:%MZ"),
            "lat": lat,
            "lon": lon,
            "wind_ms": wind_ms,
            "wind_kmh": wind_kmh,
            "wind_kt": wind_kt,
            "category": cat,
            "r64_ne": r64[0], "r64_se": r64[1], "r64_sw": r64[2], "r64_nw": r64[3],
            "r50_ne": r50[0], "r50_se": r50[1], "r50_sw": r50[2], "r50_nw": r50[3],
            "r34_ne": r34[0], "r34_se": r34[1], "r34_sw": r34[2], "r34_nw": r34[3],
        })

    out_dir = ROOT / "data" / "events" / "gezani-mdg" / "track"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "gezani_track.csv"
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} track points to {out_path}")
    date_range = f"{rows[0]['datetime']} to {rows[-1]['datetime']}"
    print(f"Date range: {date_range}")
    max_row = max(rows, key=lambda r: r["wind_kt"])
    print(f"Peak: {max_row['wind_kt']} kt ({max_row['category']}) at {max_row['datetime']}")


if __name__ == "__main__":
    main()
