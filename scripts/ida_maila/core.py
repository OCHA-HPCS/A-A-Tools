"""Core constants, styles, helpers, and data-loading for TC Maila IDA analysis.

Source data: KoBo Toolbox XLSX export — community-level assessments.
Geography: Solomon Islands — Province / Constituency / Ward / Village.
"""

from datetime import datetime, timezone, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

BASE = Path(__file__).resolve().parent.parent.parent
_IDA_DIR = BASE / "data" / "events" / "maila-slb" / "need-assessment"
_KOBO_DATA_DIR = _IDA_DIR / "Kobo Data"


def _find_latest_csv():
    """Auto-detect the most recent KoBo CSV export in the Kobo Data directory."""
    # Primary location: Kobo Data subfolder
    csvs = sorted(
        _KOBO_DATA_DIR.glob("Initial_Damage_Assessment_-_WX042603_TC_Maila_*.csv"),
        key=lambda p: p.stat().st_mtime,
    )
    if csvs:
        return csvs[-1]
    # Fallback: any CSV in Kobo Data
    csvs = sorted(_KOBO_DATA_DIR.glob("*.csv"), key=lambda p: p.stat().st_mtime)
    if csvs:
        return csvs[-1]
    # Legacy fallback: CSVs in top-level need-assessment dir
    csvs = sorted(
        _IDA_DIR.glob("Initial_Damage_Assessment_-_WX042603_TC_Maila_*.csv"),
        key=lambda p: p.stat().st_mtime,
    )
    if csvs:
        return csvs[-1]
    csvs = sorted(_IDA_DIR.glob("*.csv"), key=lambda p: p.stat().st_mtime)
    if csvs:
        return csvs[-1]
    raise FileNotFoundError(
        f"No IDA CSV found in {_KOBO_DATA_DIR} or {_IDA_DIR}. Run download_kobo.py first."
    )


IDA_PATH = _find_latest_csv()
# Dynamic output filenames with CEST timestamp
_CEST = timezone(timedelta(hours=2))
_NOW_CEST = datetime.now(_CEST)
_TS = _NOW_CEST.strftime("%d%m%Y-%Hh%MCEST")
OUT_PATH = BASE / "data" / "events" / "maila-slb" / "need-assessment" / f"IDA-Analysis-Solomon-{_TS}.xlsx"
GIS_PATH = BASE / "data" / "events" / "maila-slb" / "need-assessment" / f"IDA-GIS-Export-Solomon-{_TS}.xlsx"
TRACKING_PATH = BASE / "data" / "events" / "maila-slb" / "need-assessment" / "ida_tracking.json"

# Download timestamp — set by download_kobo.py or derived from CSV mtime
DOWNLOAD_TS = None


def download_ts_label():
    """Return a human-readable download timestamp."""
    import json, os
    if DOWNLOAD_TS:
        return DOWNLOAD_TS
    # Try ida_tracking.json — prefer explicit last_download, then last run timestamp
    if TRACKING_PATH.exists():
        try:
            data = json.loads(TRACKING_PATH.read_text())
            if data.get("last_download"):
                return data["last_download"]
            runs = data.get("runs", [])
            if runs:
                return runs[-1].get("timestamp", "")[:19]
        except Exception:
            pass
    # Fallback: CSV file modification time
    if IDA_PATH.exists():
        mtime = os.path.getmtime(IDA_PATH)
        return datetime.fromtimestamp(mtime, tz=_CEST).strftime("%Y-%m-%d %H:%M")
    return "unknown"

# Discard dummy/test data submitted on or before 15 April 2026.
# Actual data collection began 16 April 2026 (per NDMO guidance 27 Apr 2026).
DATE_CUTOFF = datetime(2026, 4, 16)
LOGO_PATH = BASE / "data" / "events" / "maila-slb" / "need-assessment" / "Logo.png"

