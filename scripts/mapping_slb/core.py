"""Shared constants, paths, and colour scales for Solomon Islands maps."""

from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

BOUNDARIES_DIR = PROJECT_ROOT / "data" / "boundaries" / "slb"
ADM1_SHP = BOUNDARIES_DIR / "adm1" / "slb_admbnda_adm1.shp"
ADM2_SHP = BOUNDARIES_DIR / "adm2" / "slb_admbnda_adm2.shp"
ADM3_SHP = BOUNDARIES_DIR / "adm3" / "slb_admbnda_adm3.shp"
ADM0_SHP = BOUNDARIES_DIR / "adm0" / "slb_admbnda_adm0.shp"

EVENTS_DIR = PROJECT_ROOT / "data" / "events" / "maila-slb"
SEVERITY_CSV = EVENTS_DIR / "severity" / "maila_severity.csv"

OUTPUT_ROOT = PROJECT_ROOT / "output" / "maila-slb" / "maps" / "slb"

# ── Intersectoral Severity colour scale ──────────────────────────

SEVERITY_COLORS = {
    0: "#E0E0E0",   # No Data (grey)
    1: "#C6E0B4",   # Phase 1 - Minimal
    2: "#A4C639",   # Phase 2 - Low impact
    3: "#FFF67A",   # Phase 3 - Moderate
    4: "#F4811F",   # Phase 4 - High impact
    5: "#C80000",   # Phase 5 - Extreme
}

SEVERITY_LABELS = {
    0: "No Data",
    1: "Phase 1 - Minimal impact",
    2: "Phase 2 - Low impact",
    3: "Phase 3 - Moderate impact",
    4: "Phase 4 - High impact",
    5: "Phase 5 - Extreme impact",
}

# ── Figure defaults ──────────────────────────────────────────────

DPI = 300
FIGSIZE_WIDE = (16, 10)
FIGSIZE_PORTRAIT = (10, 14)
OCEAN_COLOR = "#D6EAF8"
LAND_COLOR = "#F5F5F5"
BORDER_COLOR = "#333333"
LABEL_FONT_SIZE = 8
TITLE_FONT_SIZE = 14

# ── ESRI Basemap tiles (same as Chuuk module) ───────────────────

TILES_LIGHT = "CartoDB.Positron"
TILES_OCEAN = "Esri.OceanBasemap"
TILES_SAT = "Esri.WorldImagery"
TILES_TERRAIN = "Esri.WorldShadedRelief"

# ── Province ↔ Ward mapping ─────────────────────────────────────

# Ward name prefix → Province mapping
WARD_PROVINCE = {
    "101": "Choiseul", "102": "Choiseul", "103": "Choiseul",
    "104": "Choiseul", "105": "Choiseul", "106": "Choiseul",
    "107": "Choiseul",
    "201": "Western", "202": "Western", "203": "Western",
    "204": "Western", "206": "Western", "207": "Western",
    "210": "Western",
    "502": "Rennell-Bell",
}


def get_province_for_ward(ward_name: str) -> str:
    """Get province for a ward based on numeric prefix."""
    prefix = ward_name.split(" ")[0] if " " in ward_name else ward_name[:3]
    return WARD_PROVINCE.get(prefix, "Unknown")
