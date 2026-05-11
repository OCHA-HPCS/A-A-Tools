"""
FSM Inter-Island Distance & Fuel Cost Analysis — Full Pipeline

Distance methodology:
  - Home-state port distances: MapAction GIS maritime routing (authoritative, all 75 municipalities)
  - Cross-state port distances: Haversine (straight-line screening, not verified maritime routes)
  - Nearest-port comparison uses mixed sources; clearly labelled per field

Integrates population 2024, IDA severity data, airport info, and exports:
  1. Excel workbook (multi-sheet) with low/mid/high fuel cost sensitivity
  2. Word report with methodology, findings, maps, and sources
"""
import pandas as pd
import math
import os
from datetime import datetime

# ============================================================
# CONSTANTS
# ============================================================
DIESEL_PRICE_PER_GAL = 6.50  # USD, marine diesel at port (2026 est.)
DIESEL_PRICE_LOW = 5.50      # USD, low estimate (sensitivity range)
DIESEL_PRICE_HIGH = 8.00     # USD, high estimate (outer island premium)

# Planning time overhead per stop (loading, anchoring, reef passage, etc.)
PORT_HANDLING_HRS = 2.0       # hours per port call (loading/offloading)
ATOLL_STOP_HRS = 1.5          # hours per atoll stop (anchoring, lighter transfer)
WEATHER_FACTOR_LOW = 1.10     # 10% overhead (calm seas)
WEATHER_FACTOR_HIGH = 1.25    # 25% overhead (rough seas, daylight-only ops)

FSM_PORTS = {
    "Weno Port":    {"lat": 7.448, "lon": 151.847, "state": "Chuuk",   "island": "Weno"},
    "Colonia Port": {"lat": 9.515, "lon": 138.130, "state": "Yap",     "island": "Yap"},
    "Pohnpei Port": {"lat": 6.985, "lon": 158.215, "state": "Pohnpei", "island": "Pohnpei"},
    "Tofol Port":   {"lat": 5.340, "lon": 162.980, "state": "Kosrae",  "island": "Kosrae"},
}

VESSELS = {
    "small": {
        "label": "Small Speedboat (25-30ft)",
        "gal_per_mi": 0.50,
        "speed_mph": 23.0,
        "max_range_mi": 200,
    },
    "medium": {
        "label": "Medium Workboat (40-65ft)",
        "gal_per_mi": 1.80,
        "speed_mph": 11.5,
        "max_range_mi": 600,
    },
    "large": {
        "label": "Large Inter-Island Vessel (100-160ft)",
        "gal_per_mi": 5.50,
        "speed_mph": 13.0,
        "max_range_mi": 1500,
    },
}

# Known FSM airports with their ADM2 municipality name
FSM_AIRPORTS = {
    "FM201": {"name": "Chuuk Intl (TKK)", "type": "international", "runway_ft": 6006},
    "FM306": {"name": "Pohnpei Intl (PNI)", "type": "international", "runway_ft": 6000},
    "FM105": {"name": "Yap Intl (YAP)", "type": "international", "runway_ft": 6000},
    "FM404": {"name": "Kosrae Intl (KSA)", "type": "international", "runway_ft": 5750},
    "FM111": {"name": "Ulithi (ULI)", "type": "airstrip", "runway_ft": 3900},
    "FM112": {"name": "Fais", "type": "airstrip", "runway_ft": 2300},
    "FM114": {"name": "Woleai (WOL)", "type": "airstrip", "runway_ft": 3500},
    "FM227": {"name": "Ta (TKA)", "type": "airstrip", "runway_ft": 3600},
    "FM218": {"name": "Losap", "type": "airstrip", "runway_ft": 2000},
    "FM308": {"name": "Pingelap", "type": "airstrip", "runway_ft": 2500},
    "FM310": {"name": "Nukuoro", "type": "airstrip", "runway_ft": 2500},
    "FM311": {"name": "Kapingamarangi", "type": "airstrip", "runway_ft": 2500},
    "FM224": {"name": "Satawan", "type": "airstrip", "runway_ft": 2400},
}


def haversine_mi(lat1, lon1, lat2, lon2):
    R = 3958.8
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    return R * 2 * math.asin(math.sqrt(a))


# ============================================================
# 1. LOAD DATA
# ============================================================
print("Loading data...")
islands = pd.read_csv("data/baseline/fsm_island_port_distances.csv")
pop = pd.read_csv("data/boundaries/fsm/fsm_population_adm2.csv")
try:
    severity = pd.read_csv("data/events/sinlaku-fsm/severity/chuuk_severity.csv",
                           encoding="utf-8-sig")
except Exception:
    severity = pd.DataFrame()

print(f"  Islands: {len(islands)} | Population: {len(pop)} | Severity: {len(severity)}")

# ============================================================
# 2. COMPUTE DISTANCES TO ALL 4 PORTS
# ============================================================
print("Computing distances to all 4 ports...")
# Cross-state port distances are haversine (straight-line screening)
for port_name, port_info in FSM_PORTS.items():
    state_key = port_info["state"][:3].lower()
    col_mi = f"dist_{state_key}_port_mi"
    col_km = f"dist_{state_key}_port_km"
    col_method = f"dist_{state_key}_method"
    islands[col_mi] = islands.apply(
        lambda r: round(haversine_mi(r["latitude"], r["longitude"],
                                     port_info["lat"], port_info["lon"]), 1),
        axis=1
    )
    islands[col_km] = round(islands[col_mi] * 1.60934, 1)
    islands[col_method] = "haversine_screening"

# Override with MapAction GIS distance for own-state port (authoritative)
for _, row in islands.iterrows():
    state = row["ADM1_NAME"]
    state_key = state[:3].lower()
    col_mi = f"dist_{state_key}_port_mi"
    mask = islands["ADM2_PCODE"] == row["ADM2_PCODE"]
    islands.loc[mask, col_mi] = row["dist_state_port_mi"]
    islands.loc[mask, f"dist_{state_key}_port_km"] = row["dist_state_port_km"]
    islands.loc[mask, f"dist_{state_key}_method"] = "MapAction_GIS"

# ============================================================
# 3. FIND NEAREST PORT BY DISTANCE (screening — cross-state uses haversine)
# ============================================================
print("Finding nearest delivery port per island...")
port_cols_mi = {
    "Weno Port":    ("dist_chu_port_mi", "dist_chu_method"),
    "Colonia Port": ("dist_yap_port_mi", "dist_yap_method"),
    "Pohnpei Port": ("dist_poh_port_mi", "dist_poh_method"),
    "Tofol Port":   ("dist_kos_port_mi", "dist_kos_method"),
}

nearest_port = []
nearest_dist_mi = []
nearest_dist_method = []
savings_vs_own_port_mi = []
savings_pct = []

for _, row in islands.iterrows():
    own_dist = row["dist_state_port_mi"]
    best_port = row["state_port"]
    best_dist = own_dist
    best_method = "MapAction_GIS"

    for pname, (pcol, mcol) in port_cols_mi.items():
        d = row[pcol]
        if d < best_dist:
            best_dist = d
            best_port = pname
            best_method = row[mcol]

    nearest_port.append(best_port)
    nearest_dist_mi.append(round(best_dist, 1))
    nearest_dist_method.append(best_method)
    saving = own_dist - best_dist
    savings_vs_own_port_mi.append(round(saving, 1))
    pct = round(saving / own_dist * 100, 1) if own_dist > 0 else 0
    savings_pct.append(pct)

islands["nearest_port"] = nearest_port
islands["nearest_dist_mi"] = nearest_dist_mi
islands["nearest_dist_km"] = round(islands["nearest_dist_mi"] * 1.60934, 1)
islands["nearest_dist_method"] = nearest_dist_method
islands["savings_vs_own_port_mi"] = savings_vs_own_port_mi
islands["savings_pct"] = savings_pct

# ============================================================
# 4. INTEGRATE POPULATION 2024 & IDA SEVERITY
# ============================================================
print("Integrating population and severity data...")
# Population join
pop_cols = pop[["adm2_Pcode", "T_TL", "T_TL_2023", "Main_Outer"]].copy()
pop_cols.columns = ["ADM2_PCODE", "pop_2024_est", "pop_2023_census", "main_outer"]
islands = islands.merge(pop_cols, on="ADM2_PCODE", how="left")

# Severity join
if len(severity) > 0:
    sev_cols = severity[["adm2_pcode", "severity_phase", "severity_label",
                          "source_type", "justification"]].copy()
    sev_cols.columns = ["ADM2_PCODE", "severity_phase", "severity_label",
                         "severity_source", "severity_justification"]
    islands = islands.merge(sev_cols, on="ADM2_PCODE", how="left")
else:
    islands["severity_phase"] = None
    islands["severity_label"] = None
    islands["severity_source"] = None
    islands["severity_justification"] = None

# ============================================================
# 5. FLAG AIRPORTS
# ============================================================
print("Flagging airports...")
islands["has_airport"] = islands["ADM2_PCODE"].apply(
    lambda x: "Yes" if x in FSM_AIRPORTS else "No"
)
islands["airport_name"] = islands["ADM2_PCODE"].apply(
    lambda x: FSM_AIRPORTS[x]["name"] if x in FSM_AIRPORTS else ""
)
islands["airport_type"] = islands["ADM2_PCODE"].apply(
    lambda x: FSM_AIRPORTS[x]["type"] if x in FSM_AIRPORTS else ""
)
islands["runway_ft"] = islands["ADM2_PCODE"].apply(
    lambda x: FSM_AIRPORTS[x]["runway_ft"] if x in FSM_AIRPORTS else None
)

