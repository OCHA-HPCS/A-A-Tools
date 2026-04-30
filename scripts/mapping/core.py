"""Shared constants, colour scales, and figure defaults for all maps."""

from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

BOUNDARIES_DIR = PROJECT_ROOT / "data" / "boundaries" / "fsm"
ADM2_SHP = BOUNDARIES_DIR / "adm2" / "fsm_admbnda_adm2.shp"
ADM1_GEOJSON = BOUNDARIES_DIR / "fsm_adm1.geojson"
ADM0_GEOJSON = BOUNDARIES_DIR / "fsm_adm0.geojson"
GUM_GEOJSON = BOUNDARIES_DIR / "gum_adm0.geojson"
MNP_GEOJSON = BOUNDARIES_DIR / "mnp_adm0.geojson"
POP_CSV = BOUNDARIES_DIR / "fsm_population_adm2.csv"

EVENTS_DIR = PROJECT_ROOT / "data" / "events" / "sinlaku-fsm"
SEVERITY_CSV = EVENTS_DIR / "severity" / "chuuk_severity.csv"
TRACK_CSV = EVENTS_DIR / "track" / "sinlaku_track.csv"
SAT_CSV = (EVENTS_DIR / "sat-imagery" / "processed"
           / "copernicus_builtup_damage.csv")
SAT_GEOJSON = (EVENTS_DIR / "sat-imagery" / "processed"
               / "copernicus_builtup_damage.geojson")
SAT_SUMMARY = (EVENTS_DIR / "sat-imagery" / "processed"
               / "copernicus_summary.json")

OUTPUT_ROOT = PROJECT_ROOT / "output" / "sinlaku-fsm" / "maps" / "chuuk"

# ── Intersectoral Severity colour scale ──────────────────────────

SEVERITY_COLORS = {
    0: "#E0E0E0",   # No Data (grey)
    1: "#FFF9C4",   # Phase 1 — Minimal impact (pale yellow)
    2: "#FFE082",   # Phase 2 — Low impact (amber)
    3: "#FFB74D",   # Phase 3 — Moderate impact (light orange)
    4: "#FF8A65",   # Phase 4 — High impact (medium orange)
    5: "#E65100",   # Phase 5 — Extreme impact (deep orange)
}

SEVERITY_LABELS = {
    0: "No Data",
    1: "Phase 1 – Minimal impact / adequate conditions",
    2: "Phase 2 – Low impact",
    3: "Phase 3 – Moderate impact",
    4: "Phase 4 – High impact",
    5: "Phase 5 – Extreme impact / critical conditions",
}

# Backward-compatible aliases
JIAF_COLORS = SEVERITY_COLORS
JIAF_LABELS = SEVERITY_LABELS

# ── Satellite damage colour scale (Copernicus EMS) ──────────────

SAT_DAMAGE_COLORS = {
    "Destroyed":        "#800000",
    "Damaged":          "#FF0000",
    "Possibly damaged": "#FFC000",
}

# ── Saffir-Simpson track colour scale ───────────────────────────

SSHS_COLORS = {
    "TD":  "#5B9BD5",   # Tropical Depression
    "TS":  "#70AD47",   # Tropical Storm
    "C1":  "#FFFF00",   # Category 1
    "C2":  "#FFC000",   # Category 2
    "C3":  "#FF6600",   # Category 3
    "C4":  "#FF0000",   # Category 4
    "C5":  "#800000",   # Category 5
    "EX":  "#A0A0A0",   # Extratropical
}

# ── Figure defaults ──────────────────────────────────────────────

DPI = 300
FIGSIZE_WIDE = (16, 10)
FIGSIZE_SQUARE = (12, 12)
FIGSIZE_PANEL = (20, 10)
OCEAN_COLOR = "#D6EAF8"
LAND_COLOR = "#F5F5F5"
BORDER_COLOR = "#333333"
LABEL_FONT_SIZE = 7
TITLE_FONT_SIZE = 14

# ── Name normalisation ──────────────────────────────────────────

# Severity CSV uses hyphens (Piis-Penau); shapefile does not (PiisPenau).
# This dict maps CSV names → shapefile names for the two known mismatches.
_NAME_ALIASES = {
    "Piis-Penau": "PiisPenau",
    "Piis-Emwar": "PiisEmwar",
}


def normalize_name(name: str) -> str:
    """Normalise a municipality name to match ADM2 shapefile convention.

    Strips hyphens and applies known alias mapping so that joins between
    the severity CSV and the shapefile work reliably.
    """
    return _NAME_ALIASES.get(name, name)