# ── 1-based Excel column indices for the KoBo XLSX ──
# These map the KoBo form questions to their Excel column positions.
C = {
    # Geography
    "affected":       5,   # Q2: Is the location affected?
    "assess_type":    6,   # Q3: assessment type
    "province":       7,   # Q3.1
    "constituency":   8,   # Q3.2
    "ward":           9,   # Q3.3
    "village":       10,   # Q3.4
    "lat_comm":      12,   # GPS community lat
    "lon_comm":      13,   # GPS community lon
    "lat_hh":        17,   # GPS household lat
    "lon_hh":        18,   # GPS household lon
    # Assessor
    "assessor":      21,   # Q4a
    "org":           22,   # Q4b
    "phone":         23,   # Q4c
    "assess_date":   24,   # Q4d
    # Interviewee
    "focal_name":    25,   # Q5a
    "focal_phone":   26,   # Q5b
    "interviewee":   27,   # Q5c
    "interviewee_role": 28,
    "interviewee_age":  29,
    "interviewee_gender": 30,
    # Community demographics (Q6/Q7) — community-level form
    "total_pop":    161,   # Q6
    "total_hh":     162,   # Q7
    "total_houses": 184,   # Q8 — total dwelling houses
    # Age/gender breakdown community (0-based male/female columns)
    "pop_m_0_5":    167,   "pop_f_0_5":    168,
    "pop_m_5_10":   170,   "pop_f_5_10":   171,
    "pop_m_10_20":  173,   "pop_f_10_20":  174,
    "pop_m_20_40":  176,   "pop_f_20_40":  177,
    "pop_m_40_60":  179,   "pop_f_40_60":  180,
    "pop_m_60p":    182,   "pop_f_60p":    183,
    # Human impact Q9
    "injured_f":    189,   "injured_m":    190,
    "missing_f":    192,   "missing_m":    193,
    "dead_f":       195,   "dead_m":       196,
    # Housing Q10 — level of damage
    "h_minor_n":    201,   "h_minor_ppl":    202,
    "h_moderate_n": 204,   "h_moderate_ppl": 205,
    "h_signif_n":   207,   "h_signif_ppl":   208,
    "h_destroyed_n":210,   "h_destroyed_ppl":211,
    # Kitchen Q11/12
    "kitchen_partial":   212,
    "kitchen_destroyed": 213,
    # Evacuation centre Q13
    "evac_centre_exists": 214,
    "evac_ppl_yn":        215,   # Yes/No: are people living in evac centre?
    # Evac age/sex breakdown (Q13b) — 1-based XLSX columns
    "evac_f_lt1":   221, "evac_m_lt1":   222,
    "evac_f_1_5":   224, "evac_m_1_5":   225,
    "evac_f_6_14":  227, "evac_m_6_14":  228,
    "evac_f_15_24": 230, "evac_m_15_24": 231,
    "evac_f_25_59": 233, "evac_m_25_59": 234,
    "evac_f_60p":   236, "evac_m_60p":   237,
    "evac_type":          238,  # parent multi-select
    "evac_women_space":   252,
    "evac_children_space":253,
    "evac_walk_time":     254,
    # Displacement HH-level (Q12-13 in HH form, cols 54-60)
    "living_elsewhere":   55,
    # HH-level demographics (Q9 in HH form, cols 39-51)
    "hh_f_lt1":    40,  "hh_f_1_5":   41,  "hh_f_6_14":  42,
    "hh_f_15_24":  43,  "hh_f_25_59": 44,  "hh_f_60p":   45,
    "hh_m_lt1":    47,  "hh_m_1_5":   48,  "hh_m_6_14":  49,
    "hh_m_15_24":  50,  "hh_m_25_59": 51,  "hh_m_60p":   52,
    # HH-level kitchen/house damage (Q10/11)
    "hh_kitchen_damaged":  53,
    "hh_house_damaged":    54,
    # Disability Q15
    "disability":   62,
    "disability_seeing": 64,
    "disability_hearing":65,
    "disability_walking":66,
    "disability_remembering": 67,
    "disability_selfcare": 68,
    "disability_communicating": 69,
    # Pregnant / breastfeeding Q16/17
    "pregnant":     92,
    "breastfeeding":93,
    # Food & livelihoods HH-level (Q20-25)
    "hh_food_garden_impact": 96,
    "hh_food_source":        97,
    "hh_meals_day":          98,
    "hh_income_source":      99,
    "hh_income_affected":   100,
    "hh_market_operating":  101,
    # Health HH-level (Q26-29)
    "hh_family_ill":     102,
    "hh_family_injured": 103,
    "hh_treatment_where":104,
    "hh_health_time":    105,
    # WASH HH-level (Q30-36)
    "hh_water_damaged":  106,
    "hh_clean_water":    107,
    "hh_water_source":   108,
    "hh_water_walk":     110,
    "hh_toilet_type":    111,
    "hh_toilet_access":  112,
    "hh_toilet_walk":    113,
    # Education HH-level (Q37-38)
    "hh_school_attend":  114,
    "hh_school_reason":  115,
    # Protection HH-level (Q39-40)
    "hh_feel_safe":      123,
    "hh_fear_reasons":   124,
    # Relief HH-level (Q48-49) — multi-select sub-columns
    "hh_relief_food":    140,
    "hh_relief_nfi":     141,
    "hh_relief_water":   142,
    "hh_relief_cash":    143,
    "hh_relief_none":    144,
    "hh_provider_govt":  146,
    "hh_provider_ngo":   147,
    "hh_provider_rc":    148,
    "hh_provider_un":    149,
    "hh_provider_wantok":150,
    "hh_provider_none":  151,
    # Infrastructure community (Q14-20 in community form)
    "school_functioning":   255,
    "school_reason":        256,  # parent multi-select
    "school_reason_materials":257,
    "school_reason_water":    258,
    "school_reason_homes":    259,
    "school_reason_building": 260,
    "school_reason_road":     261,
    "school_reason_other":    262,
    "school_children_affected":264,
    "health_functioning":   265,
    "health_reason":        266,  # parent multi-select
    "health_reason_building":267,
    "health_reason_equip":   268,
    "health_reason_water":   269,
    "health_reason_elec":    270,
    "health_reason_med":     271,
    "health_reason_road":    272,
    "health_reason_other":   273,
    "road_condition":       275,
    "church_condition":     276,
    "wharf_condition":      277,
    "water_infra_condition":278,
    "bridge_condition":     279,
    # Livelihoods community (Q21-25 in community form)
    "food_garden_damage":   280,
    "livestock_affected":   281,
    "livestock_piggery":    283,
    "livestock_poultry":    284,
    "livestock_cattle":     285,
    "livestock_goat":       286,
    "cash_crops_affected":  289,
    "cash_coconut":         291,
    "cash_cocoa":           292,
    "cash_kava":            293,
    "cash_vanilla":         294,
    "cash_noni":            295,
    "cash_ginger":          296,
    "fisheries_affected":   299,
    "fisheries_seaweed":    301,
    "fisheries_tilapia":    302,
    "crop_livestock_obs":   305,
    # Services access community (Q22 matrix)
    "svc_health":    307,
    "svc_education": 308,
    "svc_water":     309,
    "svc_food":      310,
    "svc_market":    311,
    "svc_cooking":   312,
    "svc_transport": 313,
    "svc_fuel":      314,
    "svc_comms":     315,
    "svc_sanitation":316,
    # Security & comments
    "security_obs":  317,
    "impact_comments":318,
    # Metadata
    "uuid":          332,
    "submission_time":333,
}

# Service-access columns for traffic-light gauges
SVC_COLS = [
    ("svc_health",    "Health Care"),
    ("svc_education", "Education"),
    ("svc_water",     "Clean Water"),
    ("svc_food",      "Food"),
    ("svc_market",    "Markets/Shops"),
    ("svc_cooking",   "Cooking Utensils"),
    ("svc_transport", "Transportation"),
    ("svc_fuel",      "Fuel"),
    ("svc_comms",     "Information & Comms"),
    ("svc_sanitation","Sanitation"),
]

INFRA_COLS = [
    ("road_condition",       "Access Roads"),
    ("church_condition",     "Church"),
    ("wharf_condition",      "Wharf/Jetty/Pier"),
    ("water_infra_condition","Communal Water Source"),
    ("bridge_condition",     "Bridge"),
]

# ── Styles ──
HDR_FONT = Font(name="Calibri", bold=True, size=11, color="FFFFFF")
HDR_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
TITLE_FONT = Font(name="Calibri", bold=True, size=14, color="2F5496")
SUB_FONT = Font(name="Calibri", bold=True, size=12, color="2F5496")
D_FONT = Font(name="Calibri", size=10)
D_BOLD = Font(name="Calibri", size=10, bold=True)
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
YEL_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
GRN_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
BLU_FILL = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
GRY_FILL = PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid")
ORG_FILL = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
THIN = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)

# Traffic-light fills for services
SVC_FILLS = {
    "Severe":     RED_FILL,
    "Moderate":   ORG_FILL,
    "Low":        YEL_FILL,
    "No Problem": GRN_FILL,
}
INFRA_FILLS = {
    "Destroyed":                      RED_FILL,
    "Damaged and not accessible":     RED_FILL,
    "Damaged but repairable":         ORG_FILL,
    "Damaged but still accessible":   YEL_FILL,
    "Not damaged":                    GRN_FILL,
}

WRAP = Alignment(wrap_text=True, vertical="top")
WRAP_CENTER = Alignment(wrap_text=True, vertical="center", horizontal="center")

# ── COD-AB P-codes (Solomon Islands) ──
# Source: HDX COD-AB SLB (https://data.humdata.org/dataset/cod-ab-slb)
# SINSO 2009 Census; reviewed Oct 2024 — no changes required.
ADM0_NAME = "Solomon Islands"
ADM0_PCODE = "SB"