# ============================================================
# 6. COMPUTE FUEL COSTS FOR NEAREST PORT (3 vessel types, 3 price scenarios)
# ============================================================
print("Computing fuel costs for nearest port...")
for vkey, v in VESSELS.items():
    dist_col = "nearest_dist_mi"
    islands[f"{vkey}_fuel_gal_oneway"] = round(islands[dist_col] * v["gal_per_mi"], 1)
    islands[f"{vkey}_fuel_L_oneway"] = round(islands[f"{vkey}_fuel_gal_oneway"] * 3.78541, 1)
    # Mid/low/high cost scenarios
    islands[f"{vkey}_cost_oneway_usd"] = round(islands[f"{vkey}_fuel_gal_oneway"] * DIESEL_PRICE_PER_GAL, 2)
    islands[f"{vkey}_cost_oneway_low"] = round(islands[f"{vkey}_fuel_gal_oneway"] * DIESEL_PRICE_LOW, 2)
    islands[f"{vkey}_cost_oneway_high"] = round(islands[f"{vkey}_fuel_gal_oneway"] * DIESEL_PRICE_HIGH, 2)
    islands[f"{vkey}_cost_roundtrip_usd"] = round(islands[f"{vkey}_cost_oneway_usd"] * 2, 2)
    # Transit time (lower bound)
    islands[f"{vkey}_transit_hrs"] = round(islands[dist_col] / v["speed_mph"], 1)
    # Planning time (with operational overhead)
    islands[f"{vkey}_planning_hrs_low"] = round(
        islands[f"{vkey}_transit_hrs"] * WEATHER_FACTOR_LOW + ATOLL_STOP_HRS + PORT_HANDLING_HRS, 1)
    islands[f"{vkey}_planning_hrs_high"] = round(
        islands[f"{vkey}_transit_hrs"] * WEATHER_FACTOR_HIGH + ATOLL_STOP_HRS + PORT_HANDLING_HRS, 1)
    islands[f"{vkey}_reachable"] = islands[dist_col].apply(
        lambda d: "Yes" if d <= v["max_range_mi"] else "No"
    )
# Keep backward-compat alias
for vkey in VESSELS:
    islands[f"{vkey}_time_hrs"] = islands[f"{vkey}_transit_hrs"]

# Also compute fuel costs from OWN state port for comparison
for vkey, v in VESSELS.items():
    islands[f"{vkey}_own_port_cost_oneway"] = round(
        islands["dist_state_port_mi"] * v["gal_per_mi"] * DIESEL_PRICE_PER_GAL, 2)
    islands[f"{vkey}_savings_usd"] = round(
        islands[f"{vkey}_own_port_cost_oneway"] - islands[f"{vkey}_cost_oneway_usd"], 2)

# ============================================================
# 7. EXPORT EXCEL
# ============================================================
print("Generating Excel workbook...")
timestamp = datetime.now().strftime("%Y%m%d-%H%M")
out_dir = "output/sinlaku-fsm/distance-and-fuel-analysis"
os.makedirs(out_dir, exist_ok=True)
excel_path = f"{out_dir}/FSM_Distance_Fuel_Analysis_{timestamp}.xlsx"

# Prepare sheets
# Sheet 1: Summary — one row per island, key columns
summary_cols = [
    "ADM2_PCODE", "ADM2_NAME", "ADM1_NAME", "main_outer",
    "latitude", "longitude",
    "pop_2024_est", "pop_2023_census",
    "severity_phase", "severity_label",
    "has_airport", "airport_name", "airport_type", "runway_ft",
    "state_port", "dist_state_port_mi",
    "dist_chu_port_mi", "dist_chu_method",
    "dist_yap_port_mi", "dist_yap_method",
    "dist_poh_port_mi", "dist_poh_method",
    "dist_kos_port_mi", "dist_kos_method",
    "nearest_port", "nearest_dist_mi", "nearest_dist_km",
    "nearest_dist_method",
    "savings_vs_own_port_mi", "savings_pct",
    "distance_source",
]
summary = islands[summary_cols].sort_values(["ADM1_NAME", "nearest_dist_mi"], ascending=[True, False])

# Sheet 2: Fuel Costs (Nearest Port) — all vessel details + low/mid/high + planning time
fuel_cols = ["ADM2_PCODE", "ADM2_NAME", "ADM1_NAME", "nearest_port", "nearest_dist_mi",
             "nearest_dist_method", "pop_2024_est", "severity_phase", "has_airport"]
for vkey in VESSELS:
    fuel_cols += [f"{vkey}_fuel_gal_oneway", f"{vkey}_fuel_L_oneway",
                  f"{vkey}_cost_oneway_low", f"{vkey}_cost_oneway_usd", f"{vkey}_cost_oneway_high",
                  f"{vkey}_cost_roundtrip_usd",
                  f"{vkey}_transit_hrs", f"{vkey}_planning_hrs_low", f"{vkey}_planning_hrs_high",
                  f"{vkey}_reachable"]
fuel_sheet = islands[fuel_cols].sort_values(["ADM1_NAME", "nearest_dist_mi"], ascending=[True, False])

# Sheet 3: Savings analysis — where alternative port screens as closer (indicative)
savings_cols = ["ADM2_PCODE", "ADM2_NAME", "ADM1_NAME",
                "state_port", "dist_state_port_mi",
                "nearest_port", "nearest_dist_mi", "nearest_dist_method",
                "savings_vs_own_port_mi", "savings_pct",
                "pop_2024_est", "severity_phase"]
for vkey in VESSELS:
    savings_cols += [f"{vkey}_own_port_cost_oneway", f"{vkey}_cost_oneway_usd", f"{vkey}_savings_usd"]
savings_df = islands[islands["savings_vs_own_port_mi"] > 0][savings_cols].sort_values(
    "savings_vs_own_port_mi", ascending=False)

# Sheet 4: Airports
airport_cols = ["ADM2_PCODE", "ADM2_NAME", "ADM1_NAME", "latitude", "longitude",
                "airport_name", "airport_type", "runway_ft",
                "pop_2024_est", "severity_phase",
                "nearest_port", "nearest_dist_mi"]
airports_df = islands[islands["has_airport"] == "Yes"][airport_cols].sort_values("ADM1_NAME")

# Sheet 5: Assumptions
assumptions = pd.DataFrame([
    {"Parameter": "Diesel Price (USD/gal)", "Value": DIESEL_PRICE_PER_GAL,
     "Source": "Numbeo FSM 2026 ($2.01/L gasoline â‰ˆ $7.61/gal); Pacific diesel estimate $5.50-$7.50",
     "Notes": "Conservative mid-range estimate for marine diesel at state port"},
    {"Parameter": "Small Speedboat consumption (gal/mi)", "Value": 0.50,
     "Source": "Pacific Maritime Safety Programme; USCG small vessel fuel surveys",
     "Notes": "25-30ft panga, 150hp outboard, ~20 knots cruise"},
    {"Parameter": "Medium Workboat consumption (gal/mi)", "Value": 1.80,
     "Source": "SPC Pacific Shipping Reports; ADB Pacific Maritime Studies",
     "Notes": "40-65ft landing craft, twin diesel 300-400hp, ~10 knots"},
    {"Parameter": "Large Vessel consumption (gal/mi)", "Value": 5.50,
     "Source": "FSM Dept of Transportation; Pacific Islands Forum shipping data",
     "Notes": "100-160ft inter-island vessel (e.g. Caroline Voyager), ~11 knots"},
    {"Parameter": "Distance source", "Value": "MapAction GIS (all 75 municipalities)",
     "Source": "MapAction GIS analysis — produced by MapAction deployed with the UNDAC team",
     "Notes": "All 75 municipalities covered; accounts for reef passages and atoll routing"},
    {"Parameter": "Population (2024 est)", "Value": "COD-AB FSM",
     "Source": "HDX Common Operational Dataset — Administrative Boundaries, 2010 Census × growth factor",
     "Notes": "Humanitarian standard population baseline"},
    {"Parameter": "Population (2023 census)", "Value": "FSM 2023 PHC",
     "Source": "FSM Statistics Division, 2023 Population & Housing Census",
     "Notes": "Most recent actual census count"},
    {"Parameter": "IDA Severity", "Value": "Phases 1-5",
     "Source": "IDA Field Assessment + Copernicus EMSR872 + SDR",
     "Notes": "Weighted 6-pillar model: Housing/Disp/WASH/Food/Health/Mortality"},
    {"Parameter": "Airport data", "Value": "ICAO/OurAirports/Wikipedia",
     "Source": "ICAO aeronautical data, OurAirports database, FSM Dept of Transport",
     "Notes": "4 international airports + 9 outer island airstrips"},
])

with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
    islands.sort_values(["ADM1_NAME", "nearest_dist_mi"], ascending=[True, False]).to_excel(
        writer, sheet_name="All Data", index=False)
    summary.to_excel(writer, sheet_name="Summary", index=False)
    fuel_sheet.to_excel(writer, sheet_name="Fuel Costs (Nearest Port)", index=False)
    savings_df.to_excel(writer, sheet_name="Alt-Port Screening", index=False)
    airports_df.to_excel(writer, sheet_name="Airports", index=False)
    assumptions.to_excel(writer, sheet_name="Assumptions & Sources", index=False)

# Now format the workbook properly
from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side, NamedStyle
from openpyxl.utils import get_column_letter

wb = load_workbook(excel_path)

# Style constants
HDR_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
HDR_FILL = PatternFill("solid", fgColor="009EDB")  # OCHA blue
DATA_FONT = Font(name="Calibri", size=9)
WRAP_ALIGN = Alignment(wrap_text=True, vertical="top")
HDR_ALIGN = Alignment(wrap_text=True, vertical="center", horizontal="center")
THIN_BORDER = Border(
    left=Side("thin", color="B0B0B0"),
    right=Side("thin", color="B0B0B0"),
    top=Side("thin", color="B0B0B0"),
    bottom=Side("thin", color="B0B0B0"),
)
BAND_FILL = PatternFill("solid", fgColor="F2F7FC")

def format_sheet(ws, freeze_row=2):
    """Apply professional formatting to a worksheet."""
    # Format headers
    for cell in ws[1]:
        cell.font = HDR_FONT
        cell.fill = HDR_FILL
        cell.alignment = HDR_ALIGN
        cell.border = THIN_BORDER
    # Format data rows with banded rows and wrap text
    for ri in range(2, ws.max_row + 1):
        for ci in range(1, ws.max_column + 1):
            cell = ws.cell(ri, ci)
            cell.font = DATA_FONT
            cell.alignment = WRAP_ALIGN
            cell.border = THIN_BORDER
            if ri % 2 == 0:
                cell.fill = BAND_FILL
    # Auto-width columns (capped at 30)
    for ci in range(1, ws.max_column + 1):
        max_len = 0
        col_letter = get_column_letter(ci)
        for ri in range(1, min(ws.max_row + 1, 50)):
            val = ws.cell(ri, ci).value
            if val:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, 10), 30)
    # Freeze top row
    ws.freeze_panes = ws.cell(freeze_row, 1)

