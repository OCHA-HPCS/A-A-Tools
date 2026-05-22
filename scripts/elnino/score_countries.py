"""Score countries by composite El Niño vulnerability and risk.

Combines INFORM Risk, El Niño exposure, agricultural dependence, and
historical impact into a composite priority score for the ROAP report.

Usage:
    python scripts/elnino/score_countries.py                    # Score all
    python scripts/elnino/score_countries.py --region roap      # ROAP-21 only
    python scripts/elnino/score_countries.py --top 10           # Top 10

Weights (total = 1.0):
    INFORM Risk Index:      0.30
    El Niño Exposure:       0.35
    Agricultural Dependence: 0.20
    Historical Impact:       0.15

Outputs:
    output/elnino/asia-pacific/data/country_scores.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import DATA_DIR, OUTPUT_DIR, REGIONS

PROFILES_PATH = DATA_DIR / "asia-pacific" / "country_profiles.json"
OUTPUT_DATA_DIR = OUTPUT_DIR / "asia-pacific" / "data"

# Scoring weights
WEIGHTS = {
    "inform_risk": 0.30,
    "elnino_exposure": 0.35,
    "agricultural_dependence": 0.20,
    "historical_impact": 0.15,
}

# Drought risk → numeric score (0-10 scale)
DROUGHT_SCORES = {
    "very_high": 9.0,
    "high": 7.0,
    "moderate": 5.0,
    "low": 3.0,
    "very_low": 1.0,
}

# Flood risk → numeric score
FLOOD_SCORES = {
    "very_high": 9.0,
    "high": 7.0,
    "moderate": 5.0,
    "low": 3.0,
    "very_low": 1.0,
}

# Number of affected sectors → impact multiplier
SECTOR_WEIGHT = 1.5  # per sector above 1


def load_profiles() -> dict:
    """Load country profiles from JSON."""
    if not PROFILES_PATH.exists():
        print(f"ERROR: Country profiles not found at {PROFILES_PATH}")
        print("Run: python scripts/elnino/build_profiles.py")
        sys.exit(1)
    with open(PROFILES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("profiles", {})


def score_inform_risk(profile: dict) -> float:
    """Score based on INFORM Risk Index (0-10 scale, already normalized)."""
    inform = profile.get("inform_risk", {})
    risk = inform.get("risk", 0)
    # INFORM is already 0-10, use directly
    return float(risk) if risk else 0.0


def score_elnino_exposure(profile: dict) -> float:
    """Score based on El Niño exposure — drought/flood risk and geographic position.

    Combines:
    - Drought risk (primary El Niño impact in the region)
    - Flood risk (secondary, for some countries)
    - Geographic modifiers (Pacific Islands more exposed, landlocked less)
    """
    impacts = profile.get("elnino_impacts", {})
    drought = DROUGHT_SCORES.get(impacts.get("drought_risk", ""), 0)
    flood = FLOOD_SCORES.get(impacts.get("flood_risk", ""), 0)

    # El Niño primary signal is drought in maritime SEA/Pacific
    # Weight drought more heavily (0.7) vs flood (0.3)
    base_score = drought * 0.7 + flood * 0.3

    # Geographic modifiers
    subregion = profile.get("subregion", "")
    if "Polynesia" in subregion or "Micronesia" in subregion or "Melanesia" in subregion:
        # Pacific Islands: higher El Niño exposure (directly in ENSO region)
        base_score *= 1.15
    elif "South-Eastern Asia" in subregion:
        # Maritime SEA: high exposure (drought + forest fires + haze)
        base_score *= 1.10

    # Cap at 10
    return min(base_score, 10.0)


def score_agricultural_dependence(profile: dict) -> float:
    """Score based on agricultural dependence (0-10 scale).

    Higher agriculture % of GDP = more vulnerable to climate shocks.
    """
    agri_pct = profile.get("agriculture_pct_gdp")
    if agri_pct is None:
        # Fallback: estimate from known patterns
        inform = profile.get("inform_risk", {})
        vulnerability = inform.get("vulnerability", 5.0)
        return float(vulnerability)  # Use INFORM vulnerability as proxy

    # Scale: 0% = 0, 50%+ = 10
    # Most countries: 5-35% agriculture
    score = min(agri_pct / 5.0, 10.0)  # Linear scale: 50% → 10
    return score


def score_historical_impact(profile: dict) -> float:
    """Score based on historical El Niño impact record (0-10 scale).

    Considers:
    - Number of affected sectors
    - Severity indicators in notes
    """
    impacts = profile.get("elnino_impacts", {})
    sectors = impacts.get("sectors", [])
    notes = impacts.get("notes", "").lower()

    # Base: number of sectors × weight
    n_sectors = len(sectors)
    base = min(n_sectors * 2.0, 8.0)

    # Severity keywords boost
    severity_boost = 0.0
    severe_keywords = ["severe", "emergency", "crisis", "2.4m", "worst", "very_high"]
    moderate_keywords = ["significant", "widespread", "failure", "rationing"]

    for kw in severe_keywords:
        if kw in notes:
            severity_boost += 0.5
    for kw in moderate_keywords:
        if kw in notes:
            severity_boost += 0.3

    return min(base + severity_boost, 10.0)


def compute_composite_score(profile: dict) -> dict:
    """Compute composite vulnerability score for a country."""
    inform = score_inform_risk(profile)
    exposure = score_elnino_exposure(profile)
    agriculture = score_agricultural_dependence(profile)
    historical = score_historical_impact(profile)

    composite = (
        inform * WEIGHTS["inform_risk"]
        + exposure * WEIGHTS["elnino_exposure"]
        + agriculture * WEIGHTS["agricultural_dependence"]
        + historical * WEIGHTS["historical_impact"]
    )

    return {
        "composite_score": round(composite, 2),
        "components": {
            "inform_risk": round(inform, 2),
            "elnino_exposure": round(exposure, 2),
            "agricultural_dependence": round(agriculture, 2),
            "historical_impact": round(historical, 2),
        },
        "weights": WEIGHTS,
    }


def classify_priority(score: float) -> str:
    """Classify country priority level based on composite score."""
    if score >= 6.5:
        return "very_high"
    elif score >= 5.0:
        return "high"
    elif score >= 3.5:
        return "moderate"
    elif score >= 2.0:
        return "low"
    else:
        return "very_low"


def run_scoring(region: str = "asia-pacific") -> dict:
    """Run scoring for all countries in the specified region."""
    profiles = load_profiles()

    # Filter by region if needed
    if region != "asia-pacific":
        region_countries = REGIONS.get(region, {}).get("countries", {})
        profiles = {k: v for k, v in profiles.items() if k in region_countries}

    results = {}
    for iso3, profile in profiles.items():
        score_data = compute_composite_score(profile)
        priority = classify_priority(score_data["composite_score"])

        results[iso3] = {
            "iso3": iso3,
            "name": profile.get("common_name", profile.get("name", iso3)),
            "population": profile.get("population"),
            **score_data,
            "priority": priority,
        }

    # Sort by composite score descending
    ranked = sorted(results.values(), key=lambda x: x["composite_score"], reverse=True)
    for i, item in enumerate(ranked, 1):
        item["rank"] = i
        results[item["iso3"]]["rank"] = i

    return {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "region": region,
            "countries_scored": len(results),
            "methodology": {
                "weights": WEIGHTS,
                "scale": "0-10 (10 = highest risk/vulnerability)",
                "priority_thresholds": {
                    "very_high": "≥6.5",
                    "high": "≥5.0",
                    "moderate": "≥3.5",
                    "low": "≥2.0",
                    "very_low": "<2.0",
                },
            },
        },
        "scores": results,
        "ranked": ranked,
    }


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Score countries by El Niño vulnerability")
    parser.add_argument("--region", default="asia-pacific", help="Region to score (asia-pacific, roap, pacific)")
    parser.add_argument("--top", type=int, default=None, help="Show only top N countries")
    args = parser.parse_args()

    results = run_scoring(region=args.region)
    ranked = results["ranked"]

    # Save output
    OUTPUT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DATA_DIR / "country_scores.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # Print ranked table
    display = ranked[:args.top] if args.top else ranked

    print(f"\n{'='*90}")
    print(f"EL NIÑO VULNERABILITY SCORING — {args.region.upper()}")
    print(f"Countries: {len(ranked)} | Weights: INFORM={WEIGHTS['inform_risk']}, "
          f"Exposure={WEIGHTS['elnino_exposure']}, Agri={WEIGHTS['agricultural_dependence']}, "
          f"Historical={WEIGHTS['historical_impact']}")
    print(f"{'='*90}")
    print(f"\n{'Rank':<5} {'Country':<25} {'Score':<7} {'Priority':<10} "
          f"{'INFORM':<8} {'Exposure':<9} {'Agri':<6} {'Histor':<7}")
    print("-" * 90)

    for item in display:
        c = item["components"]
        print(f"{item['rank']:<5} {item['name']:<25} {item['composite_score']:<7.2f} "
              f"{item['priority']:<10} {c['inform_risk']:<8.1f} "
              f"{c['elnino_exposure']:<9.1f} {c['agricultural_dependence']:<6.1f} "
              f"{c['historical_impact']:<7.1f}")

    # Summary by priority
    priority_counts = {}
    for item in ranked:
        p = item["priority"]
        priority_counts[p] = priority_counts.get(p, 0) + 1

    print(f"\n  Priority Distribution:")
    for level in ["very_high", "high", "moderate", "low", "very_low"]:
        count = priority_counts.get(level, 0)
        if count:
            names = [i["name"] for i in ranked if i["priority"] == level]
            print(f"    {level:<10}: {count} — {', '.join(names[:5])}{'...' if len(names) > 5 else ''}")

    print(f"\n  Output: {output_file}")
    print(f"{'='*90}\n")


if __name__ == "__main__":
    main()