# Province-level P-codes (ADM1)
ADM1_PCODES = {
    "Choiseul": "SB01",
    "Western": "SB02",
    "Isabel": "SB03",
    "Central": "SB04",
    "Rennell-Bell": "SB05",
    "Guadalcanal": "SB06",
    "Malaita": "SB07",
    "Makira-Ulawa": "SB08",
    "Temotu": "SB09",
    "Honiara": "SB10",
}

# Constituency-level P-codes (ADM2) — from COD-AB SLB
ADM2_PCODES = {
    "South Choiseul":            "SB010101",
    "North West Choiseul":       "SB010102",
    "East Choiseul":             "SB010103",
    "Shortland Islands":         "SB020204",
    "North Vella la Vella":      "SB020205",
    "South Vella la Vella":      "SB020206",
    "Ranongga-Simbo":            "SB020207",
    "Gizo-Kolombangara":         "SB020208",
    "West New Georgia-Vonavona": "SB020209",
    "North New Georgia":         "SB020210",
    "South New Georgia-Rendova": "SB020211",
    "Marovo":                    "SB020212",
    "Hograno-Kia-Havulei":       "SB030313",
    "Marigne-Kokota":            "SB030314",
    "Gao-Bugotu":                "SB030315",
}

# Ward-level P-codes (ADM3) — from COD-AB SLB
ADM3_PCODES = {
    # Choiseul — South Choiseul
    "101 Waghina":           "SB0101010101",
    "102 Katupika":          "SB0101010102",
    "103 Vasiduki":          "SB0101010103",
    "104 Viviru":            "SB0101010104",
    "105 Babatana":          "SB0101010105",
    # Choiseul — North West Choiseul
    "106 Tepakaza":          "SB0101020106",
    "107 Batava":            "SB0101020107",
    # Western — Shortland Islands
    "201 Outer Shortlands":  "SB0202040201",
    "202 Inner Shortlands":  "SB0202040202",
    # Western — Ranongga-Simbo
    "203 Simbo":             "SB0202070203",
    "204 North Ranongga":    "SB0202070204",
    "205 Central Ranongga":  "SB0202070205",
    "206 South Ranongga":    "SB0202070206",
    # Western — South Vella la Vella
    "207 Vonunu":            "SB0202060207",
    # Western — North Vella la Vella
    "209 Dovele":            "SB0202050209",
    "210 Iringgila":         "SB0202050210",
    # Western — Gizo-Kolombangara
    "211 Gizo":              "SB0202080211",
    "212 South Kolombangara":"SB0202080212",
    "226 North Kolombangara":"SB0202080226",
    # Western — West New Georgia-Vonavona
    "213 Vonavona":          "SB0202090213",
    "215 Munda":             "SB0202090215",
    "216 Nusa Roviana":      "SB0202090216",
    # Western — South New Georgia-Rendova
    "217 Roviana Lagoon":    "SB0202110217",
    "218 South Rendova":     "SB0202110218",
    "219 North Rendova":     "SB0202110219",
    # Western — Marovo
    "223 Nggatokae":         "SB0202120223",
    "224 North Vangunu":     "SB0202120224",
    # Isabel — Marigne-Kokota
    "308 Kmaga":             "SB0303140308",
    # Isabel — Hograno-Kia-Havulei
    "315 Susubona":          "SB0303130315",
}

# Ward → Constituency lookup
WARD_CONSTITUENCY = {
    # Choiseul
    "101 Waghina":           "South Choiseul",
    "102 Katupika":          "South Choiseul",
    "103 Vasiduki":          "South Choiseul",
    "104 Viviru":            "South Choiseul",
    "105 Babatana":          "South Choiseul",
    "106 Tepakaza":          "North West Choiseul",
    "107 Batava":            "North West Choiseul",
    # Western
    "201 Outer Shortlands":  "Shortland Islands",
    "202 Inner Shortlands":  "Shortland Islands",
    "203 Simbo":             "Ranongga-Simbo",
    "204 North Ranongga":    "Ranongga-Simbo",
    "205 Central Ranongga":  "Ranongga-Simbo",
    "206 South Ranongga":    "Ranongga-Simbo",
    "207 Vonunu":            "South Vella la Vella",
    "209 Dovele":            "North Vella la Vella",
    "210 Iringgila":         "North Vella la Vella",
    "211 Gizo":              "Gizo-Kolombangara",
    "212 South Kolombangara":"Gizo-Kolombangara",
    "213 Vonavona":          "West New Georgia-Vonavona",
    "215 Munda":             "West New Georgia-Vonavona",
    "216 Nusa Roviana":      "West New Georgia-Vonavona",
    "217 Roviana Lagoon":    "South New Georgia-Rendova",
    "218 South Rendova":     "South New Georgia-Rendova",
    "219 North Rendova":     "South New Georgia-Rendova",
    "223 Nggatokae":         "Marovo",
    "224 North Vangunu":     "Marovo",
    "226 North Kolombangara":"Gizo-Kolombangara",
    # Isabel
    "308 Kmaga":             "Marigne-Kokota",
    "315 Susubona":          "Hograno-Kia-Havulei",
}

# ── Standard admin-column helpers (COD-AB) ──
ADMIN_HDRS_WARD = [
    "ADM0_PCode", "ADM1_Name", "ADM1_PCode",
    "ADM2_Name", "ADM2_PCode", "ADM3_Name", "ADM3_PCode",
]
ADMIN_HDRS_VILLAGE = ADMIN_HDRS_WARD + ["Village"]


def admin_vals_ward(ward_name, ward_data):
    """Return admin column values for a ward-level row."""
    const = ward_data.get("constituency", "")
    prov = ward_data.get("province", "")
    return [
        ADM0_PCODE,
        prov,
        ADM1_PCODES.get(prov, ""),
        const,
        ward_data.get("adm2_pcode", "") or ADM2_PCODES.get(const, ""),
        ward_name,
        ward_data.get("adm3_pcode", "") or ADM3_PCODES.get(ward_name, ""),
    ]


def admin_vals_rec(rec):
    """Return admin column values for a village/record-level row."""
    return [
        ADM0_PCODE,
        rec.get("adm1_name", ""),
        rec.get("adm1_pcode", ""),
        rec.get("adm2_name", ""),
        rec.get("adm2_pcode", ""),
        rec.get("adm3_name", rec.get("ward_clean", "")),
        rec.get("adm3_pcode", ""),
        rec.get("village_clean", ""),
    ]