# Apply formatting to all data sheets
for sheet_name in ["All Data", "Summary", "Fuel Costs (Nearest Port)", "Alt-Port Screening",
                   "Airports", "Assumptions & Sources"]:
    format_sheet(wb[sheet_name])

# --- Add Field Definitions sheet ---
ws_fd = wb.create_sheet("Field Definitions")
field_defs = [
    ("ADM2_PCODE", "Administrative level 2 P-code (ISO standard municipality identifier)", "All sheets"),
    ("ADM2_NAME", "Municipality name (official administrative name)", "All sheets"),
    ("ADM1_NAME", "State name (Yap, Chuuk, Pohnpei, Kosrae)", "All sheets"),
    ("main_outer", "Island classification: 'Main' (state capital island) or 'Outer' (remote island)", "Summary"),
    ("latitude", "Latitude of municipality centroid (decimal degrees, WGS84)", "Summary, Airports"),
    ("longitude", "Longitude of municipality centroid (decimal degrees, WGS84)", "Summary, Airports"),
    ("pop_2024_est", "Estimated population 2024 (COD-AB from HDX, 2010 Census × growth factor)", "Summary, Fuel Costs, Savings"),
    ("pop_2023_census", "Population count from FSM 2023 Population & Housing Census", "Summary"),
    ("severity_phase", "IDA severity phase (1-5 scale): 1=Minimal, 2=Low, 3=Moderate, 4=High, 5=Extreme", "Summary, Fuel Costs, Savings, Airports"),
    ("severity_label", "Full text label for severity phase classification", "Summary"),
    ("has_airport", "Whether municipality has an airport or airstrip (Yes/No)", "Summary, Fuel Costs"),
    ("airport_name", "ICAO/common name of airport or airstrip", "Summary, Airports"),
    ("airport_type", "Airport classification: 'international' or 'airstrip'", "Summary, Airports"),
    ("runway_ft", "Runway length in feet", "Summary, Airports"),
    ("state_port", "Administrative (home-state) port for this municipality", "Summary, Savings"),
    ("dist_state_port_mi", "Maritime distance to home-state port (statute miles) — MapAction GIS", "Summary, Savings"),
    ("dist_chu_port_mi", "Distance to Weno Port/Chuuk (statute miles) — see dist_chu_method for source", "Summary"),
    ("dist_yap_port_mi", "Distance to Colonia Port/Yap (statute miles) — see dist_yap_method for source", "Summary"),
    ("dist_poh_port_mi", "Distance to Pohnpei Port (statute miles) — see dist_poh_method for source", "Summary"),
    ("dist_kos_port_mi", "Distance to Tofol Port/Kosrae (statute miles) — see dist_kos_method for source", "Summary"),
    ("dist_*_method", "Distance method: MapAction_GIS (maritime routing) or haversine_screening (straight-line)", "Summary"),
    ("nearest_port", "Nearest port by distance (may differ from home-state port)", "Summary, Fuel Costs, Savings, Airports"),
    ("nearest_dist_mi", "Distance to nearest port (statute miles)", "Summary, Fuel Costs, Savings, Airports"),
    ("nearest_dist_km", "Distance to nearest port (kilometres)", "Summary"),
    ("nearest_dist_method", "Method used for nearest-port distance: MapAction_GIS or haversine_screening", "Summary, Fuel Costs"),
    ("savings_vs_own_port_mi", "Distance saved by routing through alternative port (miles) — indicative if haversine", "Summary, Savings"),
    ("savings_pct", "Percentage distance reduction from alternative port routing — indicative if haversine", "Summary, Savings"),
    ("distance_source", "Source of home-state port distance (MapAction_GIS for all municipalities)", "Summary"),
    ("small_fuel_gal_oneway", "Fuel required one-way by small speedboat (US gallons)", "Fuel Costs"),
    ("small_fuel_L_oneway", "Fuel required one-way by small speedboat (litres)", "Fuel Costs"),
    ("small_cost_oneway_low", "One-way fuel cost by small speedboat — low scenario (USD at $5.50/gal)", "Fuel Costs"),
    ("small_cost_oneway_usd", "One-way fuel cost by small speedboat — mid estimate (USD at $6.50/gal)", "Fuel Costs"),
    ("small_cost_oneway_high", "One-way fuel cost by small speedboat — high scenario (USD at $8.00/gal)", "Fuel Costs"),
    ("small_cost_roundtrip_usd", "Round-trip fuel cost by small speedboat — mid (USD)", "Fuel Costs"),
    ("small_transit_hrs", "Transit time one-way by small speedboat (hours at 23 mph) — lower bound", "Fuel Costs"),
    ("small_planning_hrs_low", "Planning time (calm seas): transit×1.10 + port + atoll handling", "Fuel Costs"),
    ("small_planning_hrs_high", "Planning time (rough seas): transit×1.25 + port + atoll handling", "Fuel Costs"),
    ("small_reachable", "Whether island is within small speedboat range (200 mi max)", "Fuel Costs"),
    ("medium_fuel_gal_oneway", "Fuel required one-way by medium workboat (US gallons)", "Fuel Costs"),
    ("medium_fuel_L_oneway", "Fuel required one-way by medium workboat (litres)", "Fuel Costs"),
    ("medium_cost_oneway_low", "One-way fuel cost by medium workboat — low scenario (USD at $5.50/gal)", "Fuel Costs"),
    ("medium_cost_oneway_usd", "One-way fuel cost by medium workboat — mid estimate (USD at $6.50/gal)", "Fuel Costs"),
    ("medium_cost_oneway_high", "One-way fuel cost by medium workboat — high scenario (USD at $8.00/gal)", "Fuel Costs"),
    ("medium_cost_roundtrip_usd", "Round-trip fuel cost by medium workboat — mid (USD)", "Fuel Costs"),
    ("medium_transit_hrs", "Transit time one-way by medium workboat (hours at 11.5 mph) — lower bound", "Fuel Costs"),
    ("medium_planning_hrs_low", "Planning time (calm seas): transit×1.10 + port + atoll handling", "Fuel Costs"),
    ("medium_planning_hrs_high", "Planning time (rough seas): transit×1.25 + port + atoll handling", "Fuel Costs"),
    ("medium_reachable", "Whether island is within medium workboat range (600 mi max)", "Fuel Costs"),
    ("large_fuel_gal_oneway", "Fuel required one-way by large vessel (US gallons)", "Fuel Costs"),
    ("large_fuel_L_oneway", "Fuel required one-way by large vessel (litres)", "Fuel Costs"),
    ("large_cost_oneway_low", "One-way fuel cost by large vessel — low scenario (USD at $5.50/gal)", "Fuel Costs"),
    ("large_cost_oneway_usd", "One-way fuel cost by large vessel — mid estimate (USD at $6.50/gal)", "Fuel Costs"),
    ("large_cost_oneway_high", "One-way fuel cost by large vessel — high scenario (USD at $8.00/gal)", "Fuel Costs"),
    ("large_cost_roundtrip_usd", "Round-trip fuel cost by large vessel — mid (USD)", "Fuel Costs"),
    ("large_transit_hrs", "Transit time one-way by large vessel (hours at 13 mph) — lower bound", "Fuel Costs"),
    ("large_planning_hrs_low", "Planning time (calm seas): transit×1.10 + port + atoll handling", "Fuel Costs"),
    ("large_planning_hrs_high", "Planning time (rough seas): transit×1.25 + port + atoll handling", "Fuel Costs"),
    ("large_reachable", "Whether island is within large vessel range (1500 mi max)", "Fuel Costs"),
    ("*_own_port_cost_oneway", "One-way fuel cost via home-state port (USD) — for savings comparison", "Savings"),
    ("*_savings_usd", "Fuel cost saving (USD) from routing via alternative port", "Savings"),
]
fd_headers = ["Field Name", "Definition", "Sheet(s)"]
for ci, h in enumerate(fd_headers, 1):
    c = ws_fd.cell(1, ci, h)
    c.font = HDR_FONT
    c.fill = HDR_FILL
    c.alignment = HDR_ALIGN
    c.border = THIN_BORDER
for ri, (fname, fdef, fsheet) in enumerate(field_defs, 2):
    ws_fd.cell(ri, 1, fname).font = Font(name="Consolas", size=9)
    ws_fd.cell(ri, 2, fdef).font = DATA_FONT
    ws_fd.cell(ri, 3, fsheet).font = DATA_FONT
    for ci in range(1, 4):
        ws_fd.cell(ri, ci).alignment = WRAP_ALIGN
        ws_fd.cell(ri, ci).border = THIN_BORDER
        if ri % 2 == 0:
            ws_fd.cell(ri, ci).fill = BAND_FILL
ws_fd.column_dimensions["A"].width = 28
ws_fd.column_dimensions["B"].width = 70
ws_fd.column_dimensions["C"].width = 35
ws_fd.freeze_panes = ws_fd.cell(2, 1)

