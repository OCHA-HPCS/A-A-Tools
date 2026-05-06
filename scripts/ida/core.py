"""Core constants, styles, helpers, and data-loading functions for IDA analysis."""

import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

BASE = Path(__file__).resolve().parent.parent.parent
IDA_PATH = BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment" / "Kobo Data" / (
    "IDA_FSM_2026-05-01-11-08-59.csv"
)
SEV_PATH = BASE / "data" / "events" / "sinlaku-fsm" / "severity" / "chuuk_severity.csv"

# Download timestamp — set by download_kobo_fsm.py when running via API,
# or read from .env tracking for manual runs.
DOWNLOAD_TS = None   # datetime or None

_CEST = timezone(timedelta(hours=2))
_NOW_CEST = datetime.now(_CEST)
_TS = _NOW_CEST.strftime("%d%m%Y-%Hh%MCEST")

OUT_PATH = (BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
            / f"IDA_Analysis_Sinlaku_{_TS}.xlsx")
GIS_OUT_PATH = (BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
                / f"IDA_GIS_Export_{_TS}.xlsx")
SEV_CSV_OUT = (BASE / "data" / "events" / "sinlaku-fsm" / "severity"
               / f"severity_Sinlaku_{_TS}.csv")
SEV_XLS_OUT = (BASE / "data" / "events" / "sinlaku-fsm" / "severity"
               / f"severity_Sinlaku_{_TS}.xlsx")

POP_CSV = BASE / "data" / "boundaries" / "fsm" / "fsm_population_adm2.csv"

# Column indices (0-based) from the KoBo CSV
C = {
    "state": 5, "municipality": 6, "village": 7, "date": 8,
    "disaster_name": 9, "disaster_type": 10, "disaster_type_other": 11,
    "hh": 38, "pop": 39, "female": 40, "male": 41,
    "sick": 53, "injured": 54, "missing": 55, "dead": 56,
    "h_ok": 65, "h_minor": 66, "h_major": 67, "h_destroyed": 68,
    "disp_hh": 69, "disp_pop": 70, "disp_f": 71, "disp_m": 72,
    "water_safe": 130, "water_cook": 133, "soap": 143,
    "food_dur": 197, "school_access": 199,
    "health_access": 203, "psycho": 204, "medicines": 205,
    "coping": 217,
    "ag_banana": 191, "ag_breadfruit": 192, "ag_coconut": 193, "ag_taro": 194,
    "ag_cassava": 195, "ag_livestock": 196, "ag_comment": 198,
    "reporter": 20, "reporter_title": 21,
    "lat": 13, "lon": 14,
    "uuid": 222,
    # S1: Means of Access
    "access_road": 25, "access_boat": 26, "access_air": 27,
    "access_foot": 28, "access_comment": 29,
    # S2: Means of Communications
    "comm_radio": 31, "comm_phone": 32, "comm_internet": 33,
    "comm_satellite": 34, "comm_other": 35,
    "comm_other_specify": 36, "comm_comment": 37,
    # S3: Demographics disaggregation
    "f_child": 43, "f_adolescent": 44, "f_adult": 45, "f_elderly": 46,
    "m_child": 48, "m_adolescent": 49, "m_adult": 50, "m_elderly": 51,
    "wellbeing_concern": 52,
    # S3.4: PWD
    "pregnant_bf": 59, "pwd_blind_deaf": 60, "pwd_immobile": 61,
    "pwd_other": 62, "pwd_other_specify": 63,
    # S3.6: Displaced disaggregation
    "disp_f_child": 74, "disp_f_adolescent": 75,
    "disp_f_adult": 76, "disp_f_elderly": 77,
    "disp_m_child": 79, "disp_m_adolescent": 80,
    "disp_m_adult": 81, "disp_m_elderly": 82,
    # S3.7: Displaced settlements
    "disp_relatives": 84, "disp_church": 85, "disp_shelter_school": 86,
    "disp_left": 87, "disp_other_shelter": 88,
    "disp_other_specify": 89, "demo_comment": 90,
    # S4: WASH detail — water source types
    "ws_shallow": 92, "ws_deep": 93, "ws_river": 94,
    "ws_piped": 95, "ws_tank": 96, "ws_other": 97,
    # S4.2: Water source damage
    "sw_ok": 100, "sw_minor": 101, "sw_major": 102, "sw_destroyed": 103,
    "dw_ok": 105, "dw_minor": 106, "dw_major": 107, "dw_destroyed": 108,
    "rw_ok": 110, "rw_minor": 111, "rw_major": 112, "rw_destroyed": 113,
    "pw_ok": 115, "pw_minor": 116, "pw_major": 117, "pw_destroyed": 118,
    "tk_ok": 120, "tk_minor": 121, "tk_major": 122, "tk_destroyed": 123,
    "ow_ok": 125, "ow_minor": 126, "ow_major": 127, "ow_destroyed": 128,
    "public_water_damaged": 129,
    "water_drink_enough": 131, "water_drink_duration": 132,
    "water_cook_enough": 134, "water_cook_duration": 135,
    "wt_no_treatment": 137, "wt_boiling": 138, "wt_filtration": 139,
    "wt_chlorination": 140, "wt_other": 141, "wt_other_specify": 142,
    "wash_comment": 144,
    # S5: Infrastructure
    "school_ok": 146, "school_minor": 147, "school_major": 148, "school_destroyed": 149,
    "govt_ok": 151, "govt_minor": 152, "govt_major": 153, "govt_destroyed": 154,
    "health_ok": 156, "health_minor": 157, "health_major": 158, "health_destroyed": 159,
    "power_ok": 161, "power_minor": 162, "power_major": 163, "power_destroyed": 164,
    "community_ok": 166, "community_minor": 167, "community_major": 168,
    "community_destroyed": 169,
    "church_ok": 171, "church_minor": 172, "church_major": 173, "church_destroyed": 174,
    "infra_other_type": 175, "infra_other_ok": 177, "infra_other_minor": 178,
    "infra_other_major": 179, "infra_other_destroyed": 180,
    "infra_comment": 181,
    # S6: Shelter
    "shelter_schools_n": 183, "shelter_schools_names": 184,
    "shelter_churches_n": 185, "shelter_churches_names": 186,
    "shelter_other_n": 187, "shelter_other_names": 188,
    "shelter_comment": 189,
    # S8: Education
    "school_access": 199, "edu_safe_resume": 200,
    "edu_resume_details": 201, "edu_comment": 202,
    # S10: Environmental
    "env_aquaculture": 208, "env_aquaculture_name": 209,
    "env_forest": 210, "env_forest_name": 211,
    "env_other": 212, "env_comment": 213,
    # S11: Security
    "security_concern": 214, "pwd_access": 215, "security_comment": 216,
    "other_comment": 218,
}

