"""Core configuration for El Niño analysis pipeline.

Defines regions, countries, search terms, and path conventions.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# ROAP-21: Primary scope for OCHA Regional Office for Asia and the Pacific
# ---------------------------------------------------------------------------

ROAP_COUNTRIES = {
    "AFG": "Afghanistan",
    "BGD": "Bangladesh",
    "BTN": "Bhutan",
    "KHM": "Cambodia",
    "CHN": "China",
    "IND": "India",
    "IDN": "Indonesia",
    "JPN": "Japan",
    "LAO": "Lao People's Democratic Republic",
    "MYS": "Malaysia",
    "MDV": "Maldives",
    "MNG": "Mongolia",
    "MMR": "Myanmar",
    "NPL": "Nepal",
    "PAK": "Pakistan",
    "PHL": "Philippines",
    "PRK": "Democratic People's Republic of Korea",
    "LKA": "Sri Lanka",
    "THA": "Thailand",
    "TLS": "Timor-Leste",
    "VNM": "Viet Nam",
}

# ---------------------------------------------------------------------------
# Pacific Islands (extended dataset, retained for reference/fallback)
# ---------------------------------------------------------------------------

PACIFIC_COUNTRIES = {
    "FJI": "Fiji",
    "PNG": "Papua New Guinea",
    "SLB": "Solomon Islands",
    "VUT": "Vanuatu",
    "WSM": "Samoa",
    "TON": "Tonga",
    "KIR": "Kiribati",
    "TUV": "Tuvalu",
    "MHL": "Marshall Islands",
    "FSM": "Micronesia (Federated States of)",
    "PLW": "Palau",
    "NRU": "Nauru",
    "COK": "Cook Islands",
    "NIU": "Niue",
    "TKL": "Tokelau",
}

# ---------------------------------------------------------------------------
# Regions and countries of interest
# ---------------------------------------------------------------------------

REGIONS = {
    "asia-pacific": {
        "name": "Asia-Pacific",
        "label": "OCHA ROAP El Niño Analysis",
        "countries": {**ROAP_COUNTRIES, **PACIFIC_COUNTRIES},
    },
    "roap": {
        "name": "ROAP",
        "label": "OCHA ROAP El Niño / La Niña Humanitarian Impact Analysis",
        "countries": ROAP_COUNTRIES,
    },
    "pacific": {
        "name": "Pacific Islands",
        "label": "Pacific Islands El Niño Analysis",
        "countries": PACIFIC_COUNTRIES,
    },
    "global": {
        "name": "Global",
        "label": "Global El Niño Overview",
        "countries": {},  # All countries — no filter
    },
}

# ---------------------------------------------------------------------------
# ReliefWeb search configuration
# ---------------------------------------------------------------------------

RELIEFWEB_SEARCH = {
    "keywords": [
        "El Niño",
        "El Nino",
        "ENSO",
        "La Niña",
        "La Nina",
    ],
    "disaster_types": ["Drought", "Flood", "Food Insecurity"],
    "source_orgs": [
        "OCHA",
        "WFP",
        "FAO",
        "IFRC",
        "IOM",
        "UNICEF",
        "WHO",
    ],
    # Focus on recent and forecast reports
    "date_range": {
        "from": "2024-01-01",
        "to": "2026-12-31",
    },
}

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = BASE_DIR / "data" / "events" / "elnino"
OUTPUT_DIR = BASE_DIR / "output" / "elnino"
BOUNDARIES_DIR = BASE_DIR / "data" / "boundaries"
BASELINE_DIR = BASE_DIR / "data" / "baseline"


def region_data_dir(region: str) -> Path:
    return DATA_DIR / region


def region_output_dir(region: str) -> Path:
    return OUTPUT_DIR / region