# --- Add Metadata sheet ---
ws_meta = wb.create_sheet("Metadata")
meta_info = [
    ("Report Title", "FSM Inter-Island Distance & Fuel Cost Analysis"),
    ("Event", "Typhoon Sinlaku (04W) — TC-2026-000050-FSM"),
    ("Territory", "Federated States of Micronesia (FSM)"),
    ("Generated", datetime.now().strftime("%d %B %Y %H:%M")),
    ("Analysis Date", "29 April 2026"),
    ("Municipalities", "75 (all FSM: Yap 20, Chuuk 40, Pohnpei 11, Kosrae 4)"),
    ("Severity Coverage", "42 municipalities (Chuuk 40 + Yap 2 IDA-assessed: Lamotrek, Satawal)"),
    ("Distance Source", "MapAction GIS maritime routing (produced by MapAction/UNDAC team)"),
    ("Population Source", "COD-AB (HDX) — 2024 estimated + FSM 2023 Census"),
    ("Fuel Price", f"${DIESEL_PRICE_PER_GAL:.2f}/gal (sensitivity: ${DIESEL_PRICE_LOW:.2f}—${DIESEL_PRICE_HIGH:.2f})"),
    ("Vessel Types", "3 (Small Speedboat, Medium Workboat, Large Inter-Island Vessel)"),
    ("Airports", "13 (4 international + 9 outer island airstrips)"),
    ("Analysis Tool", "A-A-Tools distance & fuel cost pipeline"),
    ("Produced by", "OCHA HPCS/A&A Cell"),
    ("", ""),
    ("SHEET DESCRIPTIONS", ""),
    ("Summary", "One row per municipality with distances, population, severity, airports"),
    ("Fuel Costs (Nearest Port)", "Fuel consumption and cost estimates for 3 vessel types to nearest port"),
    ("Alt-Port Screening", "Indicative screening: islands where haversine distance to a cross-state port is shorter (pending maritime route verification)"),
    ("Airports", "Municipalities with airports/airstrips — alternative supply staging points"),
    ("Assumptions & Sources", "All model parameters, data sources, and methodology notes"),
    ("Field Definitions", "Complete data dictionary for all fields across all sheets"),
    ("Metadata", "This sheet — report provenance and methodology summary"),
]
for ri, (key, val) in enumerate(meta_info, 1):
    ck = ws_meta.cell(ri, 1, key)
    cv = ws_meta.cell(ri, 2, val)
    if key in ("", "SHEET DESCRIPTIONS"):
        ck.font = Font(name="Calibri", size=10, bold=True, color="009EDB")
        cv.font = Font(name="Calibri", size=10, bold=True, color="009EDB")
    else:
        ck.font = Font(name="Calibri", size=10, bold=True)
        cv.font = DATA_FONT
    ck.alignment = WRAP_ALIGN
    cv.alignment = WRAP_ALIGN
ws_meta.column_dimensions["A"].width = 22
ws_meta.column_dimensions["B"].width = 75

# Move Metadata and Field Definitions to end
wb.move_sheet("Field Definitions", offset=10)
wb.move_sheet("Metadata", offset=10)

wb.save(excel_path)

print(f"  Excel: {excel_path}")
print(f"    All Data: {len(islands)} rows")
print(f"    Summary: {len(summary)} rows")
print(f"    Fuel Costs: {len(fuel_sheet)} rows")
print(f"    Savings (alt port cheaper): {len(savings_df)} rows")
print(f"    Airports: {len(airports_df)} rows")

# ============================================================
# 8. GENERATE WORD REPORT (OCHA-styled, matching IDA Analysis Report)
# ============================================================
print("Generating Word report...")
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# OCHA Style constants
OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x80, 0x80, 0x80)
FONT_NAME = "Roboto"


def _set_rfonts(rpr, font_name):
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)


def _set_table_borders(table, size="4", color="B0B0B0"):
    tbl = table._tbl
    tbl_pr = tbl.tblPr if tbl.tblPr is not None else OxmlElement("w:tblPr")
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        elem = OxmlElement(f"w:{edge}")
        elem.set(qn("w:val"), "single")
        elem.set(qn("w:sz"), size)
        elem.set(qn("w:space"), "0")
        elem.set(qn("w:color"), color)
        borders.append(elem)
    tbl_pr.append(borders)


def _set_cell_shading(cell, color_hex):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color_hex)
    shading.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(shading)


def _styled_run(paragraph, text, size=Pt(10), bold=False, color=BLACK, italic=False):
    run = paragraph.add_run(text)
    run.font.name = FONT_NAME
    run.font.size = size
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = color
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)
    return run


def _add_styled_table(doc, headers, rows, col_widths=None):
    """Add a formatted table matching IDA report style."""
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    _set_table_borders(tbl)
    # Header row
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        run = p.add_run(h)
        run.font.name = FONT_NAME
        run.font.size = Pt(9)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)
        _set_cell_shading(cell, "009EDB")
    # Data rows
    for ri, row_data in enumerate(rows):
        for ci, val in enumerate(row_data):
            cell = tbl.rows[ri + 1].cells[ci]
            cell.text = ""
            p = cell.paragraphs[0]
            run = p.add_run(str(val) if val is not None else "")
            run.font.name = FONT_NAME
            run.font.size = Pt(9)
            _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)
            if ri % 2 == 1:
                _set_cell_shading(cell, "F2F7FC")
    return tbl


doc = Document()

# --- Set document defaults ---
style = doc.styles["Normal"]
style.font.name = FONT_NAME
style.font.size = Pt(10)
style.paragraph_format.space_after = Pt(4)
_set_rfonts(style.element.get_or_add_rPr(), FONT_NAME)

# Configure heading styles
for lvl, sz in [(1, 22), (2, 16), (3, 13)]:
    h_style = doc.styles[f"Heading {lvl}"]
    h_style.font.name = FONT_NAME
    h_style.font.size = Pt(sz)
    h_style.font.bold = True
    h_style.font.color.rgb = OCHA_BLUE
    _set_rfonts(h_style.element.get_or_add_rPr(), FONT_NAME)

# --- Cover Page ---
for _ in range(5):
    doc.add_paragraph()

title_p = doc.add_paragraph()
title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_styled_run(title_p, "Distance & Fuel Cost Analysis", size=Pt(28), bold=True, color=OCHA_BLUE)

doc.add_paragraph()
sub_p = doc.add_paragraph()
sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_styled_run(sub_p, "Typhoon Sinlaku (04W)", size=Pt(22), bold=True, color=BLACK)

doc.add_paragraph()
sub2 = doc.add_paragraph()
sub2.alignment = WD_ALIGN_PARAGRAPH.CENTER
_styled_run(sub2, "FSM Inter-Island Maritime Logistics Estimation", size=Pt(14), color=GREY)

doc.add_paragraph()
doc.add_paragraph()

# Cover metadata
meta_lines = [
    ("Territory:", "Federated States of Micronesia (FSM)"),
    ("Event:", "Typhoon Sinlaku (04W) \u2014 TC-2026-000050-FSM"),
    ("Analysis Date:", "29 April 2026"),
    ("Municipalities:", "75 (Yap 20, Chuuk 40, Pohnpei 11, Kosrae 4)"),
    ("Distance Source:", "MapAction GIS maritime routing (MapAction deployed with UNDAC team)"),
    ("Population:", "COD-AB (HDX) 2024 estimated + FSM 2023 Census"),
    ("Produced by:", "OCHA HPCS/A&A Cell"),
]
for label, value in meta_lines:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _styled_run(p, f"{label} ", size=Pt(11), bold=True, color=BLACK)
    _styled_run(p, value, size=Pt(11), color=GREY)

doc.add_page_break()

# --- Table of Contents ---
toc_p = doc.add_paragraph()
_styled_run(toc_p, "Table of Contents", size=Pt(16), bold=True, color=OCHA_BLUE)
toc_field = doc.add_paragraph()
run = toc_field.add_run()
fld_begin = OxmlElement("w:fldChar")
fld_begin.set(qn("w:fldCharType"), "begin")
run._element.append(fld_begin)
run2 = toc_field.add_run()
instr = OxmlElement("w:instrText")
instr.set(qn("xml:space"), "preserve")
instr.text = ' TOC \\o "1-3" \\h \\z \\u '
run2._element.append(instr)
run3 = toc_field.add_run()
fld_sep = OxmlElement("w:fldChar")
fld_sep.set(qn("w:fldCharType"), "separate")
run3._element.append(fld_sep)
run4 = toc_field.add_run("Right-click → Update Field to populate")
run4.font.color.rgb = GREY
run4.font.size = Pt(9)
run5 = toc_field.add_run()
fld_end = OxmlElement("w:fldChar")
fld_end.set(qn("w:fldCharType"), "end")
run5._element.append(fld_end)

doc.add_page_break()

# --- Executive Summary ---
doc.add_heading("1. Executive Summary", level=1)

outer_islands = islands[islands["main_outer"] == "Outer"]
sev_high = islands[islands["severity_phase"].isin([4, 5])]
alt_port = savings_df

doc.add_paragraph(
    f"This analysis estimates the fuel quantity, cost, and transit time required to deliver "
    f"humanitarian supplies by sea to all {len(islands)} FSM municipalities across the four states "
    f"(Yap, Chuuk, Pohnpei, Kosrae). It identifies the nearest main-island port for "
    f"each island \u2014 which may differ from the administrative state capital \u2014 and provides "
    f"operational planning estimates for maritime logistics."
)

# Compute some summary stats for exec summary
max_dist_island = islands.loc[islands["nearest_dist_mi"].idxmax()]
avg_outer_transit = islands[islands["main_outer"] == "Outer"]["medium_transit_hrs"].mean()

doc.add_paragraph(
    f"Key findings:\n"
    f"\u2022 {len(outer_islands)} outer islands require maritime supply delivery\n"
    f"\u2022 {len(alt_port)} islands screen as closer to a non-home-state port (indicative)\n"
    f"\u2022 Farthest island: {max_dist_island['ADM2_NAME']} ({max_dist_island['nearest_dist_mi']:.0f} mi "
    f"from {max_dist_island['nearest_port']})\n"
    f"\u2022 Average outer-island transit: {avg_outer_transit:.1f} hrs by medium workboat\n"
    f"\u2022 {len(airports_df)} islands have airports/airstrips for air resupply\n"
    f"\u2022 Estimated diesel price: ${DIESEL_PRICE_PER_GAL:.2f}/gallon "
    f"(sensitivity: ${DIESEL_PRICE_LOW:.2f}\u2014${DIESEL_PRICE_HIGH:.2f})\n"
    f"\u2022 Distance data: MapAction GIS (MapAction deployed with UNDAC team)"
)

# --- Methodology ---
doc.add_heading("2. Methodology", level=1)

doc.add_heading("2.1 Distance Computation", level=2)
doc.add_paragraph(
    "Distances use two methods, clearly labelled in the data:"
)
doc.add_paragraph("Home-state port distances (MapAction GIS — authoritative): All 75 FSM "
    "municipalities have distances to their own state port computed by MapAction using "
    "GIS maritime routing that accounts for navigation through reef passages and around "
    "atolls. This data was produced by MapAction (deployed as GIS specialists with the UNDAC team) as part of OCHA humanitarian "
    "coordination for Typhoon Sinlaku. Source field: MapAction_GIS.", style="List Bullet")
doc.add_paragraph("Cross-state port distances (haversine screening — indicative): Distances to "
    "the three non-home-state ports are computed using haversine (great-circle straight-line). "
    "These are used for screening which port is geographically nearest but have NOT been "
    "verified through maritime routing. Actual maritime distances may be 10–20% longer. "
    "Source field: haversine_screening.", style="List Bullet")
