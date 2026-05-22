"""Build country profiles for El Niño Asia-Pacific analysis.

Usage:
    python scripts/elnino/build_profiles.py                    # Build all country profiles
    python scripts/elnino/build_profiles.py --country FJI      # Build one country
    python scripts/elnino/build_profiles.py --summary          # Print summary table

Data sources:
    - restcountries.com — population, area, region, capital, coordinates
    - World Bank API — GDP per capita, agriculture % of GDP
    - INFORM Risk (embedded) — risk index, hazard, vulnerability, coping capacity
    - Historical El Niño impact (embedded) — known impacts per country

Outputs:
    data/events/elnino/asia-pacific/country_profiles.json
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import REGIONS, DATA_DIR

PROFILES_DIR = DATA_DIR / "asia-pacific"
HEADERS = {"User-Agent": "A-A-Tools/1.0 (OCHA Humanitarian Analysis)"}

# ---------------------------------------------------------------------------
# INFORM Risk Index 2024 scores (from published INFORM Report)
# Source: https://drmkc.jrc.ec.europa.eu/inform-index/
# Format: {ISO3: {risk, hazard, vulnerability, lack_of_coping}}
# Scale: 0-10 (10 = highest risk)
# ---------------------------------------------------------------------------
INFORM_SCORES = {
    "FJI": {"risk": 4.2, "hazard": 5.8, "vulnerability": 3.1, "lack_of_coping": 3.6},
    "PNG": {"risk": 6.1, "hazard": 6.5, "vulnerability": 6.2, "lack_of_coping": 5.5},
    "SLB": {"risk": 5.3, "hazard": 6.1, "vulnerability": 5.0, "lack_of_coping": 4.9},
    "VUT": {"risk": 5.6, "hazard": 7.2, "vulnerability": 4.2, "lack_of_coping": 4.6},
    "WSM": {"risk": 3.8, "hazard": 5.5, "vulnerability": 2.9, "lack_of_coping": 3.2},
    "TON": {"risk": 4.0, "hazard": 5.9, "vulnerability": 3.0, "lack_of_coping": 3.2},
    "KIR": {"risk": 4.5, "hazard": 4.8, "vulnerability": 4.3, "lack_of_coping": 4.5},
    "TUV": {"risk": 3.9, "hazard": 4.5, "vulnerability": 3.5, "lack_of_coping": 3.6},
    "MHL": {"risk": 4.1, "hazard": 4.6, "vulnerability": 3.8, "lack_of_coping": 3.9},
    "FSM": {"risk": 4.3, "hazard": 5.0, "vulnerability": 4.0, "lack_of_coping": 3.9},
    "PLW": {"risk": 3.2, "hazard": 4.2, "vulnerability": 2.6, "lack_of_coping": 2.9},
    "COK": {"risk": 3.0, "hazard": 4.5, "vulnerability": 2.3, "lack_of_coping": 2.5},
    "PHL": {"risk": 6.4, "hazard": 7.8, "vulnerability": 4.8, "lack_of_coping": 5.0},
    "IDN": {"risk": 5.5, "hazard": 6.9, "vulnerability": 4.2, "lack_of_coping": 4.5},
    "TLS": {"risk": 5.1, "hazard": 5.2, "vulnerability": 5.4, "lack_of_coping": 4.7},
    "VNM": {"risk": 4.3, "hazard": 6.4, "vulnerability": 3.0, "lack_of_coping": 3.4},
    "KHM": {"risk": 5.0, "hazard": 5.3, "vulnerability": 4.8, "lack_of_coping": 4.8},
    "MMR": {"risk": 7.4, "hazard": 6.8, "vulnerability": 6.9, "lack_of_coping": 7.2},
    "LAO": {"risk": 4.6, "hazard": 4.9, "vulnerability": 4.5, "lack_of_coping": 4.3},
    "THA": {"risk": 4.0, "hazard": 5.5, "vulnerability": 2.9, "lack_of_coping": 3.2},
    "BGD": {"risk": 6.2, "hazard": 7.1, "vulnerability": 5.3, "lack_of_coping": 5.4},
    "NPL": {"risk": 5.5, "hazard": 5.8, "vulnerability": 5.1, "lack_of_coping": 5.3},
    "PAK": {"risk": 6.5, "hazard": 7.0, "vulnerability": 5.8, "lack_of_coping": 5.9},
    "AFG": {"risk": 8.1, "hazard": 7.2, "vulnerability": 7.8, "lack_of_coping": 8.3},
    # New ROAP-21 countries
    "BTN": {"risk": 3.4, "hazard": 4.5, "vulnerability": 3.0, "lack_of_coping": 2.9},
    "CHN": {"risk": 4.8, "hazard": 6.2, "vulnerability": 3.2, "lack_of_coping": 3.5},
    "IND": {"risk": 6.0, "hazard": 7.0, "vulnerability": 5.2, "lack_of_coping": 4.8},
    "JPN": {"risk": 3.9, "hazard": 7.5, "vulnerability": 1.5, "lack_of_coping": 1.8},
    "MYS": {"risk": 3.8, "hazard": 5.0, "vulnerability": 2.7, "lack_of_coping": 3.0},
    "MDV": {"risk": 3.5, "hazard": 4.8, "vulnerability": 2.8, "lack_of_coping": 3.1},
    "MNG": {"risk": 4.0, "hazard": 5.2, "vulnerability": 3.5, "lack_of_coping": 3.4},
    "PRK": {"risk": 6.3, "hazard": 5.8, "vulnerability": 5.9, "lack_of_coping": 7.0},
    "LKA": {"risk": 5.2, "hazard": 5.5, "vulnerability": 4.5, "lack_of_coping": 5.0},
}

# ---------------------------------------------------------------------------
# Historical El Niño impacts (known patterns from 2015-16, 2023-24 events)
# Source: OCHA, FAO, WFP reports
# ---------------------------------------------------------------------------
ELNINO_IMPACTS = {
    "FJI": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "water"], "notes": "Severe drought during strong El Niño; sugarcane and subsistence crops affected"},
    "PNG": {"drought_risk": "very_high", "flood_risk": "moderate", "sectors": ["agriculture", "water", "health"], "notes": "Highland frost, lowland drought; 2015-16 affected 2.4M people"},
    "SLB": {"drought_risk": "high", "flood_risk": "low", "sectors": ["agriculture", "water"], "notes": "Reduced rainfall, water shortages in western provinces"},
    "VUT": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "water", "food_security"], "notes": "Drought + TC risk; root crops and livestock affected"},
    "WSM": {"drought_risk": "moderate", "flood_risk": "moderate", "sectors": ["agriculture", "water"], "notes": "Below-average rainfall; taro and coconut production decline"},
    "TON": {"drought_risk": "high", "flood_risk": "low", "sectors": ["agriculture", "water"], "notes": "Significant drought risk; water rationing common during El Niño"},
    "KIR": {"drought_risk": "very_high", "flood_risk": "low", "sectors": ["water", "health"], "notes": "Severe drought; freshwater lens contamination; 2015-16 emergency declared"},
    "TUV": {"drought_risk": "very_high", "flood_risk": "low", "sectors": ["water"], "notes": "Extreme water scarcity; desalination dependency during El Niño"},
    "MHL": {"drought_risk": "very_high", "flood_risk": "low", "sectors": ["water", "health"], "notes": "Severe drought; emergency water shipments needed 2015-16"},
    "FSM": {"drought_risk": "high", "flood_risk": "low", "sectors": ["water", "agriculture"], "notes": "Drought in western states (Yap, Chuuk); emergency declared 2016"},
    "PLW": {"drought_risk": "high", "flood_risk": "low", "sectors": ["water", "agriculture"], "notes": "Reduced rainfall; water supply infrastructure stressed"},
    "COK": {"drought_risk": "moderate", "flood_risk": "moderate", "sectors": ["agriculture", "water"], "notes": "Below-normal rainfall in northern group"},
    "PHL": {"drought_risk": "very_high", "flood_risk": "moderate", "sectors": ["agriculture", "food_security", "water", "health"], "notes": "Severe agricultural losses; 2015-16: ₱14B crop damage, 1.5M farmers affected"},
    "IDN": {"drought_risk": "very_high", "flood_risk": "moderate", "sectors": ["agriculture", "health", "environment"], "notes": "Widespread drought, forest fires, haze crisis; rice production decline"},
    "TLS": {"drought_risk": "high", "flood_risk": "low", "sectors": ["agriculture", "food_security"], "notes": "Delayed rainy season; maize and rice crop failure risk"},
    "VNM": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "water"], "notes": "Mekong Delta saltwater intrusion; 2015-16 severe drought in Central Highlands"},
    "KHM": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "food_security"], "notes": "Reduced Mekong flows; Tonle Sap fisheries decline; rice yield loss"},
    "MMR": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "food_security", "health"], "notes": "Dry Zone drought intensification; conflict compounds impacts"},
    "LAO": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "food_security"], "notes": "Mekong low flows; rice paddy irrigation failure"},
    "THA": {"drought_risk": "high", "flood_risk": "low", "sectors": ["agriculture", "water"], "notes": "Severe water shortage; 2015-16 worst drought in decades; reservoir depletion"},
    "BGD": {"drought_risk": "moderate", "flood_risk": "high", "sectors": ["agriculture", "food_security", "health"], "notes": "Variable — can bring both drought (NW) and flooding; Boro rice affected"},
    "NPL": {"drought_risk": "moderate", "flood_risk": "moderate", "sectors": ["agriculture", "food_security"], "notes": "Winter drought in western hills; monsoon disruption"},
    "PAK": {"drought_risk": "moderate", "flood_risk": "high", "sectors": ["agriculture", "food_security", "water"], "notes": "Enhanced monsoon flooding risk in Sindh/Punjab; wheat crop impacts"},
    "AFG": {"drought_risk": "very_high", "flood_risk": "moderate", "sectors": ["agriculture", "food_security", "water"], "notes": "Severe drought in western/southern provinces; wheat failure; displacement"},
    # New ROAP-21 countries
    "BTN": {"drought_risk": "low", "flood_risk": "moderate", "sectors": ["agriculture", "water"], "notes": "Glacial lake outburst risk; limited El Niño drought exposure due to elevation"},
    "CHN": {"drought_risk": "high", "flood_risk": "high", "sectors": ["agriculture", "water", "food_security"], "notes": "Southern drought, Yangtze basin water stress; northern flooding risk; 2015-16 significant crop losses"},
    "IND": {"drought_risk": "very_high", "flood_risk": "high", "sectors": ["agriculture", "food_security", "water", "health"], "notes": "Monsoon disruption; 2015-16 severe drought in Maharashtra, Karnataka, Telangana; 330M affected"},
    "JPN": {"drought_risk": "low", "flood_risk": "moderate", "sectors": ["agriculture"], "notes": "Warmer winters, altered typhoon tracks; rice yield fluctuations; limited humanitarian impact"},
    "MYS": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "water", "environment"], "notes": "Trans-boundary haze from Indonesian fires; water rationing; palm oil yield decline"},
    "MDV": {"drought_risk": "moderate", "flood_risk": "low", "sectors": ["water", "food_security"], "notes": "Freshwater scarcity on outer atolls; coral bleaching; fisheries disruption"},
    "MNG": {"drought_risk": "high", "flood_risk": "low", "sectors": ["agriculture", "food_security"], "notes": "Dzud (harsh winter) risk after dry summer; livestock mortality; pasture degradation"},
    "PRK": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "food_security"], "notes": "Chronic food insecurity worsened; rice/maize crop failure; limited coping capacity"},
    "LKA": {"drought_risk": "high", "flood_risk": "moderate", "sectors": ["agriculture", "water", "food_security"], "notes": "Dry Zone drought; 2015-16 severe water shortages; tea and rice production decline"},
}


def fetch_restcountries(iso3_list):
    """Fetch country data from restcountries.com in batch."""
    codes = ",".join(iso3_list)
    url = f"https://restcountries.com/v3.1/alpha?codes={codes}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return {item["cca3"]: item for item in data}


def fetch_worldbank_indicator(indicator, iso3_list):
    """Fetch a World Bank indicator for multiple countries (batched to avoid URL limits)."""
    results = {}
    # Batch in groups of 10 to avoid "Invalid value" errors from long URLs
    batch_size = 10
    for i in range(0, len(iso3_list), batch_size):
        batch = iso3_list[i : i + batch_size]
        codes = ";".join(batch)
        url = f"https://api.worldbank.org/v2/country/{codes}/indicator/{indicator}?date=2020:2024&format=json&per_page=200"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                continue
            data = resp.json()
            if not isinstance(data, list) or len(data) < 2 or not data[1]:
                continue
            for entry in data[1]:
                iso3 = entry.get("countryiso3code", "")
                value = entry.get("value")
                year = entry.get("date", "")
                if iso3 and value is not None and iso3 not in results:
                    results[iso3] = {"value": value, "year": year}
        except Exception:
            continue
        time.sleep(0.5)  # Rate limit courtesy
    return results


def build_profile(iso3, name, rc_data, gdp_data, agri_data):
    """Build a single country profile."""
    rc = rc_data.get(iso3, {})
    inform = INFORM_SCORES.get(iso3, {})
    impact = ELNINO_IMPACTS.get(iso3, {})

    profile = {
        "iso3": iso3,
        "name": name,
        "common_name": rc.get("name", {}).get("common", name),
        "region": rc.get("region", ""),
        "subregion": rc.get("subregion", ""),
        "capital": rc.get("capital", [None])[0] if rc.get("capital") else None,
        "coordinates": rc.get("latlng", []),
        "population": rc.get("population"),
        "area_km2": rc.get("area"),
        "landlocked": rc.get("landlocked", False),
        "currencies": list(rc.get("currencies", {}).keys()),
        "languages": list(rc.get("languages", {}).values()) if rc.get("languages") else [],
        "timezones": rc.get("timezones", []),
        # Economic indicators
        "gdp_per_capita_usd": gdp_data.get(iso3, {}).get("value"),
        "gdp_per_capita_year": gdp_data.get(iso3, {}).get("year"),
        "agriculture_pct_gdp": agri_data.get(iso3, {}).get("value"),
        "agriculture_pct_year": agri_data.get(iso3, {}).get("year"),
        # INFORM Risk Index
        "inform_risk": inform,
        # El Niño historical impacts
        "elnino_impacts": impact,
    }
    return profile


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Build El Niño country profiles")
    parser.add_argument("--country", default=None, help="Build for specific country (ISO3)")
    parser.add_argument("--summary", action="store_true", help="Print summary table")
    args = parser.parse_args()

    countries = REGIONS["asia-pacific"]["countries"]
    if args.country:
        iso3 = args.country.upper()
        if iso3 not in countries:
            print(f"Error: '{iso3}' not found. Available: {list(countries.keys())}")
            sys.exit(1)
        countries = {iso3: countries[iso3]}

    iso3_list = list(countries.keys())

    print(f"\n{'='*60}")
    print(f"Building Country Profiles — El Niño Asia-Pacific")
    print(f"Countries: {len(countries)}")
    print(f"{'='*60}\n")

    # Fetch data from APIs
    print("  Fetching restcountries.com data...")
    rc_data = fetch_restcountries(iso3_list)
    print(f"    Got data for {len(rc_data)} countries")

    print("  Fetching World Bank GDP per capita (NY.GDP.PCAP.CD)...")
    gdp_data = fetch_worldbank_indicator("NY.GDP.PCAP.CD", iso3_list)
    print(f"    Got data for {len(gdp_data)} countries")
    time.sleep(1)  # Rate limit courtesy

    print("  Fetching World Bank Agriculture % GDP (NV.AGR.TOTL.ZS)...")
    agri_data = fetch_worldbank_indicator("NV.AGR.TOTL.ZS", iso3_list)
    print(f"    Got data for {len(agri_data)} countries")

    # Build profiles
    print("\n  Building profiles...")
    profiles = {}
    for iso3, name in countries.items():
        profile = build_profile(iso3, name, rc_data, gdp_data, agri_data)
        profiles[iso3] = profile
        pop_str = f"{profile['population']:,}" if profile['population'] else "?"
        risk = profile['inform_risk'].get('risk', '?')
        drought = profile['elnino_impacts'].get('drought_risk', '?')
        print(f"    {iso3} {profile['common_name']:<30} Pop: {pop_str:<12} "
              f"INFORM: {risk}  Drought: {drought}")

    # Save output
    output_path = PROFILES_DIR / "country_profiles.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "countries": len(profiles),
            "sources": [
                "restcountries.com (population, area, geography)",
                "World Bank API (GDP per capita, agriculture % GDP)",
                "INFORM Risk Index 2024 (embedded scores)",
                "OCHA/FAO/WFP reports (historical El Niño impacts)",
            ],
        },
        "profiles": profiles,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n  Saved: {output_path.relative_to(BASE_DIR)}")

    # Summary table
    if args.summary or True:
        print(f"\n{'='*100}")
        print(f"{'ISO3':<5} {'Country':<25} {'Pop':<12} {'GDP/cap':<9} {'Agri%':<7} "
              f"{'INFORM':<7} {'Drought':<10} {'Sectors'}")
        print("-" * 100)
        for iso3, p in sorted(profiles.items(), key=lambda x: x[1].get("inform_risk", {}).get("risk", 0), reverse=True):
            pop = f"{p['population']:,}" if p['population'] else "?"
            gdp = f"${p['gdp_per_capita_usd']:,.0f}" if p['gdp_per_capita_usd'] else "?"
            agri = f"{p['agriculture_pct_gdp']:.1f}%" if p['agriculture_pct_gdp'] else "?"
            risk = p['inform_risk'].get('risk', '?')
            drought = p['elnino_impacts'].get('drought_risk', '?')
            sectors = ", ".join(p['elnino_impacts'].get('sectors', [])[:3])
            print(f"{iso3:<5} {p['common_name']:<25} {pop:<12} {gdp:<9} {agri:<7} "
                  f"{risk:<7} {drought:<10} {sectors}")
        print(f"{'='*100}")


if __name__ == "__main__":
    main()