# Styles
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
CAT_FILLS = {"Sinlaku": BLU_FILL, "Other Event": YEL_FILL, "Training/Test": GRY_FILL}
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
PHASE_LABELS = {
    5: "Phase 5 \u2013 Extreme impact / critical conditions",
    4: "Phase 4 \u2013 High impact",
    3: "Phase 3 \u2013 Moderate impact",
    2: "Phase 2 \u2013 Low impact",
    1: "Phase 1 \u2013 Minimal impact / adequate conditions",
}
PHASE_DEFINITIONS = {
    5: ("Extreme impact / critical conditions: Widespread mortality or risk "
        "of death. Collapse of basic services and total inability to meet "
        "needs for survival, protection, and dignity. Near-complete destruction "
        "of housing and infrastructure; mass displacement with no prospect of "
        "return. Acute food and water deprivation; health system non-functional. "
        "Livelihood systems have collapsed; households face destitution with "
        "no remaining coping capacity."),
    4: ("High impact: Elevated mortality or risk of death. High strain on "
        "basic services and extreme inability to meet needs for survival, "
        "protection, and dignity. Severe housing destruction and large-scale "
        "displacement; significant disruption to water, sanitation, and health "
        "services. Large food consumption gaps; households resort to emergency "
        "coping strategies including asset liquidation. Livelihoods face "
        "near-complete collapse."),
    3: ("Moderate impact: Elevated deterioration of living conditions and "
        "human wellbeing. Moderate strain on basic services and moderate "
        "inability to meet needs for survival, protection, and dignity. "
        "Notable housing damage and localised displacement; water and "
        "sanitation access degraded. Food consumption gaps or minimum needs "
        "met only through accelerated depletion of livelihood assets. Health "
        "services under pressure; increased morbidity."),
    2: ("Low impact: Deterioration of living conditions with stressed basic "
        "services and borderline inability to meet basic sectoral needs. "
        "Minor housing damage; limited displacement. Households meet minimum "
        "food needs but cannot afford essential non-food expenditures without "
        "stress-level coping strategies. Basic services partially disrupted; "
        "livelihoods under stress but still functioning."),
    1: ("Minimal impact / adequate conditions: Essential basic services and "
        "ability to meet needs for survival, protection, and dignity are "
        "intact. No significant housing damage or displacement. Households "
        "meet basic food and non-food needs without atypical coping strategies. "
        "Health services functional; no excess mortality. Livelihood systems "
        "adequate; coping mechanisms are sustainable."),
}