doc.add_paragraph("Maritime Route Verification: For realistic route planning, "
    "actual vessel routes may vary based on sea conditions, reef passages, and seasonal "
    "currents. Sources such as MarineTraffic AIS data, Searoutes.com, and sea-distances.org "
    "can provide additional verification of actual shipping lanes where needed.", style="List Bullet")
doc.add_paragraph(
    "The \"nearest port\" for each island is determined by the shortest distance "
    "to any of the four main-island ports, regardless of administrative state boundaries. "
    "Where an island screens as closer to a cross-state port via haversine, this is flagged "
    "as an indicative opportunity pending maritime route verification. The distance method "
    "for each comparison is recorded in the nearest_dist_method field."
)

doc.add_heading("2.2 Fuel Consumption Model", level=2)
doc.add_paragraph(
    "Three vessel types representative of Pacific island humanitarian logistics were modeled:"
)

# Vessel table
_add_styled_table(doc,
    ["Vessel Type", "Consumption\n(gal/mi)", "Speed\n(mph)", "Max Range\n(mi)",
     "Capacity\n(pax)", "Use Case"],
    [
        ["Small Speedboat (25-30ft)", "0.50", "23", "200", "6",
         "Rapid assessment, light supply"],
        ["Medium Workboat (40-65ft)", "1.80", "11.5", "600", "20",
         "Cargo delivery, evacuation"],
        ["Large Inter-Island (100-160ft)", "5.50", "13", "1,500", "100",
         "Bulk cargo, passenger ferry"],
    ])

doc.add_paragraph()

doc.add_heading("2.3 Travel Time Estimates", level=2)
doc.add_paragraph(
    "Two time metrics are provided for planning:"
)
doc.add_paragraph(
    "Transit time (lower bound): Distance \u00f7 cruise speed. Assumes continuous sailing, "
    "no stops, calm seas. Useful as a minimum possible transit.", style="List Bullet")
doc.add_paragraph(
    f"Planning time (realistic range): Transit time \u00d7 weather factor ({WEATHER_FACTOR_LOW:.0%}\u2013"
    f"{WEATHER_FACTOR_HIGH:.0%} overhead) + port handling ({PORT_HANDLING_HRS:.0f} hrs) + "
    f"atoll stop ({ATOLL_STOP_HRS:.1f} hrs). The low/high range accounts for sea state, "
    "daylight-only operations, anchoring, lighter transfer, and refuelling.", style="List Bullet")

# Build travel time reference table for representative distances
ref_distances = [50, 100, 200, 300, 500]
time_rows = []
for d in ref_distances:
    row = [f"{d}"]
    for vkey in ["small", "medium", "large"]:
        spd = VESSELS[vkey]["speed_mph"]
        transit = d / spd
        plan_low = transit * WEATHER_FACTOR_LOW + ATOLL_STOP_HRS + PORT_HANDLING_HRS
        plan_high = transit * WEATHER_FACTOR_HIGH + ATOLL_STOP_HRS + PORT_HANDLING_HRS
        if plan_high < 24:
            row.append(f"{transit:.1f} ({plan_low:.0f}\u2013{plan_high:.0f})")
        else:
            row.append(f"{transit:.0f} ({plan_low:.0f}\u2013{plan_high:.0f})")
    time_rows.append(row)
_add_styled_table(doc,
    ["Distance\n(mi)", "Small Speedboat\ntransit (plan) hrs", "Medium Workboat\ntransit (plan) hrs",
     "Large Vessel\ntransit (plan) hrs"],
    time_rows)

doc.add_paragraph()
doc.add_paragraph(
    "Note: The farthest Chuuk outer island (Satowan) is ~195 mi from Weno Port \u2014 "
    "approximately 8.5 hours transit by speedboat, 17 hours by medium workboat, or 15 hours by "
    "large inter-island vessel (one way). Planning time adds 3.5 hrs minimum for "
    "port handling and atoll stop, plus 10\u201325% weather/operational overhead."
)
doc.add_paragraph(
    "Distance methodology note: Home-state port distances are from MapAction GIS maritime "
    "routing. Cross-state comparisons use haversine (straight-line screening); actual maritime "
    "routes may be 10\u201320% longer. The nearest_dist_method field in the data identifies which "
    "method applies to each island\u2019s nearest-port calculation."
)

doc.add_heading("2.4 Fuel Pricing", level=2)
doc.add_paragraph(
    f"Marine diesel price is estimated at ${DIESEL_PRICE_PER_GAL:.2f}/US gallon at state port "
    f"(sensitivity range: ${DIESEL_PRICE_LOW:.2f}—${DIESEL_PRICE_HIGH:.2f}/gal), "
    f"based on:\n"
    f"• Numbeo cost-of-living data for FSM (2026): gasoline at ~$2.01/liter ($7.61/gal)\n"
    f"• Pacific island diesel typically 10—15% below gasoline price\n"
    f"• Range across FSM states: $5.50—$7.50/gal depending on supply chain and state\n"
    f"• Outer island premium: fuel transported to outer islands typically costs 15—30% more\n"
    f"• UNDAC Chuuk debrief (24 April 2026): notes fuel pricing concerns due to "
    f"Vital fuel provider not accepting government price cap\n\n"
    f"Note: No verified state-level diesel retail prices were available online as of April 2026 "
    f"(FSM Statistics Division website non-functional, GlobalPetrolPrices data stale from 2017). "
    f"World average diesel price is $1.56/L ($5.90/gal) as of 27 April 2026 (globalpetrolprices.com). "
    f"The estimate of ${DIESEL_PRICE_PER_GAL:.2f}/gal accounts for Pacific island transport premiums. "
    f"All cost estimates scale linearly with price."
)

doc.add_heading("2.5 Population Data", level=2)
doc.add_paragraph(
    "Two population sources are integrated:\n"
    "• 2024 Estimated: COD-AB (Common Operational Dataset — Administrative Boundaries) from HDX, "
    "based on FSM 2010 Census with growth factor (×1.009) — standard humanitarian baseline\n"
    "• 2023 Census: FSM 2023 Population and Housing Census (most recent actual count)"
)

doc.add_heading("2.6 IDA Severity Classification", level=2)
doc.add_paragraph(
    "Severity phases (1-5) are assigned using the IDA weighted severity model. "
    "Coverage: Chuuk State (40 municipalities) and 2 Yap State municipalities "
    "with IDA field assessment (Lamotrek, Satawal) — total 42 municipalities. "
    "The remaining Yap municipalities and all of Pohnpei/Kosrae were not "
    "significantly affected by Typhoon Sinlaku or do not yet have IDA data. "
    "For the detailed severity methodology, see the IDA Analysis Report."
)

doc.add_heading("2.7 Airport Data", level=2)
doc.add_paragraph(
    "Airport locations were compiled from ICAO aeronautical data, the OurAirports database, "
    "and the FSM Department of Transportation. FSM has 4 international airports (one per state) "
    f"and {len([a for a in FSM_AIRPORTS.values() if a['type'] == 'airstrip'])} outer island "
    "airstrips. Islands with airports may be candidates for air resupply as an alternative "
    "to maritime delivery, particularly for urgent medical supplies or when seas are impassable."
)

# --- Mermaid Methodology Diagram (as text + description) ---
doc.add_heading("2.8 Analysis Workflow", level=2)
doc.add_paragraph(
    "The following diagram illustrates the data flow and analysis pipeline:"
)

# Render analysis workflow diagram using matplotlib — LANDSCAPE orientation, compact
import tempfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

mermaid_png_path = os.path.join(tempfile.gettempdir(), "fuel_analysis_flow.png")

fig, ax = plt.subplots(figsize=(9, 5.5))
ax.set_xlim(0, 10)
ax.set_ylim(0, 7)
ax.axis("off")
fig.patch.set_facecolor("white")

# Colour palette
c_input = "#4A90D9"    # blue — input data
c_process = "#5B9A4D"  # green — processing
c_output = "#D4A843"   # gold — output

def draw_box(x, y, w, h, text, color, fontsize=7.5):
    box = mpatches.FancyBboxPatch((x - w/2, y - h/2), w, h,
        boxstyle="round,pad=0.12", facecolor=color, edgecolor="#333333",
        linewidth=1.2, alpha=0.9)
    ax.add_patch(box)
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize,
            fontweight="bold", color="white")

def draw_arrow(x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.3))

# Left column — Input data
draw_box(1.5, 6.0, 2.4, 0.55, "MapAction GIS\n75 municipalities", c_input)
draw_box(1.5, 4.8, 2.4, 0.55, "Population Data\n2024 est + 2023 census", c_input)
draw_box(1.5, 3.6, 2.4, 0.55, "IDA Severity\nChuuk + Yap (42 munis)", c_input)
draw_box(1.5, 2.4, 2.4, 0.55, "Airport Registry\n13 airports/strips", c_input)

# Center column — Processing
draw_box(5.0, 6.0, 2.6, 0.55, "Maritime Distance\nto 4 FSM Ports", c_process)
draw_box(5.0, 4.8, 2.6, 0.55, "Find nearest port\nper island", c_process)
draw_box(5.0, 3.6, 2.6, 0.55, "Fuel Consumption Model\n3 vessel types", c_process)
draw_box(5.0, 2.4, 2.6, 0.55, "Cost Estimate\n$6.50/gal ± sensitivity", c_process)
draw_box(5.0, 1.2, 2.6, 0.55, "Integrated Analysis\n& Priority Matrix", c_process)

# Right column — Outputs
draw_box(8.5, 6.0, 2.3, 0.55, "Excel Workbook\n5 sheets", c_output)
draw_box(8.5, 4.8, 2.3, 0.55, "Word Report\nmethodology + findings", c_output)
draw_box(8.5, 3.6, 2.3, 0.55, "Distance Map\nport connections", c_output)

# Arrows: Input → Processing
draw_arrow(2.7, 6.0, 3.7, 6.0)
draw_arrow(2.7, 4.8, 3.7, 4.8)
draw_arrow(2.7, 3.6, 3.7, 3.6)
draw_arrow(2.7, 2.4, 3.7, 2.4)