# ── Severity Phase definitions (IDA-derived scale) ──
PHASE_LABELS = {
    1: "Phase 1 \u2013 Minimal impact / adequate conditions",
    2: "Phase 2 \u2013 Low impact",
    3: "Phase 3 \u2013 Moderate impact",
    4: "Phase 4 \u2013 High impact",
    5: "Phase 5 \u2013 Extreme impact / critical conditions",
}
PHASE_DEFINITIONS = {
    1: "Minimal impact / adequate conditions: Essential basic services and ability to meet needs for survival, protection, and dignity are intact. No significant housing damage or displacement. Households meet basic food and non-food needs without atypical coping strategies. Health services functional; no excess mortality. Livelihood systems adequate; coping mechanisms are sustainable.",
    2: "Low impact: Deterioration of living conditions with stressed basic services and borderline inability to meet basic sectoral needs. Minor housing damage; limited displacement. Households meet minimum food needs but cannot afford essential non-food expenditures without stress-level coping strategies. Basic services partially disrupted; livelihoods under stress but still functioning.",
    3: "Moderate impact: Elevated deterioration of living conditions and human wellbeing. Moderate strain on basic services and moderate inability to meet needs for survival, protection, and dignity. Notable housing damage and localised displacement; water and sanitation access degraded. Food consumption gaps or minimum needs met only through accelerated depletion of livelihood assets. Health services under pressure; increased morbidity.",
    4: "High impact: Elevated mortality or risk of death. High strain on basic services and extreme inability to meet needs for survival, protection, and dignity. Severe housing destruction and large-scale displacement; significant disruption to water, sanitation, and health services. Large food consumption gaps; households resort to emergency coping strategies including asset liquidation. Livelihoods face near-complete collapse.",
    5: "Extreme impact / critical conditions: Widespread mortality or risk of death. Collapse of basic services and total inability to meet needs for survival, protection, and dignity. Near-complete destruction of housing and infrastructure; mass displacement with no prospect of return. Acute food and water deprivation; health system non-functional. Livelihood systems have collapsed; households face destitution with no remaining coping capacity.",
}
PH_FILLS = {
    5: PatternFill(start_color="E65100", end_color="E65100", fill_type="solid"),
    4: PatternFill(start_color="FF8A65", end_color="FF8A65", fill_type="solid"),
    3: PatternFill(start_color="FFB74D", end_color="FFB74D", fill_type="solid"),
}
PH_FONTS = {
    5: Font(name="Calibri", size=10, bold=True, color="FFFFFF"),
    4: Font(name="Calibri", size=10, bold=True, color="000000"),
    3: Font(name="Calibri", size=10, bold=True, color="000000"),
}


# ── Helpers ──

def si(v):
    """Safe int conversion."""
    if v is None or v == "":
        return None
    try:
        return int(float(str(v).strip()))
    except (ValueError, TypeError):
        return None


def sf(v):
    """Safe float conversion."""
    if v is None or v == "":
        return None
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return None


def cv(row_dict, key):
    """Get value from record dict by column key."""
    return row_dict.get(key, "")


def hdr_row(ws, headers, row=1):
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=ci, value=h)
        c.font = HDR_FONT
        c.fill = HDR_FILL
        c.alignment = WRAP_CENTER
        c.border = THIN


def auto_w(ws, ncols, sample=30):
    for ci in range(1, ncols + 1):
        mx = 8
        for ri in range(1, min(ws.max_row + 1, sample + 2)):
            mx = max(mx, min(len(str(ws.cell(row=ri, column=ci).value or "")), 42))
        ws.column_dimensions[get_column_letter(ci)].width = mx + 3


def add_pie(ws, anchor, title, cats_ref, data_ref, w=14, h=10):
    pie = PieChart()
    pie.title = title
    pie.style = 10
    pie.add_data(data_ref, titles_from_data=True)
    pie.set_categories(cats_ref)
    pie.width = w
    pie.height = h
    dl = DataLabelList()
    dl.showPercent = True
    dl.showVal = True
    dl.showCatName = False
    pie.dataLabels = dl
    ws.add_chart(pie, anchor)


def add_bar(ws, anchor, title, cats_ref, data_ref, ytitle="", w=20, h=12,
            data_labels=True):
    bar = BarChart()
    bar.type = "col"
    bar.title = title
    bar.y_axis.title = ytitle
    bar.style = 10
    bar.add_data(data_ref, titles_from_data=True)
    bar.set_categories(cats_ref)
    bar.width = w
    bar.height = h
    if data_labels:
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
    ws.add_chart(bar, anchor)


def add_stacked_bar(ws, anchor, title, cats_ref, data_refs, ytitle="",
                    w=22, h=14):
    bar = BarChart()
    bar.type = "col"
    bar.grouping = "stacked"
    bar.title = title
    bar.y_axis.title = ytitle
    bar.style = 10
    for dref in data_refs:
        bar.add_data(dref, titles_from_data=True)
    bar.set_categories(cats_ref)
    bar.width = w
    bar.height = h
    dl = DataLabelList()
    dl.showVal = True
    for s in bar.series:
        s.dLbls = dl
    ws.add_chart(bar, anchor)


def add_table(ws, ref, name, style="TableStyleMedium9"):
    # Ensure unique table name within the workbook
    wb = ws.parent
    existing = {t.displayName for sheet in wb.worksheets for t in sheet.tables.values()}
    unique_name = name
    suffix = 1
    while unique_name in existing:
        unique_name = f"{name}{suffix}"
        suffix += 1
    tbl = Table(displayName=unique_name, ref=ref)
    tbl.tableStyleInfo = TableStyleInfo(
        name=style, showFirstColumn=False,
        showLastColumn=False, showRowStripes=True, showColumnStripes=False,
    )
    ws.add_table(tbl)


def add_logo(ws, row=1, col=1):
    """Insert the project logo at 4.13 cm × 7.28 cm (matching Excel format).

    Returns 7 so that callers placing content at ``logo_rows + 2``
    start at row 9, leaving clear space below the image.
    """
    if LOGO_PATH.exists():
        img = Image(str(LOGO_PATH))
        # 1 cm ≈ 37.795 px at 96 DPI → 4.13 cm = 156 px, 7.28 cm = 275 px
        img.height = 156
        img.width = 275
        ws.add_image(img, f"{get_column_letter(col)}{row}")
        return 7  # content starts at row 9 (7 + 2)
    return 0


# ── Data Loading ──

