"""Build TC Maila track CSV from JTWC raw data (GDACS Event 1001268)."""

import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TRACK_DIR = BASE / "data" / "events" / "maila-slb" / "track"
RAW_FILE = TRACK_DIR / "jtwc_raw.txt"
OUT_CSV = TRACK_DIR / "maila_track.csv"


def wind_kt_to_category(kt):
    """Convert 1-minute max sustained wind (knots) to Saffir-Simpson category."""
    if kt >= 137:
        return "C5"
    elif kt >= 113:
        return "C4"
    elif kt >= 96:
        return "C3"
    elif kt >= 83:
        return "C2"
    elif kt >= 64:
        return "C1"
    elif kt >= 34:
        return "TS"
    else:
        return "TD"


def main():
    df = pd.read_csv(RAW_FILE, sep="\t")
    print(f"  Loaded {len(df)} track points from JTWC raw data")

    # GDACS Event 1001268 / Episode 19
    # TC Maila formed 2026-04-04 00Z, South Pacific basin
    # vmax in GDACS JTWC format is m/s
    # Peak: 64.3 m/s = 231 km/h = 125 kt = Category 4
    start = datetime(2026, 4, 4, 0, 0)

    df["datetime"] = [
        (start + timedelta(hours=int(h))).strftime("%Y-%m-%d %H:%MZ")
        for h in df["time"]
    ]
    df["lat"] = df["lat"]
    df["lon"] = df["long"]
    df["wind_ms"] = df["vmax"].round(1)
    df["wind_kmh"] = (df["vmax"] * 3.6).round(0).astype(int)
    df["wind_kt"] = (df["vmax"] * 1.94384).round(0).astype(int)
    df["category"] = df["wind_kt"].apply(wind_kt_to_category)

    # Wind radii (nautical miles) — already in the data
    df["r64_ne"] = df["64ne"]
    df["r64_se"] = df["64se"]
    df["r64_sw"] = df["64sw"]
    df["r64_nw"] = df["64nw"]
    df["r50_ne"] = df["50ne"]
    df["r50_se"] = df["50se"]
    df["r50_sw"] = df["50sw"]
    df["r50_nw"] = df["50nw"]
    df["r34_ne"] = df["34ne"]
    df["r34_se"] = df["34se"]
    df["r34_sw"] = df["34sw"]
    df["r34_nw"] = df["34nw"]

    out = df[[
        "datetime", "lat", "lon", "wind_ms", "wind_kmh", "wind_kt", "category",
        "r64_ne", "r64_se", "r64_sw", "r64_nw",
        "r50_ne", "r50_se", "r50_sw", "r50_nw",
        "r34_ne", "r34_se", "r34_sw", "r34_nw",
    ]]

    out.to_csv(OUT_CSV, index=False)
    print(f"  Saved: {OUT_CSV}")
    print(f"  Period: {out['datetime'].iloc[0]} -> {out['datetime'].iloc[-1]}")
    print(f"  Peak: {out['wind_kmh'].max()} km/h ({out['wind_kt'].max()} kt) = "
          f"{out['category'][out['wind_kt'].idxmax()]}")
    print(f"  Track points: {len(out)}")
    print(f"  Lat range: {out['lat'].min()} to {out['lat'].max()}")
    print(f"  Lon range: {out['lon'].min()} to {out['lon'].max()}")


if __name__ == "__main__":
    main()