# Arrows: Processing vertical flow
draw_arrow(5.0, 5.7, 5.0, 5.1)
draw_arrow(5.0, 4.5, 5.0, 3.9)
draw_arrow(5.0, 3.3, 5.0, 2.7)
draw_arrow(5.0, 2.1, 5.0, 1.5)

# Arrows: Processing → Outputs
draw_arrow(6.3, 1.4, 7.4, 3.4)
draw_arrow(6.3, 1.3, 7.4, 4.6)
draw_arrow(6.3, 1.2, 7.4, 5.8)

# Legend
ax.text(0.3, 0.4, "Input Data", fontsize=7, color=c_input, fontweight="bold")
ax.text(3.0, 0.4, "Processing", fontsize=7, color=c_process, fontweight="bold")
ax.text(5.7, 0.4, "Outputs", fontsize=7, color=c_output, fontweight="bold")

ax.set_title("Analysis Workflow — FSM Inter-Island Distance & Fuel Cost Pipeline",
             fontsize=10, fontweight="bold", pad=8)

plt.tight_layout()
fig.savefig(mermaid_png_path, dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig)

doc.add_picture(mermaid_png_path, width=Inches(5.5))
last_paragraph = doc.paragraphs[-1]
last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("Figure 1: Analysis Workflow")
run.font.size = Pt(9)
run.font.italic = True
run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
print("  Workflow diagram rendered as PNG image")

# --- DISTANCE MAP — Similar to MapAction style ---
doc.add_page_break()
doc.add_heading("2.9 Maritime Distance Map — Chuuk Outer Islands", level=2)
doc.add_paragraph(
    "The following map shows maritime distances from Weno Port (Port of Chuuk State) "
    "to the outer islands, based on MapAction GIS routing data. Labels show island name, "
    "population, and distance in kilometres."
)

# Generate the distance map
map_png_path = os.path.join(tempfile.gettempdir(), "fuel_distance_map.png")

# Get Chuuk outer islands for the map (like MapAction reference)
chuuk_islands = islands[islands["ADM1_NAME"] == "Chuuk"].copy()
chuuk_outer_map = chuuk_islands[chuuk_islands["dist_state_port_mi"] > 15].copy()
chuuk_outer_map = chuuk_outer_map.sort_values("dist_state_port_km", ascending=False)

# Port location
weno_lat, weno_lon = 7.448, 151.847

fig, (ax_map, ax_bar) = plt.subplots(1, 2, figsize=(12, 7),
    gridspec_kw={"width_ratios": [2.2, 1]})
fig.patch.set_facecolor("white")

# LEFT: Map with lines from Weno to each island
ax_map.set_facecolor("#f0f8ff")
ax_map.set_xlim(148.0, 155.5)
ax_map.set_ylim(3.5, 10.5)
ax_map.set_aspect("equal")

# Plot Weno port
ax_map.scatter([weno_lon], [weno_lat], s=120, c="#1a5276", marker="s", zorder=5)
ax_map.annotate("Weno Port\n(Port of Chuuk State)", (weno_lon, weno_lat),
    xytext=(weno_lon + 0.15, weno_lat - 0.4), fontsize=7, fontweight="bold",
    color="#1a5276")

# Plot lines and islands
try:
    from adjustText import adjust_text
    _has_adjust_text = True
except ImportError:
    _has_adjust_text = False
texts_map = []
for _, row in chuuk_outer_map.iterrows():
    lat, lon = row["latitude"], row["longitude"]
    dist_km = row["dist_state_port_km"]
    pop_val = int(row["pop_2024_est"]) if pd.notna(row.get("pop_2024_est")) else 0
    name = row["ADM2_NAME"]

    # Line from Weno to island
    ax_map.plot([weno_lon, lon], [weno_lat, lat], color="#c0392b", linewidth=0.8,
                alpha=0.6, zorder=2)
    # Island point
    ax_map.scatter([lon], [lat], s=30, c="#e74c3c", edgecolor="white",
                   linewidth=0.5, zorder=4)
    # Label (deconflicted below if adjustText available)
    label = f"{name} - {pop_val} - {dist_km:.1f} Km"
    if _has_adjust_text:
        t = ax_map.text(lon, lat, label, fontsize=5.5, color="#2c3e50",
                        fontweight="medium", zorder=6)
        texts_map.append(t)
    else:
        ax_map.annotate(label, (lon, lat), xytext=(5, 3),
            textcoords="offset points", fontsize=5.5, color="#2c3e50",
            fontweight="medium")

# Deconflict overlapping labels (graceful fallback if adjustText unavailable)
if _has_adjust_text and texts_map:
    adjust_text(texts_map, ax=ax_map, arrowprops=dict(arrowstyle="-", color="#999999",
        lw=0.4), expand_points=(1.8, 1.8), force_points=(0.5, 0.5),
        force_text=(0.3, 0.3), only_move={"points": "xy", "texts": "xy"})

# Grid and axes
ax_map.grid(True, alpha=0.2, linestyle="--")
ax_map.set_xlabel("Longitude", fontsize=8)
ax_map.set_ylabel("Latitude", fontsize=8)
ax_map.tick_params(labelsize=7)
ax_map.set_title("Distances from Weno Port to Chuuk Outer Islands",
    fontsize=10, fontweight="bold", pad=8)

# Add legend
from matplotlib.lines import Line2D
legend_elements = [
    Line2D([0], [0], marker="s", color="w", markerfacecolor="#1a5276",
           markersize=8, label="Port"),
    Line2D([0], [0], marker="o", color="w", markerfacecolor="#e74c3c",
           markersize=6, label="Outer Island"),
    Line2D([0], [0], color="#c0392b", linewidth=1, alpha=0.6,
           label="Maritime Route"),
]
ax_map.legend(handles=legend_elements, loc="lower left", fontsize=7,
    framealpha=0.9)

# Add data source note
ax_map.text(0.02, -0.06, "Data: MapAction GIS Maritime Distances (MapAction/UNDAC team, 24/04/2026)\n"
    "Labels: Island - Population (COD-AB 2024) - Distance (Km)",
    transform=ax_map.transAxes, fontsize=6, color="#666666", style="italic")

# RIGHT: Horizontal bar chart of distances
bar_data = chuuk_outer_map[["ADM2_NAME", "dist_state_port_km"]].head(25)
bars = ax_bar.barh(range(len(bar_data)), bar_data["dist_state_port_km"].values,
    color="#4a90d9", edgecolor="white", linewidth=0.5, height=0.7)
ax_bar.set_yticks(range(len(bar_data)))
ax_bar.set_yticklabels(bar_data["ADM2_NAME"].values, fontsize=7)
ax_bar.invert_yaxis()
ax_bar.set_xlabel("Distance from Weno Port (Km)", fontsize=8)
ax_bar.set_title("Distances (Km)", fontsize=9, fontweight="bold")
ax_bar.tick_params(labelsize=7)

# Add value labels on bars
for i, (bar, val) in enumerate(zip(bars, bar_data["dist_state_port_km"].values)):
    ax_bar.text(val + 2, i, f"{val:.0f}", va="center", fontsize=6, color="#333")

ax_bar.grid(True, axis="x", alpha=0.3, linestyle="--")
ax_bar.set_axisbelow(True)

plt.tight_layout()
fig.savefig(map_png_path, dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig)

doc.add_picture(map_png_path, width=Inches(6.2))
last_paragraph = doc.paragraphs[-1]
last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("Figure 2: Maritime Distances from Weno Port to Chuuk Outer Islands")
run.font.size = Pt(9)
run.font.italic = True
run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
print("  Distance map rendered as PNG image")

# --- SECOND MAP: All 4 ports overview ---
doc.add_page_break()
doc.add_heading("2.10 FSM Four-Port Distance Overview", level=2)
doc.add_paragraph(
    "This map shows all 75 FSM municipalities and their connections to the four "
    "main-island ports. Each island is coloured by its nearest port by distance, "
    "highlighting alternative routing opportunities."
)

map4_png_path = os.path.join(tempfile.gettempdir(), "fuel_4port_map.png")

fig, ax4 = plt.subplots(figsize=(16, 10))
fig.patch.set_facecolor("white")
ax4.set_facecolor("#f0f8ff")
ax4.set_xlim(136.0, 165.0)
ax4.set_ylim(2.5, 11.5)
ax4.set_aspect("equal")

# Port colours
port_colors = {
    "Weno Port": "#e74c3c",
    "Colonia Port": "#27ae60",
    "Pohnpei Port": "#2980b9",
    "Tofol Port": "#8e44ad",
}

# Plot ports
port_offsets = {
    "Weno Port": (0.3, -0.6),
    "Colonia Port": (0.3, -0.6),
    "Pohnpei Port": (0.3, -0.6),
    "Tofol Port": (0.3, -0.6),
}
for pname, pinfo in FSM_PORTS.items():
    ax4.scatter([pinfo["lon"]], [pinfo["lat"]], s=150, c=port_colors[pname],
        marker="s", zorder=5, edgecolor="white", linewidth=1.5)
    ox, oy = port_offsets[pname]
    ax4.annotate(f"{pname}\n({pinfo['state']})", (pinfo["lon"], pinfo["lat"]),
        xytext=(pinfo["lon"] + ox, pinfo["lat"] + oy), fontsize=8,
        fontweight="bold", color=port_colors[pname], ha="center")

# Plot islands connected to their nearest port
texts_4port = []
for _, row in islands.iterrows():
    lat, lon = row["latitude"], row["longitude"]
    cp = row["nearest_port"]
    pinfo = FSM_PORTS[cp]
    color = port_colors[cp]

    # Line to nearest port
    ax4.plot([pinfo["lon"], lon], [pinfo["lat"], lat], color=color,
             linewidth=0.4, alpha=0.4, zorder=2)
    # Island dot
    ax4.scatter([lon], [lat], s=20, c=color, edgecolor="white",
                linewidth=0.3, zorder=4, alpha=0.8)
    # Island label
    if _has_adjust_text:
        t = ax4.text(lon, lat, row["ADM2_NAME"], fontsize=5, color="#333333",
                     zorder=7, ha="left", va="bottom")
        texts_4port.append(t)
    else:
        ax4.annotate(row["ADM2_NAME"], (lon, lat), xytext=(3, 2),
            textcoords="offset points", fontsize=5, color="#333333")

