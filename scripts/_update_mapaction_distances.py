"""
Update fsm_island_port_distances.csv with MapAction GIS distances as authoritative source.
MapAction data covers all 75 FSM municipalities with proper maritime routing distances.
"""
import pandas as pd
import openpyxl

# Load current CSV
curr = pd.read_csv("data/baseline/fsm_island_port_distances.csv")
print(f"Current CSV: {len(curr)} rows")

# Load MapAction data
wb = openpyxl.load_workbook(
    "data/events/sinlaku-fsm/distance_port/fsm-from-municipalities-to-ports.xlsx",
    data_only=True,
)
ws = wb["Sheet2"]
ma_rows = []
for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
    ma_rows.append({
        "ADM2_PCODE": row[0],
        "ma_miles": row[2],
        "ma_km": row[3],
        "ma_nm": row[4],
        "ma_bearing": row[5],
        "ma_port": row[6],
    })
ma = pd.DataFrame(ma_rows)
print(f"MapAction data: {len(ma)} rows")

# Map port names between MapAction and our CSV
port_map = {
    "Port of Chuuk": "Weno Port",
    "Port of Yap": "Colonia Port",
    "Port of Pohnpei": "Pohnpei Port",
    "Port of Kosrae": "Tofol Port",
}

# Update current CSV with MapAction data
mismatches = 0
for _, mrow in ma.iterrows():
    pcode = mrow["ADM2_PCODE"]
    mask = curr["ADM2_PCODE"] == pcode
    if mask.any():
        curr.loc[mask, "dist_state_port_mi"] = round(mrow["ma_miles"], 1)
        curr.loc[mask, "dist_state_port_km"] = round(mrow["ma_km"], 1)
        curr.loc[mask, "distance_source"] = "MapAction_GIS"
        # Verify port matches
        expected_port = port_map.get(mrow["ma_port"], "")
        actual_port = curr.loc[mask, "state_port"].values[0]
        if expected_port != actual_port:
            print(f"  PORT MISMATCH: {pcode} - MapAction={mrow['ma_port']} vs CSV={actual_port}")
            mismatches += 1

# Add nautical miles and bearing columns
ma_lookup = ma.set_index("ADM2_PCODE")
curr["dist_state_port_nm"] = curr["ADM2_PCODE"].apply(
    lambda p: round(ma_lookup.loc[p, "ma_nm"], 1) if p in ma_lookup.index else None
)
curr["bearing_to_port_deg"] = curr["ADM2_PCODE"].apply(
    lambda p: round(ma_lookup.loc[p, "ma_bearing"], 1) if p in ma_lookup.index else None
)

# Save
curr.to_csv("data/baseline/fsm_island_port_distances.csv", index=False)
print(f"\nUpdated {len(curr)} rows — all distances now from MapAction GIS")
print(f"Sources: {curr['distance_source'].value_counts().to_dict()}")
print(f"New columns added: dist_state_port_nm, bearing_to_port_deg")
if mismatches:
    print(f"WARNING: {mismatches} port mismatches found")
else:
    print("All ports verified — no mismatches")