# Map each C key → a unique header substring to locate the column in CSV exports.
_HEADER_PATTERNS = {
    "affected":       "affected by Disaster?",
    "assess_type":    "type of assessment",
    "province":       "Which Province",
    "constituency":   "Constituency",
    "ward":           "3.3 ward",
    "village":        "name of the village",
    "lat_comm":       "GPS Location of Community_latitude",
    "lon_comm":       "GPS Location of Community_longitude",
    "lat_hh":         "GPS Location of Household_latitude",
    "lon_hh":         "GPS Location of Household_longitude",
    "assessor":       "Name of Assessor",
    "org":            "Organisation of Assessor",
    "phone":          "Phone Contact of Assessor",
    "assess_date":    "Assessment Date",
    "focal_name":     "Community/Village Focal Point",
    "focal_phone":    "Phone Contact of Community",
    "interviewee":    "Name of person Interviewed",
    "interviewee_role":  "Role of person interviewed",
    "interviewee_age":   "Age group of person interviewed",
    "interviewee_gender":"Gender of person interviewed",
    "total_pop":      "TOTAL Population of Community",
    "total_hh":       "TOTAL Number of Families",
    "total_houses":   "TOTAL number of Dwelling Houses",
    "pop_m_0_5":      "row-Male",
    "pop_f_0_5":      "row-Female",
    "pop_m_5_10":     "row_1-Male",
    "pop_f_5_10":     "row_1-Female",
    "pop_m_10_20":    "row_2-Male",
    "pop_f_10_20":    "row_2-Female",
    "pop_m_20_40":    "row_3-Male",
    "pop_f_20_40":    "row_3-Female",
    "pop_m_40_60":    "row_4-Male",
    "pop_f_40_60":    "row_4-Female",
    "pop_m_60p":      "row_5-Male",
    "pop_f_60p":      "row_5-Female",
    "injured_f":      "injure-Females",
    "injured_m":      "injure-Males",
    "missing_f":      "miss-Females",
    "missing_m":      "miss-Males",
    "dead_f":         "dead-Females",
    "dead_m":         "dead-Males",
    "h_minor_n":      "slight-Number of Houses",
    "h_minor_ppl":    "slight-Estimated",
    "h_moderate_n":   "moderate-Number of Houses",
    "h_moderate_ppl": "moderate-Estimated",
    "h_signif_n":     "significant-Number of Houses",
    "h_signif_ppl":   "significant-Estimated",
    "h_destroyed_n":  "destoyed-Number of Houses",
    "h_destroyed_ppl":"destoyed-Estimated",
    "kitchen_partial":  "kitchens partially",
    "kitchen_destroyed":"kitchens completely",
    "evac_centre_exists":"Evacuation Centre in the Community",
    "evac_ppl_yn":    "People Living in the Evacuation",
    "evac_f_lt1":     "e_less1-Females",
    "evac_m_lt1":     "e_less1-Males",
    "evac_f_1_5":     "e1to5-Females",
    "evac_m_1_5":     "e1to5-Males",
    "evac_f_6_14":    "e6to14yrs-Females",
    "evac_m_6_14":    "e6to14yrs-Males",
    "evac_f_15_24":   "e15to24yrs-Females",
    "evac_m_15_24":   "e15to24yrs-Males",
    "evac_f_25_59":   "e25to59yrs-Females",
    "evac_m_25_59":   "e25to59yrs-Males",
    "evac_f_60p":     "e60plus-Females",
    "evac_m_60p":     "e60plus-Males",
    "evac_type":      "Type of evacuation centre?",
    "evac_women_space":   "separate space for women",
    "evac_children_space":"safe space for children",
    "evac_walk_time": "walk from the evacuation centre",
    "living_elsewhere":"living elsewhere after disaster",
    "hh_f_lt1":       "female-less than 1 yr",
    "hh_f_1_5":       "female-1 to 5 yrs",
    "hh_f_6_14":      "female-6 to 14 yrs",
    "hh_f_15_24":     "female-15 to 24 yrs",
    "hh_f_25_59":     "female-25 to 59 yrs",
    "hh_f_60p":       "female-60 plus",
    "hh_m_lt1":       "male-less than 1 yr",
    "hh_m_1_5":       "male-1 to 5 yrs",
    "hh_m_6_14":      "male-6 to 14 yrs",
    "hh_m_15_24":     "male-15 to 24 yrs",
    "hh_m_25_59":     "male-25 to 59 yrs",
    "hh_m_60p":       "male-60 plus",
    "hh_kitchen_damaged":"cooking material damaged",
    "hh_house_damaged":"main house damaged",
    "disability":     "special assistance because of difficulties",
    "disability_seeing":"Difficulty seeing",
    "disability_hearing":"difficulty hearing",
    "disability_walking":"difficulty walking",
    "disability_remembering":"difficulty remembering",
    "disability_selfcare":"difficulty (with self-care",
    "disability_communicating":"difficulty communicating",
    "pregnant":       "pregnant women",
    "breastfeeding":  "breast-feeding mothers",
    "hh_food_garden_impact":"impact on your food garden",
    "hh_food_source": "main source of food after",
    "hh_meals_day":   "meals a day",
    "hh_income_source":"source of income before",
    "hh_income_affected":"income affected after",
    "hh_market_operating":"markets and shops operating",
    "hh_family_ill":  "family members ill after",
    "hh_family_injured":"family members injured as a result",
    "hh_treatment_where":"go to get treated",
    "hh_health_time": "nearest health facility",
    "hh_water_damaged":"water sources damaged",
    "hh_clean_water": "enough clean water",
    "hh_water_source":"main source of water after",
    "hh_water_walk":  "walk your water source",
    "hh_toilet_type": "usual type of toilet",
    "hh_toilet_access":"access your usual type of toilet",
    "hh_toilet_walk": "walk to the toilet",
    "hh_school_attend":"children able to attend school",
    "hh_school_reason":"main reason for not going to school?",
    "hh_feel_safe":   "feel safe in your village",
    "hh_fear_reasons":"reasons for your fear?",
    "hh_relief_food": "assistance have you received so far?/Food",
    "hh_relief_nfi":  "assistance have you received so far?/Non",
    "hh_relief_water":"assistance have you received so far?/Water",
    "hh_relief_cash": "assistance have you received so far?/Cash",
    "hh_relief_none": "assistance have you received so far?/No relief",
    "hh_provider_govt":"relief assistance?/Government",
    "hh_provider_ngo":"relief assistance?/NGO",
    "hh_provider_rc": "relief assistance?/Red Cross",
    "hh_provider_un": "relief assistance?/UN",
    "hh_provider_wantok":"relief assistance?/Wantoks",
    "hh_provider_none":"relief assistance?/No one",
    "school_functioning":"schools functioning as normal",
    "school_reason":  "schools not functioning, why?",
    "school_reason_materials":"Learning and teaching materials",
    "school_reason_water":"schools not functioning, why?/No water",
    "school_reason_homes":"children are unable",
    "school_reason_building":"School facilities/building damaged",
    "school_reason_road":"unable to access school due to road",
    "school_reason_other":"schools not functioning, why?/Other",
    "school_children_affected":"number of school children affected",
    "health_functioning":"health facilities functioning",
    "health_reason":  "health facilities not functioning, why?",
    "health_reason_building":"health facilities not functioning, why?/Building",
    "health_reason_equip":"Equipment damaged",
    "health_reason_water":"health facilities not functioning, why?/No water",
    "health_reason_elec":"No electricty",
    "health_reason_med":"No medicine",
    "health_reason_road":"No access due to road",
    "health_reason_other":"health facilities not functioning, why?/Other",
    "road_condition": "condition of access roads",
    "church_condition":"condition of church",
    "wharf_condition":"condition of main wharf",
    "water_infra_condition":"communal water source",
    "bridge_condition":"condition of the bridge",
    "food_garden_damage":"Damage to Food Gardens",
    "livestock_affected":"Lifestock Affected",
    "livestock_piggery":"Livestock Affected/Piggery",
    "livestock_poultry":"Livestock Affected/Poultry",
    "livestock_cattle":"Livestock Affected/Cattle",
    "livestock_goat":"Livestock Affected/Goat",
    "cash_crops_affected":"Cash Crops Affected?",
    "cash_coconut":  "Cash Crops Affected/Coconut",
    "cash_cocoa":    "Cash Crops Affected/Cocoa",
    "cash_kava":     "Cash Crops Affected/Kava",
    "cash_vanilla":  "Cash Crops Affected/Vanilla",
    "cash_noni":     "Cash Crops Affected/Noni",
    "cash_ginger":   "Cash Crops Affected/Ginger",
    "fisheries_affected":"Fisheries Activities Affected",
    "fisheries_seaweed":"fisheries activities/Seaweed",
    "fisheries_tilapia":"fisheries activities/Tilapia",
    "crop_livestock_obs":"observation on crops and livestock",
    "svc_health":    "Access to Health Care",
    "svc_education": "Access to Education",
    "svc_water":     "Clean Water Availability",
    "svc_food":      "Food Availability",
    "svc_market":    "Access to Markets",
    "svc_cooking":   "Cooking Utensils",
    "svc_transport": "Transportation",
    "svc_fuel":      "Fuel availability",
    "svc_comms":     "Information and Communication",
    "svc_sanitation":"Sanitation facilities",
    "security_obs":  "security situation",
    "impact_comments":"impact of disaster in the village",
    "uuid":          "_uuid",
    "submission_time":"_submission_time",
}