# Deconflict island labels if adjustText available
if _has_adjust_text and texts_4port:
    adjust_text(texts_4port, ax=ax4,
        arrowprops=dict(arrowstyle="-", color="#aaaaaa", lw=0.3),
        expand_points=(1.5, 1.5), force_points=(0.4, 0.4),
        force_text=(0.2, 0.2), only_move={"points": "xy", "texts": "xy"},
        fontsize=5)

# Highlight alternative routing (different state)
alt_routing = islands[islands["savings_vs_own_port_mi"] > 0]
for _, row in alt_routing.iterrows():
    lat, lon = row["latitude"], row["longitude"]
    ax4.scatter([lon], [lat], s=60, facecolors="none", edgecolors="#f39c12",
                linewidth=1.5, zorder=6)

# Legend
from matplotlib.patches import Patch
legend_elements = [
    Patch(facecolor=port_colors["Weno Port"], label="\u2192 Weno (Chuuk)"),
    Patch(facecolor=port_colors["Colonia Port"], label="\u2192 Colonia (Yap)"),
    Patch(facecolor=port_colors["Pohnpei Port"], label="\u2192 Pohnpei"),
    Patch(facecolor=port_colors["Tofol Port"], label="\u2192 Tofol (Kosrae)"),
    Line2D([0], [0], marker="o", color="w", markerfacecolor="none",
           markeredgecolor="#f39c12", markersize=8, markeredgewidth=1.5,
           label="Alt. port routing"),
]
ax4.legend(handles=legend_elements, loc="lower right", fontsize=8,
    framealpha=0.9, title="Nearest Port", title_fontsize=9)

ax4.grid(True, alpha=0.15, linestyle="--")
ax4.set_xlabel("Longitude", fontsize=9)
ax4.set_ylabel("Latitude", fontsize=9)
ax4.tick_params(labelsize=8)
ax4.set_title("FSM \u2014 All Islands Connected to Nearest Port (MapAction/UNDAC Distances)",
    fontsize=12, fontweight="bold", pad=10)
ax4.text(0.02, -0.06, "Data: MapAction GIS Maritime Distances (MapAction/UNDAC) | Population: COD-AB 2024 (HDX)\n"
    "Orange circles: islands closer to a port in a different state (cross-state routing opportunity)",
    transform=ax4.transAxes, fontsize=7, color="#666666", style="italic")

plt.tight_layout()
fig.savefig(map4_png_path, dpi=180, bbox_inches="tight", facecolor="white")
plt.close(fig)

doc.add_picture(map4_png_path, width=Inches(7.0))
last_paragraph = doc.paragraphs[-1]
last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("Figure 3: All FSM Municipalities — Colour-Coded by Nearest Port")
run.font.size = Pt(9)
run.font.italic = True
run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
print("  4-port overview map rendered as PNG image")

doc.add_paragraph()

# --- Findings ---
doc.add_heading("3. Key Findings", level=1)

doc.add_heading("3.1 Alternative Port Routing Opportunities", level=2)
if len(alt_port) > 0:
    doc.add_paragraph(
        f"{len(alt_port)} islands screen as geographically closer to a port in a different state "
        f"than their own administrative capital. These are indicative results based on haversine "
        f"screening (actual maritime routes may differ by 10\u201320%):"
    )
    # Table of top savings
    n_show = min(15, len(alt_port))
    alt_rows = []
    for _, row in alt_port.head(n_show).iterrows():
        med_transit = row["nearest_dist_mi"] / VESSELS["medium"]["speed_mph"]
        med_plan_hi = med_transit * WEATHER_FACTOR_HIGH + ATOLL_STOP_HRS + PORT_HANDLING_HRS
        alt_rows.append([
            str(row["ADM2_NAME"]), str(row["ADM1_NAME"]),
            f"{row['dist_state_port_mi']:.0f}", str(row["nearest_port"]),
            f"{row['nearest_dist_mi']:.0f}", f"{row['savings_vs_own_port_mi']:.0f}",
            f"{row['savings_pct']:.0f}%",
            f"{med_transit:.1f} ({med_plan_hi:.0f})",
        ])
    _add_styled_table(doc,
        ["Island", "State", "Own Port\n(mi)", "Nearest Port", "Dist\n(mi)",
         "Saving\n(mi)", "Saving\n(%)", "Med. Transit\n(plan) hrs"],
        alt_rows)
else:
    doc.add_paragraph("No islands found where an alternative port is closer.")

doc.add_paragraph()

doc.add_heading("3.2 High-Severity Islands \u2014 Fuel Cost & Transit Time", level=2)
if len(sev_high) > 0:
    doc.add_paragraph(
        f"{len(sev_high)} municipalities classified Phase 4\u20145 require priority supply delivery. "
        f"Transit and planning times are shown for medium workboat (the most common humanitarian "
        f"delivery vessel in FSM):"
    )
    sev_high_sorted = sev_high.sort_values("severity_phase", ascending=False)
    sev_rows = []
    for _, row in sev_high_sorted.iterrows():
        med_transit = row["nearest_dist_mi"] / VESSELS["medium"]["speed_mph"]
        med_plan_lo = med_transit * WEATHER_FACTOR_LOW + ATOLL_STOP_HRS + PORT_HANDLING_HRS
        med_plan_hi = med_transit * WEATHER_FACTOR_HIGH + ATOLL_STOP_HRS + PORT_HANDLING_HRS
        sev_rows.append([
            str(row["ADM2_NAME"]),
            str(int(row["severity_phase"])),
            f"{int(row.get('pop_2024_est', 0)):,}" if pd.notna(row.get("pop_2024_est")) else "N/A",
            str(row["nearest_port"]),
            f"{row['nearest_dist_mi']:.0f}",
            f"{med_transit:.1f}",
            f"{med_plan_lo:.0f}\u2013{med_plan_hi:.0f}",
            f"${row['medium_cost_oneway_usd']:,.0f}",
            f"${row['medium_cost_roundtrip_usd']:,.0f}",
            "\u2708" if row["has_airport"] == "Yes" else "\u2014",
        ])
    _add_styled_table(doc,
        ["Island", "Phase", "Pop\n(2024)", "Nearest\nPort", "Dist\n(mi)",
         "Transit\n(hrs)", "Plan\n(hrs)", "One-way\n(USD)", "RT\n(USD)", "Air"],
        sev_rows)
else:
    doc.add_paragraph("No Phase 4-5 municipalities identified.")

doc.add_paragraph()

doc.add_heading("3.3 Islands with Airports", level=2)
doc.add_paragraph(
    f"{len(airports_df)} islands have airports or airstrips that could serve as "
    f"alternative supply points or staging areas for further distribution:"
)
air_rows = []
for _, row in airports_df.iterrows():
    air_rows.append([
        str(row["ADM2_NAME"]), str(row["ADM1_NAME"]),
        str(row["airport_name"]), str(row["airport_type"]),
        f"{int(row['runway_ft']):,}" if pd.notna(row["runway_ft"]) else "—",
        f"Phase {int(row['severity_phase'])}" if pd.notna(row.get("severity_phase")) else "N/A",
    ])
_add_styled_table(doc,
    ["Island", "State", "Airport", "Type", "Runway (ft)", "Severity"],
    air_rows)

doc.add_paragraph()

doc.add_heading("3.4 Total Fuel Requirements \u2014 Chuuk Outer Islands", level=2)
chuuk_outer = islands[(islands["ADM1_NAME"] == "Chuuk") & (islands["dist_state_port_mi"] > 30)]
doc.add_paragraph(
    f"A full supply run to all {len(chuuk_outer)} Chuuk outer islands (roundtrip from Weno):"
)
fuel_rows = []
for vkey, v in VESSELS.items():
    total_gal = chuuk_outer[f"{vkey}_fuel_gal_oneway"].sum() * 2
    total_L = round(total_gal * 3.78541, 0)
    total_cost = chuuk_outer[f"{vkey}_cost_oneway_usd"].sum() * 2
    total_transit = chuuk_outer[f"{vkey}_transit_hrs"].sum() * 2
    fuel_rows.append([v["label"], f"{total_gal:,.0f}", f"{total_L:,.0f}",
                      f"${total_cost:,.0f}", f"{total_transit:,.0f}"])
_add_styled_table(doc,
    ["Vessel Type", "Total Fuel\n(gal RT)", "Total Fuel\n(L RT)", "Total Cost\n(USD RT)",
     "Total Transit\n(hrs RT)"],
    fuel_rows)

doc.add_paragraph()

# --- 3.5 State-by-State Summary ---
doc.add_heading("3.5 State-by-State Supply Logistics Summary", level=2)
doc.add_paragraph(
    "Summary of maritime logistics requirements by state (medium workboat, mid-price scenario):"
)
state_rows = []
for state in ["Chuuk", "Yap", "Pohnpei", "Kosrae"]:
    st_df = islands[islands["ADM1_NAME"] == state]
    st_outer = st_df[st_df["main_outer"] == "Outer"]
    avg_dist = st_df["nearest_dist_mi"].mean()
    max_dist = st_df["nearest_dist_mi"].max()
    total_pop = st_df["pop_2024_est"].sum()
    total_cost_rt = st_df["medium_cost_roundtrip_usd"].sum()
    n_airports = st_df[st_df["has_airport"] == "Yes"].shape[0]
    avg_transit = st_df["medium_transit_hrs"].mean()
    state_rows.append([
        state, f"{len(st_df)}", f"{len(st_outer)}",
        f"{int(total_pop):,}", f"{avg_dist:.0f}", f"{max_dist:.0f}",
        f"{avg_transit:.1f}", f"${total_cost_rt:,.0f}", f"{n_airports}",
    ])
_add_styled_table(doc,
    ["State", "Munis", "Outer\nIslands", "Pop\n(2024)", "Avg Dist\n(mi)",
     "Max Dist\n(mi)", "Avg Transit\n(hrs)", "Total RT\nCost (USD)", "Airports"],
    state_rows)

doc.add_paragraph()

# --- 3.6 Fuel Cost Comparison Chart ---
doc.add_heading("3.6 Fuel Cost Distribution by State", level=2)
doc.add_paragraph(
    "The following chart compares one-way fuel cost (medium workboat) across all municipalities, "
    "grouped by state. This illustrates the logistical challenge of serving remote outer islands."
)