ALIASES = {
    "piisemwar": "piis-emwar", "piis emwar": "piis-emwar",
    "piispaneu": "piis-penau", "piispenau": "piis-penau",
    "fonoton": "fono",
    "romonum": "romanum", "lekinioch": "lekinoch",
    "piherarh": "piherech", "onie": "onei", "pollowat": "polowat",
    "wonei": "onei",  # KoBo canonical: Onei (FM213)
}

VALID_STATES = {"Pohnpei", "Chuuk", "Yap", "Kosrae"}

# OSM building counts per municipality (from shapefile, grouped by ADM2_EN)
OSM_BUILDINGS_PATH = BASE / "data" / "baseline" / "buildings" / (
    "fsm_bldg_bld_py_s0_openstreetmap_pp_buildings.shp"
)

# Tiered denominator ratio bounds for housing damage calculation
# If IDA/OSM ratio is within [0.7, 1.3], IDA total is plausible → use IDA.
# Otherwise use OSM count as denominator (IDA over- or under-reported).
TIERED_RATIO_LOW = 0.7
TIERED_RATIO_HIGH = 1.3


# ── Helpers ──

def si(v):
    """Safe int conversion."""
    if v is None or v == "":
        return None
    try:
        return int(float(str(v).strip()))
    except (ValueError, TypeError):
        return None


def cell_val(row, key):
    """Get stripped value from CSV row by column key."""
    idx = C[key]
    return row[idx].strip() if idx < len(row) else ""


def hdr_row(ws, headers, row=1):
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=ci, value=h)
        c.font = HDR_FONT
        c.fill = HDR_FILL
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        c.border = THIN


def auto_w(ws, ncols, sample=25):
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


def add_table(ws, ref, name, style="TableStyleMedium9"):
    """Add an Excel Table with banded rows and autofilter."""
    tbl = Table(displayName=name, ref=ref)
    tbl.tableStyleInfo = TableStyleInfo(
        name=style, showFirstColumn=False,
        showLastColumn=False, showRowStripes=True, showColumnStripes=False,
    )
    ws.add_table(tbl)


_GEO_FALLBACK = None  # set by analyze_ida after loading all pcodes


def geo(m, pcm, fallback=None):
    """Return (pcode, region, sub_group, main_outer) for municipality."""
    info = pcm.get(m.lower())
    if not info:
        fb = fallback or _GEO_FALLBACK
        if fb:
            info = fb.get(m.lower())
    if info:
        return (info.get("pcode", ""), info.get("region", ""),
                info.get("sub_group", ""), info.get("main_outer", ""))
    return ("", "", "", "")


# ── Data loading ──

def load_ida():
    """Load IDA records, skip garbage rows, tag with category."""
    with open(IDA_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter=";")
        next(reader)  # skip header
        raw_rows = list(reader)

    recs = []
    for row in raw_rows:
        if len(row) < 12:
            continue
        state_raw = row[C["state"]].strip()
        if state_raw.title() not in VALID_STATES:
            continue  # skip garbage rows

        r = {}
        for key in C:
            r[key] = cell_val(row, key) if C[key] < len(row) else ""
        r["date_parsed"] = r["date"][:10] if r["date"] else ""
        r["state_clean"] = r["state"].strip().title()
        r["municipality_clean"] = r["municipality"].strip().title()

        dp = r["date_parsed"]
        st = r["state_clean"]
        dn = r.get("disaster_name", "").strip().lower()
        if dp.startswith("2025"):
            r["category"] = "Training/Test"
        elif (st in ("Chuuk", "Yap") and dp >= "2026-04-08") or (
            "sinlaku" in dn and dp >= "2026-04-08"
        ):
            r["category"] = "Sinlaku"
        else:
            r["category"] = "Other Event"
        recs.append(r)
    return recs