def remap_columns(csv_path=None):
    """Read CSV header and remap C dict to match actual column positions.

    Updates the module-level ``C`` dict in-place and returns the new mapping.
    If *csv_path* is ``None``, uses the current ``IDA_PATH``.
    """
    import csv as csv_mod
    target = csv_path or IDA_PATH
    with open(target, "r", encoding="utf-8") as f:
        reader = csv_mod.reader(f, delimiter=";")
        headers = next(reader)

    new_c = {}
    missing = []
    for key, pattern in _HEADER_PATTERNS.items():
        found = None
        for idx, h in enumerate(headers, 1):
            if pattern in h:
                found = idx
                break
        if found:
            new_c[key] = found
        else:
            missing.append(key)

    if missing:
        print(f"  WARNING: {len(missing)} columns not found in CSV header:")
        for k in missing:
            print(f"    - {k}: pattern '{_HEADER_PATTERNS[k]}'")
    else:
        print(f"  All {len(new_c)} columns mapped successfully")

    C.update(new_c)
    return new_c


def download_latest():
    """Download the latest IDA CSV from KoboToolbox and return its path.

    Credentials are read from .env (KOBO_SERVER_URL, KOBO_USERNAME,
    KOBO_PASSWORD, KOBO_API_TOKEN, KOBO_ASSET_UID).
    """
    global IDA_PATH
    # Import download machinery from download_kobo (sibling script)
    import sys as _sys
    _scripts = str(BASE / "scripts")
    if _scripts not in _sys.path:
        _sys.path.insert(0, _scripts)
    from download_kobo import get_token, find_asset_uid, download_submissions_csv

    token = get_token()
    uid = find_asset_uid(token)
    csv_path = download_submissions_csv(token, uid)
    IDA_PATH = csv_path
    return csv_path

