"""Analyze ENSO climate data — determine current state, trends, and forecast.

Parses ONI, SOI, and IRI forecast data to produce structured ENSO analysis.

Usage:
    python scripts/elnino/analyze_enso.py                  # Full analysis
    python scripts/elnino/analyze_enso.py --summary        # Print summary only

Outputs:
    output/elnino/asia-pacific/data/enso_analysis.json
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import DATA_DIR, OUTPUT_DIR

CLIMATE_DIR = DATA_DIR / "global" / "climate_data"
OUTPUT_DATA_DIR = OUTPUT_DIR / "asia-pacific" / "data"

# ENSO thresholds (standard CPC/IRI definitions)
ELNINO_THRESHOLD = 0.5
LANINA_THRESHOLD = -0.5
STRONG_ELNINO = 1.5
VERY_STRONG_ELNINO = 2.0
STRONG_LANINA = -1.5

# Season labels → month mapping (3-month running mean center month)
SEASON_MONTHS = {
    "DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
    "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12,
}


def parse_oni(filepath: Path) -> list[dict]:
    """Parse ONI text file → list of {year, season, month, total_sst, anomaly}."""
    records = []
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("SEAS") or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 4:
                continue
            try:
                season = parts[0]
                year = int(parts[1])
                total_sst = float(parts[2])
                anomaly = float(parts[3])
                month = SEASON_MONTHS.get(season, 0)
                records.append({
                    "year": year,
                    "season": season,
                    "month": month,
                    "total_sst": total_sst,
                    "anomaly": anomaly,
                })
            except (ValueError, IndexError):
                continue
    return records


def parse_soi(filepath: Path) -> list[dict]:
    """Parse SOI text file → list of {year, month, value}."""
    records = []
    with open(filepath, "r") as f:
        lines = f.readlines()

    # Find data lines (start with a 4-digit year)
    for line in lines:
        line = line.strip()
        parts = line.split()
        if len(parts) < 13:
            continue
        try:
            year = int(parts[0])
            if year < 1950 or year > 2100:
                continue
            for month_idx, val_str in enumerate(parts[1:13], start=1):
                val = float(val_str)
                if val < -900:  # -999.9 = missing
                    continue
                records.append({"year": year, "month": month_idx, "value": val})
        except (ValueError, IndexError):
            continue
    return records


def parse_iri_forecast(filepath: Path) -> dict:
    """Parse IRI ENSO forecast HTML for probabilities."""
    if not filepath.exists():
        return {"available": False}

    text = filepath.read_text(encoding="utf-8", errors="ignore")

    # Extract forecast probabilities from HTML content
    # IRI format: tables with El Niño / Neutral / La Niña probabilities by season
    forecast = {"available": True, "seasons": [], "raw_text_excerpt": ""}

    # Try to extract text content for LLM processing later
    # Remove HTML tags for basic text
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()

    # Look for probability patterns (e.g., "70%" or "0.70")
    prob_pattern = re.compile(r"(\d{1,3})%")
    probs = prob_pattern.findall(clean)

    # Extract a useful excerpt (first 2000 chars of clean text)
    forecast["raw_text_excerpt"] = clean[:2000]
    forecast["probabilities_found"] = [int(p) for p in probs[:20]]

    return forecast


def determine_enso_state(oni_records: list[dict]) -> dict:
    """Determine current ENSO state from latest ONI values."""
    if not oni_records:
        return {"state": "unknown", "confidence": "low"}

    # Get latest 5 records (5 overlapping 3-month seasons = ~5 months)
    latest = oni_records[-5:]
    current = oni_records[-1]
    prev = oni_records[-2] if len(oni_records) > 1 else current

    anomaly = current["anomaly"]
    trend = anomaly - prev["anomaly"]

    # CPC definition: El Niño = ONI ≥ +0.5 for 5 consecutive overlapping seasons
    consecutive_above = 0
    consecutive_below = 0
    for r in reversed(oni_records[-5:]):
        if r["anomaly"] >= ELNINO_THRESHOLD:
            consecutive_above += 1
        else:
            break
    for r in reversed(oni_records[-5:]):
        if r["anomaly"] <= LANINA_THRESHOLD:
            consecutive_below += 1
        else:
            break

    # Determine state
    if consecutive_above >= 5:
        state = "el_nino"
        if anomaly >= VERY_STRONG_ELNINO:
            strength = "very_strong"
        elif anomaly >= STRONG_ELNINO:
            strength = "strong"
        elif anomaly >= 1.0:
            strength = "moderate"
        else:
            strength = "weak"
    elif consecutive_below >= 5:
        state = "la_nina"
        if anomaly <= STRONG_LANINA:
            strength = "strong"
        elif anomaly <= -1.0:
            strength = "moderate"
        else:
            strength = "weak"
    elif anomaly >= ELNINO_THRESHOLD:
        state = "el_nino_emerging"
        strength = "emerging"
    elif anomaly <= LANINA_THRESHOLD:
        state = "la_nina_emerging"
        strength = "emerging"
    else:
        state = "neutral"
        strength = "neutral"

    # Trend analysis
    if trend > 0.15:
        trend_label = "warming"
    elif trend < -0.15:
        trend_label = "cooling"
    else:
        trend_label = "stable"

    return {
        "state": state,
        "strength": strength,
        "current_oni": anomaly,
        "current_sst": current["total_sst"],
        "current_season": current["season"],
        "current_year": current["year"],
        "trend": trend_label,
        "trend_value": round(trend, 3),
        "consecutive_above_threshold": consecutive_above,
        "consecutive_below_threshold": consecutive_below,
        "last_5_seasons": [
            {"season": r["season"], "year": r["year"], "anomaly": r["anomaly"]}
            for r in latest
        ],
    }


def build_oni_timeline(oni_records: list[dict], years_back: int = 5) -> list[dict]:
    """Build timeline data for charting (last N years)."""
    cutoff_year = datetime.now().year - years_back
    return [
        {
            "year": r["year"],
            "season": r["season"],
            "month": r["month"],
            "anomaly": r["anomaly"],
            "label": f"{r['season']} {r['year']}",
        }
        for r in oni_records
        if r["year"] >= cutoff_year
    ]


def find_historical_events(oni_records: list[dict]) -> list[dict]:
    """Identify historical El Niño/La Niña events from ONI record."""
    events = []
    current_event = None

    for i, r in enumerate(oni_records):
        anomaly = r["anomaly"]

        if anomaly >= ELNINO_THRESHOLD:
            if current_event is None or current_event["type"] != "el_nino":
                if current_event:
                    events.append(current_event)
                current_event = {
                    "type": "el_nino",
                    "start_year": r["year"],
                    "start_season": r["season"],
                    "peak_anomaly": anomaly,
                    "peak_year": r["year"],
                    "peak_season": r["season"],
                    "duration_seasons": 1,
                }
            else:
                current_event["duration_seasons"] += 1
                if anomaly > current_event["peak_anomaly"]:
                    current_event["peak_anomaly"] = anomaly
                    current_event["peak_year"] = r["year"]
                    current_event["peak_season"] = r["season"]
        elif anomaly <= LANINA_THRESHOLD:
            if current_event is None or current_event["type"] != "la_nina":
                if current_event:
                    events.append(current_event)
                current_event = {
                    "type": "la_nina",
                    "start_year": r["year"],
                    "start_season": r["season"],
                    "peak_anomaly": anomaly,
                    "peak_year": r["year"],
                    "peak_season": r["season"],
                    "duration_seasons": 1,
                }
            else:
                current_event["duration_seasons"] += 1
                if anomaly < current_event["peak_anomaly"]:
                    current_event["peak_anomaly"] = anomaly
                    current_event["peak_year"] = r["year"]
                    current_event["peak_season"] = r["season"]
        else:
            if current_event:
                events.append(current_event)
                current_event = None

    if current_event:
        events.append(current_event)

    # Classify strength
    for event in events:
        peak = abs(event["peak_anomaly"])
        if peak >= 2.0:
            event["strength"] = "very_strong"
        elif peak >= 1.5:
            event["strength"] = "strong"
        elif peak >= 1.0:
            event["strength"] = "moderate"
        else:
            event["strength"] = "weak"

    # Only keep significant events (duration >= 5 seasons)
    return [e for e in events if e["duration_seasons"] >= 5]


def analyze_soi_state(soi_records: list[dict]) -> dict:
    """Analyze current SOI state (cross-reference with ONI)."""
    if not soi_records:
        return {"available": False}

    latest = [r for r in soi_records if r["year"] >= 2025]
    if not latest:
        latest = soi_records[-6:]

    current = latest[-1]
    avg_recent = sum(r["value"] for r in latest) / len(latest)

    # SOI: sustained negative = El Niño, sustained positive = La Niña
    if avg_recent < -7:
        soi_state = "el_nino_signal"
    elif avg_recent > 7:
        soi_state = "la_nina_signal"
    else:
        soi_state = "neutral"

    return {
        "available": True,
        "current_value": current["value"],
        "current_year": current["year"],
        "current_month": current["month"],
        "recent_average": round(avg_recent, 2),
        "state": soi_state,
        "recent_values": [
            {"year": r["year"], "month": r["month"], "value": r["value"]}
            for r in latest
        ],
    }


def run_analysis() -> dict:
    """Run full ENSO analysis and return structured results."""
    results = {
        "generated_at": datetime.now().isoformat(),
        "data_sources": {
            "oni": str(CLIMATE_DIR / "oni.txt"),
            "soi": str(CLIMATE_DIR / "soi.txt"),
            "iri_forecast": str(CLIMATE_DIR / "iri_enso_forecast.html"),
        },
    }

    # Parse ONI
    oni_file = CLIMATE_DIR / "oni.txt"
    if oni_file.exists():
        oni_records = parse_oni(oni_file)
        results["oni"] = {
            "total_records": len(oni_records),
            "first_year": oni_records[0]["year"] if oni_records else None,
            "last_year": oni_records[-1]["year"] if oni_records else None,
        }
        results["current_state"] = determine_enso_state(oni_records)
        results["timeline"] = build_oni_timeline(oni_records, years_back=5)
        results["historical_events"] = find_historical_events(oni_records)
    else:
        results["oni"] = {"error": "ONI file not found"}
        results["current_state"] = {"state": "unknown"}

    # Parse SOI
    soi_file = CLIMATE_DIR / "soi.txt"
    if soi_file.exists():
        soi_records = parse_soi(soi_file)
        results["soi"] = analyze_soi_state(soi_records)
    else:
        results["soi"] = {"available": False, "error": "SOI file not found"}

    # Parse IRI forecast
    iri_file = CLIMATE_DIR / "iri_enso_forecast.html"
    results["iri_forecast"] = parse_iri_forecast(iri_file)

    # Summary text
    state = results.get("current_state", {})
    state_name = state.get("state", "unknown").replace("_", " ").title()
    oni_val = state.get("current_oni", "N/A")
    season = state.get("current_season", "N/A")
    year = state.get("current_year", "N/A")
    trend = state.get("trend", "unknown")

    results["summary"] = {
        "headline": f"ENSO State: {state_name} (ONI: {oni_val:+.2f}, {season} {year})" if isinstance(oni_val, float) else f"ENSO State: {state_name}",
        "description": _build_description(state),
        "trend": trend,
        "implications": _build_implications(state),
    }

    return results


def _build_description(state: dict) -> str:
    """Build human-readable description of current ENSO state."""
    s = state.get("state", "unknown")
    oni = state.get("current_oni", 0)
    trend = state.get("trend", "stable")

    if s == "el_nino":
        strength = state.get("strength", "")
        return (
            f"El Niño conditions are present with {strength} intensity "
            f"(ONI: {oni:+.2f}°C). Trend is {trend}."
        )
    elif s == "el_nino_emerging":
        return (
            f"El Niño conditions are emerging with ONI at {oni:+.2f}°C, "
            f"approaching the +0.5°C threshold. Trend is {trend}."
        )
    elif s == "la_nina":
        strength = state.get("strength", "")
        return (
            f"La Niña conditions are present with {strength} intensity "
            f"(ONI: {oni:+.2f}°C). Trend is {trend}."
        )
    elif s == "la_nina_emerging":
        return (
            f"La Niña conditions are emerging with ONI at {oni:+.2f}°C. "
            f"Trend is {trend}."
        )
    else:
        return (
            f"ENSO-neutral conditions prevail (ONI: {oni:+.2f}°C). "
            f"Trend is {trend}."
        )


def _build_implications(state: dict) -> list[str]:
    """Build list of humanitarian implications based on ENSO state."""
    s = state.get("state", "unknown")
    implications = []

    if "el_nino" in s:
        implications = [
            "Increased drought risk in maritime Southeast Asia, Pacific Islands, and South Asia",
            "Below-normal rainfall expected in Indonesia, Philippines, Papua New Guinea",
            "Elevated food insecurity risk due to crop failures and water scarcity",
            "Increased tropical cyclone activity in the central/eastern Pacific",
            "Coral bleaching risk elevated across Indo-Pacific",
            "Potential displacement from drought-driven food insecurity",
        ]
    elif "la_nina" in s:
        implications = [
            "Above-normal rainfall in maritime Southeast Asia and northern Australia",
            "Increased flood risk in Bangladesh, Myanmar, Philippines, Indonesia",
            "Enhanced monsoon activity across South and Southeast Asia",
            "Higher tropical cyclone frequency in western Pacific",
            "Potential landslide and flash flood hazards",
            "Disruption to agricultural cycles from excess rainfall",
        ]
    else:
        implications = [
            "Near-normal climate conditions expected across the region",
            "Standard seasonal monitoring recommended",
            "Watch for emerging ENSO signals in coming months",
        ]

    return implications


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Analyze ENSO climate data")
    parser.add_argument("--summary", action="store_true", help="Print summary only")
    args = parser.parse_args()

    results = run_analysis()

    # Save output
    OUTPUT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DATA_DIR / "enso_analysis.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)

    # Print summary
    summary = results.get("summary", {})
    state = results.get("current_state", {})

    print(f"\n{'='*60}")
    print("ENSO ANALYSIS")
    print(f"{'='*60}")
    print(f"\n  {summary.get('headline', 'Unknown')}")
    print(f"\n  {summary.get('description', '')}")
    print(f"\n  Trend: {state.get('trend', 'N/A')} ({state.get('trend_value', 0):+.3f}/season)")
    print(f"\n  Last 5 seasons:")
    for s in state.get("last_5_seasons", []):
        bar = "+" * int(abs(s["anomaly"]) * 10) if s["anomaly"] > 0 else "-" * int(abs(s["anomaly"]) * 10)
        print(f"    {s['season']} {s['year']}: {s['anomaly']:+.2f}  {'█' * max(1, int(abs(s['anomaly']) * 5))}")

    if not args.summary:
        # SOI cross-reference
        soi = results.get("soi", {})
        if soi.get("available"):
            print(f"\n  SOI: {soi.get('state', 'N/A')} (recent avg: {soi.get('recent_average', 'N/A')})")

        # Historical context
        historical = results.get("historical_events", [])
        recent_events = [e for e in historical if e.get("start_year", 0) >= 2000]
        if recent_events:
            print(f"\n  Recent ENSO events (since 2000):")
            for e in recent_events[-8:]:
                print(f"    {e['type'].replace('_', ' ').title()} "
                      f"{e['start_year']}: peak {e['peak_anomaly']:+.2f}, "
                      f"{e['duration_seasons']} seasons ({e['strength']})")

        # Implications
        print(f"\n  Humanitarian Implications:")
        for imp in summary.get("implications", []):
            print(f"    • {imp}")

    print(f"\n  Output: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