def load_pcodes():
    """Load affected municipality P-codes from severity CSV (Chuuk + IDA-covered Yap)."""
    pcodes = {}
    with open(SEV_PATH, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            n = row["adm2_name"].strip()
            pcodes[n.lower()] = {
                "pcode": row["adm2_pcode"], "name": n,
                "phase": int(row["severity_phase"]),
                "label": row["severity_label"],
                "region": row["region"],
                "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
                "pop24": si(row["population_2024_est"]),
                "pop23": si(row.get("population_2023_census", "")),
            }
    return pcodes


def load_all_pcodes():
    """Load all 75 FSM municipality P-codes from population CSV."""
    pcodes = {}
    with open(POP_CSV, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            n = row["adm2_Name"].strip()
            pcodes[n.lower()] = {
                "pcode": row["adm2_Pcode"], "name": n,
                "adm1_pcode": row["adm1_Pcode"],
                "adm1_name": row["adm1Name"],
                "main_outer": row["Main_Outer"],
                "region": row.get("Region", ""),
                "sub_group": row.get("Sub_Region", ""),
                "pop_census": si(row.get("T_TL", "")),
            }
    return pcodes


def load_osm_building_counts():
    """Load OSM building counts per municipality from shapefile.

    Returns dict: {municipality_name: building_count}.
    Used for tiered housing damage denominator selection.
    """
    if not OSM_BUILDINGS_PATH.exists():
        return {}
    try:
        import geopandas as gpd
        gdf = gpd.read_file(str(OSM_BUILDINGS_PATH))
        counts = gdf.groupby("ADM2_EN").size().to_dict()
        return counts
    except Exception:
        return {}


def match_pc(name, pcm):
    """Match municipality name to P-code: exact > alias > fuzzy."""
    n = name.strip().lower()
    if n in pcm:
        return pcm[n], "exact"
    if n in ALIASES and ALIASES[n] in pcm:
        return pcm[ALIASES[n]], "alias"
    for k in pcm:
        if n.startswith(k) or k.startswith(n):
            return pcm[k], "fuzzy"
    return None, "no_match"


def apply_quality_flags(records):
    """Apply record-level quality flags in place and return municipality counts."""
    sinlaku = [r for r in records if r["category"] == "Sinlaku"]

    seen = Counter()
    muni_counts = Counter()
    for r in sinlaku:
        seen[(r["municipality"].lower(), r["village"].lower(),
              r["date_parsed"])] += 1
        muni_key = (r.get("official") or r["municipality"]).strip().lower()
        muni_counts[muni_key] += 1

    dup_keys = {k for k, v in seen.items() if v > 1}

    for r in sinlaku:
        flags = []
        key = (r["municipality"].lower(), r["village"].lower(), r["date_parsed"])
        muni_key = (r.get("official") or r["municipality"]).strip().lower()
        pop = si(r.get("pop"))
        hh = si(r.get("hh"))
        dead = si(r.get("dead")) or 0
        disp_pop = si(r.get("disp_pop")) or 0
        disp_hh = si(r.get("disp_hh")) or 0
        female = si(r.get("female"))
        male = si(r.get("male"))
        h_ok = si(r.get("h_ok")) or 0
        h_minor = si(r.get("h_minor")) or 0
        h_major = si(r.get("h_major")) or 0
        h_destroyed = si(r.get("h_destroyed")) or 0
        houses_total = h_ok + h_minor + h_major + h_destroyed

        if key in dup_keys:
            flags.append("DUPLICATE")
        if r.get("match") == "no_match":
            flags.append("PCODE_MISMATCH")
        if r.get("match") == "fuzzy":
            flags.append("PCODE_FUZZY")
        if not r["date_parsed"]:
            flags.append("NO_DATE")
        if muni_counts[muni_key] < 2:
            flags.append("LOW_SAMPLE_SIZE")
        if pop and hh and hh > 0 and pop / hh > 15:
            flags.append("HIGH_POP_RATIO")
        if pop and dead > pop:
            flags.append("DEAD_GT_POP")
        if pop and disp_pop > pop:
            flags.append("DISP_GT_POP")
        if hh and disp_hh > hh:
            flags.append("DISP_HH_GT_HH")
        if hh and houses_total > 0 and houses_total > hh * 3:
            flags.append("HOUSES_GT_3xHH")
        if female is not None and pop and female > pop:
            flags.append("FEMALE_GT_POP")
        if male is not None and pop and male > pop:
            flags.append("MALE_GT_POP")
        if (pop and female is not None and male is not None
                and abs(pop - (female + male)) > 2):
            flags.append("GENDER_SUM_MISMATCH")
        if pop is None or hh is None:
            flags.append("MISSING_CORE_TOTALS")
        r["flags"] = "; ".join(flags)

    for r in records:
        if r["category"] != "Sinlaku":
            r["flags"] = ""

    return muni_counts