def load_ida():
    """Load the Maila IDA CSV and return list of record dicts.

    Automatically remaps column indices from the CSV header so the
    hardcoded ``C`` dict is never stale.

    Filters:
      - affected == 'Yes'
      - submission_time >= DATE_CUTOFF (discard dummy/test rows before 16 Apr)
    """
    import csv

    # Auto-remap columns from CSV header
    print(f"  CSV: {IDA_PATH.name}")
    remap_columns()

    recs = []
    skipped_date = 0
    with open(IDA_PATH, encoding="utf-8") as fh:
        reader = csv.reader(fh, delimiter=";")
        next(reader)  # skip header
        for ri, row in enumerate(reader, start=2):
            # CSV is 0-based; C dict stores 1-based XLSX indices
            aff = row[C["affected"] - 1].strip() if C["affected"] - 1 < len(row) else ""
            if aff != "Yes":
                continue

            # Date filter — use submission_time (most reliable timestamp)
            sub_raw = row[C["submission_time"] - 1].strip() if C["submission_time"] - 1 < len(row) else ""
            try:
                sub_dt = datetime.strptime(sub_raw[:10], "%Y-%m-%d")
            except (ValueError, IndexError):
                sub_dt = None
            if sub_dt is not None and sub_dt < DATE_CUTOFF:
                skipped_date += 1
                continue

            rec = {"_row": ri}
            for key, col_idx in C.items():
                csv_idx = col_idx - 1
                rec[key] = row[csv_idx].strip() if csv_idx < len(row) else ""

            # Derived fields
            rec["province_clean"] = (rec.get("province") or "").strip()
            rec["constituency_clean"] = (rec.get("constituency") or "").strip()
            rec["ward_clean"] = (rec.get("ward") or "").strip()
            rec["village_clean"] = (rec.get("village") or "").strip()

            # COD-AB P-codes
            rec["adm0_name"] = ADM0_NAME
            rec["adm0_pcode"] = ADM0_PCODE
            prov = rec["province_clean"]
            rec["adm1_pcode"] = ADM1_PCODES.get(prov, "")
            rec["adm1_name"] = prov
            # ADM2 (Constituency)
            const = rec["constituency_clean"]
            rec["adm2_name"] = const
            rec["adm2_pcode"] = ADM2_PCODES.get(const, "")
            # ADM3 (Ward)
            ward = rec["ward_clean"]
            rec["adm3_name"] = ward
            rec["adm3_pcode"] = ADM3_PCODES.get(ward, "")

            # Aggregate human impact
            rec["injured_total"] = (si(rec.get("injured_f")) or 0) + (si(rec.get("injured_m")) or 0)
            rec["missing_total"] = (si(rec.get("missing_f")) or 0) + (si(rec.get("missing_m")) or 0)
            rec["dead_total"] = (si(rec.get("dead_f")) or 0) + (si(rec.get("dead_m")) or 0)

            # Aggregate housing
            rec["h_minor"] = si(rec.get("h_minor_n")) or 0
            rec["h_moderate"] = si(rec.get("h_moderate_n")) or 0
            rec["h_significant"] = si(rec.get("h_signif_n")) or 0
            rec["h_destroyed"] = si(rec.get("h_destroyed_n")) or 0
            rec["h_total_damaged"] = rec["h_minor"] + rec["h_moderate"] + rec["h_significant"] + rec["h_destroyed"]

            # ── Household Assessment translation ──
            # HH records have data in hh_* fields instead of community fields.
            # Each HH record = 1 household, 1 house, so we translate accordingly.
            is_hh = (rec.get("assess_type") or "").strip() == "Household Assessment"
            if is_hh:
                # Population: sum age/sex breakdown
                _hh_pop_keys = [
                    "hh_f_lt1", "hh_f_1_5", "hh_f_6_14", "hh_f_15_24", "hh_f_25_59", "hh_f_60p",
                    "hh_m_lt1", "hh_m_1_5", "hh_m_6_14", "hh_m_15_24", "hh_m_25_59", "hh_m_60p",
                ]
                hh_pop = sum(si(rec.get(k)) or 0 for k in _hh_pop_keys)
                if not (si(rec.get("total_pop")) or 0):
                    rec["total_pop"] = str(hh_pop) if hh_pop else rec.get("total_pop", "")
                if not (si(rec.get("total_hh")) or 0):
                    rec["total_hh"] = "1"
                if not (si(rec.get("total_houses")) or 0):
                    rec["total_houses"] = "1"

                # Housing: map hh_house_damaged text → h_minor/h_moderate/h_significant/h_destroyed
                hh_dmg = (rec.get("hh_house_damaged") or "").strip()
                _HH_DMG_MAP = {
                    "Minor Damage": "h_minor",
                    "Moderate Damage": "h_moderate",
                    "Significant Damage": "h_significant",
                    "Completely Destroyed": "h_destroyed",
                }
                if hh_dmg in _HH_DMG_MAP and rec["h_total_damaged"] == 0:
                    rec[_HH_DMG_MAP[hh_dmg]] = 1
                    rec["h_total_damaged"] = 1

                # Kitchen: map hh_kitchen_damaged → kitchen_partial / kitchen_destroyed
                hh_kit = (rec.get("hh_kitchen_damaged") or "").strip()
                if hh_kit == "Yes Partially" and not (si(rec.get("kitchen_partial")) or 0):
                    rec["kitchen_partial"] = "1"
                elif hh_kit == "Yes Completely" and not (si(rec.get("kitchen_destroyed")) or 0):
                    rec["kitchen_destroyed"] = "1"

                # Casualties: map hh_family_injured → injured_total
                if (rec.get("hh_family_injured") or "").strip() == "Yes" and rec["injured_total"] == 0:
                    rec["injured_total"] = 1

                # Food: map hh_food_garden_impact → food_garden_damage
                _HH_FOOD_MAP = {
                    "Completely destroyed": "Destroyed",
                    "Major Damage": "Significant Damage",
                    "Minor Damage": "Minor Damage",
                    "No Damage": "No Damage",
                }
                hh_food = (rec.get("hh_food_garden_impact") or "").strip()
                if hh_food in _HH_FOOD_MAP and not (rec.get("food_garden_damage") or "").strip():
                    rec["food_garden_damage"] = _HH_FOOD_MAP[hh_food]

                # Services: map HH WASH/health/education/market fields
                if not (rec.get("svc_water") or "").strip():
                    hh_water_dmg = (rec.get("hh_water_damaged") or "").strip()
                    has_clean = (rec.get("hh_clean_water") or "").strip()
                    if hh_water_dmg == "Yes":
                        rec["svc_water"] = "Severe" if has_clean == "No" else "Moderate"
                    elif hh_water_dmg == "No":
                        rec["svc_water"] = "Low" if has_clean == "No" else "No Problem"
                    else:
                        rec["svc_water"] = "No Problem"
                if (rec.get("hh_toilet_access") or "").strip() == "No" and not (rec.get("svc_sanitation") or "").strip():
                    rec["svc_sanitation"] = "Severe"
                elif (rec.get("hh_toilet_access") or "").strip() == "Yes" and not (rec.get("svc_sanitation") or "").strip():
                    rec["svc_sanitation"] = "No Problem"

                if (rec.get("hh_family_ill") or "").strip() == "Yes" and not (rec.get("svc_health") or "").strip():
                    rec["svc_health"] = "Moderate"
                elif not (rec.get("svc_health") or "").strip():
                    rec["svc_health"] = "No Problem"

                if (rec.get("hh_school_attend") or "").strip() == "No" and not (rec.get("svc_education") or "").strip():
                    rec["svc_education"] = "Severe"
                elif not (rec.get("svc_education") or "").strip():
                    rec["svc_education"] = "No Problem"

                if (rec.get("hh_market_operating") or "").strip() == "No" and not (rec.get("svc_market") or "").strip():
                    rec["svc_market"] = "Severe"
                elif not (rec.get("svc_market") or "").strip():
                    rec["svc_market"] = "No Problem"

                hh_meals = si(rec.get("hh_meals_day")) or 0
                if hh_meals and not (rec.get("svc_food") or "").strip():
                    rec["svc_food"] = "Severe" if hh_meals <= 1 else "Moderate" if hh_meals == 2 else "No Problem"

                # Infrastructure: map hh_water_damaged → water infrastructure
                if (rec.get("hh_water_damaged") or "").strip() == "Yes" and not (rec.get("water_infra_condition") or "").strip():
                    rec["water_infra_condition"] = "Damaged and not accessible"

                # Protection: map hh_feel_safe
                if (rec.get("hh_feel_safe") or "").strip() == "No" and not (rec.get("security_obs") or "").strip():
                    reasons = (rec.get("hh_fear_reasons") or "").strip()
                    rec["security_obs"] = f"Feels unsafe: {reasons}" if reasons else "Feels unsafe"

                # Demographics: map HH age/sex to community pop fields for pyramid
                for suffix in ["lt1", "1_5", "6_14", "15_24", "25_59", "60p"]:
                    for sex, prefix in [("f", "pop_f_"), ("m", "pop_m_")]:
                        hh_key = f"hh_{sex}_{suffix}"
                        pop_key = f"{prefix}{suffix.replace('lt1', '0_5').replace('1_5', '5_10').replace('6_14', '10_20').replace('15_24', '20_40').replace('25_59', '40_60').replace('60p', '60p')}"
                        if (si(rec.get(hh_key)) or 0) and not (si(rec.get(pop_key)) or 0):
                            rec[pop_key] = rec[hh_key]

            # Evacuation centre people (sum age/sex breakdown)
            _evac_keys = [
                "evac_f_lt1", "evac_m_lt1", "evac_f_1_5", "evac_m_1_5",
                "evac_f_6_14", "evac_m_6_14", "evac_f_15_24", "evac_m_15_24",
                "evac_f_25_59", "evac_m_25_59", "evac_f_60p", "evac_m_60p",
            ]
            rec["evac_ppl"] = sum(si(rec.get(k)) or 0 for k in _evac_keys)

            # Lat/lon (prefer community GPS)
            rec["lat"] = sf(rec.get("lat_comm")) or sf(rec.get("lat_hh"))
            rec["lon"] = sf(rec.get("lon_comm")) or sf(rec.get("lon_hh"))

            # Parse date
            d = rec.get("assess_date")
            if isinstance(d, datetime):
                rec["date_parsed"] = d
            elif isinstance(d, str) and d:
                try:
                    rec["date_parsed"] = datetime.strptime(d.strip()[:10], "%Y-%m-%d")
                except ValueError:
                    rec["date_parsed"] = None
            else:
                rec["date_parsed"] = None

            recs.append(rec)

    if skipped_date:
        print(f"  Date filter: skipped {skipped_date} rows before {DATE_CUTOFF.date()}")
    return recs