# Generate fuel cost chart
cost_chart_path = os.path.join(tempfile.gettempdir(), "fuel_cost_chart.png")
fig, (ax_box, ax_total) = plt.subplots(1, 2, figsize=(10, 5))
fig.patch.set_facecolor("white")

# Box plot of one-way fuel costs by state
state_order = ["Yap", "Chuuk", "Pohnpei", "Kosrae"]
state_colors = ["#27ae60", "#e74c3c", "#2980b9", "#8e44ad"]
box_data = [islands[islands["ADM1_NAME"] == s]["medium_cost_oneway_usd"].dropna().values
            for s in state_order]
bp = ax_box.boxplot(box_data, tick_labels=state_order, patch_artist=True, widths=0.6)
for patch, color in zip(bp["boxes"], state_colors):
    patch.set_facecolor(color)
    patch.set_alpha(0.7)
ax_box.set_ylabel("One-way Fuel Cost (USD)", fontsize=9)
ax_box.set_title("Cost Distribution by State\n(Medium Workboat, $6.50/gal)", fontsize=10, fontweight="bold")
ax_box.grid(True, axis="y", alpha=0.3, linestyle="--")
ax_box.set_axisbelow(True)
ax_box.tick_params(labelsize=8)

# Bar chart of total roundtrip costs by state
state_totals = [islands[islands["ADM1_NAME"] == s]["medium_cost_roundtrip_usd"].sum()
                for s in state_order]
bars = ax_total.bar(state_order, state_totals, color=state_colors, alpha=0.8, edgecolor="white")
for bar, val in zip(bars, state_totals):
    ax_total.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 200,
                  f"${val:,.0f}", ha="center", fontsize=8, fontweight="bold")
ax_total.set_ylabel("Total Roundtrip Cost (USD)", fontsize=9)
ax_total.set_title("Total Fuel Cost to Serve Each Island Once (RT)\n(Medium Workboat, $6.50/gal)", fontsize=10, fontweight="bold")
ax_total.grid(True, axis="y", alpha=0.3, linestyle="--")
ax_total.set_axisbelow(True)
ax_total.tick_params(labelsize=8)

plt.tight_layout()
fig.savefig(cost_chart_path, dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig)

doc.add_picture(cost_chart_path, width=Inches(6.0))
last_paragraph = doc.paragraphs[-1]
last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("Figure 4: Fuel Cost Distribution and Total by State (Medium Workboat)")
run.font.size = Pt(9)
run.font.italic = True
run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
print("  Fuel cost chart rendered as PNG image")

doc.add_paragraph()

# --- 3.7 Transit Time Analysis ---
doc.add_heading("3.7 Transit Time Summary", level=2)
doc.add_paragraph(
    "Islands requiring more than 24 hours total planning time (medium workboat, rough-sea scenario) "
    "may need overnight stops or multi-day logistics. These represent the most challenging "
    "maritime supply destinations:"
)
long_transit = islands[islands["medium_planning_hrs_high"] > 24].sort_values(
    "medium_planning_hrs_high", ascending=False)
if len(long_transit) > 0:
    lt_rows = []
    for _, row in long_transit.head(15).iterrows():
        lt_rows.append([
            str(row["ADM2_NAME"]), str(row["ADM1_NAME"]),
            f"{row['nearest_dist_mi']:.0f}",
            f"{row['medium_transit_hrs']:.1f}",
            f"{row['medium_planning_hrs_high']:.0f}",
            f"${row['medium_cost_oneway_usd']:,.0f}",
            f"{int(row.get('pop_2024_est', 0)):,}" if pd.notna(row.get("pop_2024_est")) else "N/A",
        ])
    _add_styled_table(doc,
        ["Island", "State", "Dist\n(mi)", "Transit\n(hrs)", "Plan\n(hrs, rough)",
         "Cost\n(USD)", "Pop"],
        lt_rows)
    doc.add_paragraph(
        f"{len(long_transit)} islands exceed 24-hour planning time under rough-sea conditions. "
        f"These islands are candidates for pre-positioned supplies or air resupply where airstrips exist."
    )
else:
    doc.add_paragraph("No islands exceed 24-hour planning time for medium workboat.")

doc.add_paragraph()

# --- Sources ---
doc.add_heading("4. Data Sources & References", level=1)

sources = [
    ("Distance \u2014 home-state port (75 municipalities)",
     "MapAction GIS maritime routing distances \u2014 computed by MapAction (deployed with the UNDAC team) "
     "as part of OCHA humanitarian coordination for Typhoon Sinlaku. Accounts for reef passages and atoll routing.",
     None),
    ("Distance \u2014 cross-state ports (screening)",
     "Haversine (great-circle straight-line) distances used for nearest-port screening. "
     "Not verified maritime routes. Actual maritime distances may be 10\u201320% longer.",
     None),
    ("Population (2024 est)",
     "Common Operational Dataset \u2014 Administrative Boundaries (COD-AB), HDX \u2014 FSM 2010 Census \u00d7 1.009 growth factor",
     "https://data.humdata.org/dataset/cod-ab-fsm"),
    ("Population (2023 Census)",
     "FSM 2023 Population and Housing Census, FSM Statistics Division",
     "https://stats.gov.fm"),
    ("IDA Severity",
     "Initial Damage Assessment field data (KoBoToolbox), weighted severity model. "
     "Coverage: Chuuk (40 municipalities) + Yap (2: Lamotrek, Satawal). Total: 42 municipalities.",
     None),
    ("Copernicus Emergency Management",
     "Copernicus EMSR872 satellite imagery \u2014 damage grading for Chuuk State",
     "https://emergency.copernicus.eu/mapping/list-of-activations"),
    ("Fuel price",
     "Estimate: $6.50/gal (range $5.50\u2014$8.00). Sources: Numbeo.com FSM (2026), "
     "GlobalPetrolPrices world average diesel $1.56/L (Apr 2026), UNDAC Chuuk debrief 24 Apr 2026.",
     "https://www.globalpetrolprices.com/diesel_prices/"),
    ("Vessel consumption",
     "SPC Pacific Maritime Transport Programme; ADB Technical Assistance Report: Pacific Maritime Transport (TA 8566)",
     "https://www.adb.org/projects/documents"),
    ("Airports",
     "ICAO aeronautical data; OurAirports database; FSM Department of Transportation",
     "https://ourairports.com/countries/FM/airports.html"),
    ("Administrative boundaries",
     "OCHA FSM ADM2 boundaries (HDX); FSM GIS Atlas (Pacific Disaster Center)",
     "https://data.humdata.org/dataset/cod-ab-fsm"),
    ("Maritime route verification (reference)",
     "MarineTraffic.com (AIS vessel tracks), SeaRates.com (maritime routing API), sea-distances.org",
     "https://www.marinetraffic.com"),
]

for item in sources:
    title_txt, desc = item[0], item[1]
    url = item[2] if len(item) > 2 else None
    p = doc.add_paragraph()
    _styled_run(p, f"{title_txt}: ", bold=True)
    _styled_run(p, desc)
    if url:
        _styled_run(p, f"\n  Link: {url}", size=Pt(8), color=RGBColor(0x00, 0x66, 0xCC), italic=True)

# --- Limitations ---
doc.add_heading("5. Limitations & Caveats", level=1)
limitations = [
    "MapAction GIS distances represent computed maritime routes but not necessarily the exact paths vessels take. Actual routes may vary with sea conditions, vessel draft, and local knowledge of reef passages.",
    "Fuel consumption rates are averages for vessel classes. Actual consumption varies with sea state, cargo load, wind/current conditions, and vessel maintenance.",
    "Diesel price is estimated at $6.50/gal (sensitivity range $5.50—$8.00/gal). No verified state-level FSM diesel retail prices are available online (FSM Statistics website non-functional, GlobalPetrolPrices data stale from 2017). Outer islands typically pay a 15—30% premium for transported fuel.",
    "Severity data covers Chuuk State (40 municipalities) and 2 Yap State municipalities with IDA field data (Lamotrek, Satawal). The remaining 18 Yap municipalities and all of Pohnpei/Kosrae do not have severity assessments (not significantly affected or no IDA field data yet).",
    "Cross-state port routing assumes logistical feasibility. Administrative, customs, and inter-state coordination requirements are not modeled.",
    "Airport runway conditions post-typhoon are not assessed. Some airstrips may be damaged or obstructed.",
    "For realistic maritime route verification, sources such as MarineTraffic (AIS vessel tracks), Searoutes.com (routing API), and sea-distances.org provide actual shipping lane data but require paid access for detailed Pacific island routes.",
]
for lim in limitations:
    doc.add_paragraph(lim, style="List Bullet")

# --- Footer ---
doc.add_paragraph()
p = doc.add_paragraph()
_styled_run(p, f"Report generated: {datetime.now().strftime('%d %B %Y %H:%M')} | "
               f"Data as of: 29 April 2026 | Tool: A&A Cell fuel cost analysis pipeline for TC Sinlaku",
            size=Pt(8), color=RGBColor(0x99, 0x99, 0x99))

docx_path = f"{out_dir}/FSM_Distance_Fuel_Analysis_{timestamp}.docx"
doc.save(docx_path)
print(f"  Word: {docx_path}")

# ============================================================
# CONSOLE SUMMARY
# ============================================================
print(f"\n{'='*70}")
print(f"COMPLETE — FSM Distance & Fuel Cost Analysis")
print(f"{'='*70}")
print(f"  Excel: {excel_path}")
print(f"  Word:  {docx_path}")
print(f"  Islands: {len(islands)} | Outer: {len(outer_islands)}")
print(f"  Alt port savings: {len(alt_port)} islands")
print(f"  Phase 4-5: {len(sev_high)} municipalities")
print(f"  Airports: {len(airports_df)} islands")

# Print the savings islands
if len(alt_port) > 0:
    print(f"\n  ALTERNATIVE PORT ROUTING:")
    for _, row in alt_port.iterrows():
        print(f"    {row['ADM2_NAME']:<16} {row['ADM1_NAME']:<8} "
              f"own={row['dist_state_port_mi']:>5.0f}mi via {row['state_port']:<14} -> "
              f"nearest={row['nearest_dist_mi']:>5.0f}mi via {row['nearest_port']:<14} "
              f"saves {row['savings_vs_own_port_mi']:>5.0f}mi ({row['savings_pct']:.0f}%)")