def aggregate_by_ward(recs):
    """Aggregate records by ward for summary tables.

    Handles Community vs Household assessments correctly:
    - Excludes records flagged as duplicates (is_duplicate=True)
    - Population: uses community assessment figures for villages that have
      one; for HH-only villages, sums household populations
    - Damage/casualties: sums from all non-duplicate records, but avoids
      double-counting when a community record already includes figures for
      households that also submitted individually
    """
    from collections import defaultdict

    # Filter out duplicates first
    active = [r for r in recs if not r.get("is_duplicate")]

    agg = defaultdict(lambda: {
        "n": 0, "pop": 0, "hh": 0, "houses": 0,
        "injured": 0, "missing": 0, "dead": 0,
        "h_minor": 0, "h_moderate": 0, "h_significant": 0, "h_destroyed": 0,
        "kitchen_partial": 0, "kitchen_destroyed": 0,
        "constituency": "", "province": "",
        "adm2_pcode": "", "adm3_pcode": "",
        "villages": set(),
        "lats": [], "lons": [],
        "n_community": 0, "n_hh": 0,
    })

    # Group records by ward+village to handle overlap
    ward_village_recs = defaultdict(lambda: {"community": [], "hh": []})
    for r in active:
        w = r["ward_clean"]
        v = r["village_clean"]
        is_hh = "Household" in (r.get("assess_type") or "")
        if is_hh:
            ward_village_recs[(w, v)]["hh"].append(r)
        else:
            ward_village_recs[(w, v)]["community"].append(r)

    for (ward, village), groups in ward_village_recs.items():
        comm_recs = groups["community"]
        hh_recs_v = groups["hh"]

        a = agg[ward]
        a["villages"].add(village)
        if not a["constituency"] and (comm_recs or hh_recs_v):
            src = comm_recs[0] if comm_recs else hh_recs_v[0]
            a["constituency"] = src["constituency_clean"]
            a["province"] = src["province_clean"]
            a["adm2_pcode"] = src.get("adm2_pcode", "")
            a["adm3_pcode"] = src.get("adm3_pcode", "")

        # Population, households, houses:
        # If community record exists, use it (it covers the whole village).
        # Otherwise sum from HH records.
        if comm_recs:
            # Use the most recent community record for pop/hh/houses
            best_comm = comm_recs[-1]  # last = most recent by load order
            a["pop"] += si(best_comm.get("total_pop")) or 0
            a["hh"] += si(best_comm.get("total_hh")) or 0
            a["houses"] += si(best_comm.get("total_houses")) or 0
            a["n_community"] += 1
        else:
            # HH-only village: sum each household's population
            for r in hh_recs_v:
                a["pop"] += si(r.get("total_pop")) or 0
                a["hh"] += si(r.get("total_hh")) or 0
                a["houses"] += si(r.get("total_houses")) or 0

        # Damage, casualties, kitchen: use community figures if available,
        # otherwise sum from HH records. Community assessments report
        # village-wide damage totals; HH records report per-household.
        if comm_recs:
            best_comm = comm_recs[-1]
            a["injured"] += best_comm["injured_total"]
            a["missing"] += best_comm["missing_total"]
            a["dead"] += best_comm["dead_total"]
            a["h_minor"] += best_comm["h_minor"]
            a["h_moderate"] += best_comm["h_moderate"]
            a["h_significant"] += best_comm["h_significant"]
            a["h_destroyed"] += best_comm["h_destroyed"]
            a["kitchen_partial"] += si(best_comm.get("kitchen_partial")) or 0
            a["kitchen_destroyed"] += si(best_comm.get("kitchen_destroyed")) or 0
            # For HH records in the same village, only add casualties
            # NOT already captured by the community record (additive injuries
            # reported at HH level that may be unique observations)
            for r in hh_recs_v:
                # HH casualties are individual observations — add only if
                # the community record reported zero (conservative approach)
                if best_comm["injured_total"] == 0:
                    a["injured"] += r["injured_total"]
                if best_comm["missing_total"] == 0:
                    a["missing"] += r["missing_total"]
                if best_comm["dead_total"] == 0:
                    a["dead"] += r["dead_total"]
        else:
            for r in hh_recs_v:
                a["injured"] += r["injured_total"]
                a["missing"] += r["missing_total"]
                a["dead"] += r["dead_total"]
                a["h_minor"] += r["h_minor"]
                a["h_moderate"] += r["h_moderate"]
                a["h_significant"] += r["h_significant"]
                a["h_destroyed"] += r["h_destroyed"]
                a["kitchen_partial"] += si(r.get("kitchen_partial")) or 0
                a["kitchen_destroyed"] += si(r.get("kitchen_destroyed")) or 0

        # Record count and GPS from all non-dup records
        a["n"] += len(comm_recs) + len(hh_recs_v)
        a["n_hh"] += len(hh_recs_v)
        for r in comm_recs + hh_recs_v:
            if r["lat"] is not None:
                a["lats"].append(r["lat"])
            if r["lon"] is not None:
                a["lons"].append(r["lon"])

    return dict(agg)


def compute_totals(recs):
    """Compute event-wide totals from non-duplicate records.

    Uses aggregate_by_ward internally to ensure consistent Community/HH
    handling and avoid double-counting.
    """
    ward_agg = aggregate_by_ward(recs)
    totals = {
        "n": sum(a["n"] for a in ward_agg.values()),
        "pop": sum(a["pop"] for a in ward_agg.values()),
        "hh": sum(a["hh"] for a in ward_agg.values()),
        "houses": sum(a["houses"] for a in ward_agg.values()),
        "injured": sum(a["injured"] for a in ward_agg.values()),
        "missing": sum(a["missing"] for a in ward_agg.values()),
        "dead": sum(a["dead"] for a in ward_agg.values()),
        "h_minor": sum(a["h_minor"] for a in ward_agg.values()),
        "h_moderate": sum(a["h_moderate"] for a in ward_agg.values()),
        "h_significant": sum(a["h_significant"] for a in ward_agg.values()),
        "h_destroyed": sum(a["h_destroyed"] for a in ward_agg.values()),
        "kitchen_partial": sum(a["kitchen_partial"] for a in ward_agg.values()),
        "kitchen_destroyed": sum(a["kitchen_destroyed"] for a in ward_agg.values()),
    }
    totals["h_total_damaged"] = (totals["h_minor"] + totals["h_moderate"]
                                 + totals["h_significant"] + totals["h_destroyed"])
    return totals
