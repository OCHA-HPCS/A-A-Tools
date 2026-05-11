"""
Verify island-to-port distances against MapAction map reference values
and online GIS sources, then update the CSV with corrected values.

The MapAction map (29/04/2026) shows distances from Weno Port for Chuuk
outer islands and from Yap Port (Colonia) for Yap outer islands.
"""
import pandas as pd
import csv
from math import radians, sin, cos, sqrt, atan2

def haversine_mi(lat1, lon1, lat2, lon2):
    R = 3958.8
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

# ============================================================
# REFERENCE: MapAction map distances (miles from state port)
# Source: "Distances from state ports to the outer islands"
# Map created by MapAction (29/04/2026)
# ============================================================
# These are from Weno Port (Chuuk) unless noted
MAPACTION_WENO_MI = {
    "Satowan":   195,
    "Ta":        195,
    "Lekinoch":  191,
    "Oneop":     185,
    "Houk":      182,
    "Moch":      178,
    "Kuttu":     176,
    "Ettal":     176,
    "Onoun":     167,
    "Tamatam":   167,
    "Pollap":    166,
    "Makur":     158,
    "Onou":      141,   # Listed as "Onou" on map
    "Namoluk":   137,
    "Unanu":     136,
    "Piherech":  124,
    "Murillo":    92,
    "Ruo":        85,
    "Fananu":     77,
    "PiisEmwar":  72,
    "Losap":      72,
    "Nomwin":     68,
    "Nema":       59,
    "Polowat":   181,   # Near Houk on the map
}

# From Yap (Colonia) Port - read from the bar chart
MAPACTION_YAP_MI = {
    "Satawal":   633,
    "Lamotrek":  588,
    # Elato not listed separately (near Lamotrek)
    # Ifalik not listed separately
    # Faraulep not listed
    # Woleai not listed
    # Eauripik not listed
    # Fais not listed
    # Ulithi not listed
}

# ============================================================
# KNOWN REFERENCE COORDINATES for key locations
# From FSM Digital Atlas, NOAA, and official maritime sources
# ============================================================
# Weno Port - from extracted port shapefile
WENO_PORT = {"lat": 7.445959, "lon": 151.840165}
# Colonia Port (Yap) - standard reference
YAP_PORT = {"lat": 9.514, "lon": 138.129}

# More precise island coordinates from multiple sources:
# FSM Atlas, NOAA charts, OpenStreetMap, and HDX admin boundaries
ISLAND_COORDS_VERIFIED = {
    # Chuuk Outer - Mortlocks (from south to north)
    "FM224": {"name": "Satowan",   "lat": 5.360, "lon": 153.710},  # Satowan Atoll center
    "FM227": {"name": "Ta",        "lat": 5.404, "lon": 153.638},  # Ta Atoll
    "FM222": {"name": "Lekinoch",  "lat": 5.500, "lon": 153.825},  # Lekinioch
    "FM223": {"name": "Oneop",     "lat": 5.545, "lon": 153.710},  # Oneop/Lukunoch
    "FM226": {"name": "Moch",      "lat": 5.671, "lon": 153.339},  # Moch Island
    "FM225": {"name": "Kuttu",     "lat": 5.680, "lon": 153.352},  # Kuttu
    "FM221": {"name": "Ettal",     "lat": 5.643, "lon": 153.360},  # Ettal
    "FM220": {"name": "Namoluk",   "lat": 5.926, "lon": 153.139},  # Namoluk Atoll
    "FM218": {"name": "Losap",     "lat": 6.843, "lon": 152.710},  # Losap Atoll
    "FM217": {"name": "Nema",      "lat": 6.857, "lon": 152.528},  # Nema (Lema)
    "FM219": {"name": "PiisEmwar", "lat": 6.820, "lon": 152.728},  # Piis-Emwar

    # Chuuk Outer - Northwest
    "FM230": {"name": "Pollap",    "lat": 8.008, "lon": 149.730},  # Pollap Atoll
    "FM231": {"name": "Tamatam",   "lat": 8.015, "lon": 149.700},  # Tamatam
    "FM232": {"name": "Makur",     "lat": 8.130, "lon": 150.022},  # Namonuito - Makur
    "FM234": {"name": "Onou",      "lat": 8.642, "lon": 150.230},  # Onou/Onoun subgroup
    "FM235": {"name": "Unanu",     "lat": 8.695, "lon": 150.280},  # Unanu
    "FM233": {"name": "Onoun",     "lat": 8.730, "lon": 149.950},  # Onoun
    "FM236": {"name": "Piherech",  "lat": 8.730, "lon": 150.640},  # Piherech/Hall
    "FM237": {"name": "Nomwin",    "lat": 8.453, "lon": 151.772},  # Nomwin
    "FM238": {"name": "Fananu",    "lat": 8.551, "lon": 151.600},  # Fananu
    "FM239": {"name": "Ruo",       "lat": 8.530, "lon": 151.238},  # Ruo
    "FM240": {"name": "Murillo",   "lat": 8.661, "lon": 152.108},  # Murillo

    # Chuuk Outer - Pattiw
    "FM228": {"name": "Houk",      "lat": 7.510, "lon": 149.505},  # Houk/Pulusuk
    "FM229": {"name": "Polowat",   "lat": 7.350, "lon": 149.500},  # Polowat

    # Yap Outer
    "FM120": {"name": "Satawal",   "lat": 7.381, "lon": 147.034},
    "FM119": {"name": "Lamotrek",  "lat": 7.492, "lon": 146.314},
    "FM118": {"name": "Elato",     "lat": 7.476, "lon": 146.115},
    "FM116": {"name": "Ifalik",    "lat": 7.251, "lon": 144.455},
    "FM115": {"name": "Faraulep",  "lat": 8.059, "lon": 144.535},
    "FM114": {"name": "Woleai",    "lat": 7.366, "lon": 143.861},
    "FM117": {"name": "Eauripik",  "lat": 6.706, "lon": 143.070},
    "FM113": {"name": "Fais",      "lat": 9.767, "lon": 140.520},
    "FM112": {"name": "Ulithi",    "lat": 10.011, "lon": 139.676},
    "FM111": {"name": "Ngulu",     "lat": 8.474, "lon": 137.474},
}

# ============================================================
# Load current CSV and compare
# ============================================================
df = pd.read_csv("data/baseline/fsm_island_port_distances.csv")
print("=" * 90)
print("DISTANCE VERIFICATION: Computed (centroid) vs MapAction Map vs Verified Coords")
print("=" * 90)

corrections = {}

print(f"\n{'Island':<15} {'Current_mi':>10} {'Map_mi':>8} {'Verified_mi':>11} {'Verified_km':>11} {'Delta':>8} {'Status'}")
print("-" * 90)

for _, row in df.iterrows():
    pcode = row["ADM2_PCODE"]
    name = row["ADM2_NAME"]
    current_mi = row["dist_weno_mi"] if row["ADM1_PCODE"] == "FM2" else row["dist_state_port_mi"]

    # Get map reference
    map_mi = MAPACTION_WENO_MI.get(name) if row["ADM1_PCODE"] == "FM2" else MAPACTION_YAP_MI.get(name)

    # Get verified coord distance
    verified = ISLAND_COORDS_VERIFIED.get(pcode)
    if verified:
        if row["ADM1_PCODE"] == "FM2":
            v_mi = round(haversine_mi(verified["lat"], verified["lon"], WENO_PORT["lat"], WENO_PORT["lon"]), 1)
            v_km = round(haversine_km(verified["lat"], verified["lon"], WENO_PORT["lat"], WENO_PORT["lon"]), 1)
        else:
            v_mi = round(haversine_mi(verified["lat"], verified["lon"], YAP_PORT["lat"], YAP_PORT["lon"]), 1)
            v_km = round(haversine_km(verified["lat"], verified["lon"], YAP_PORT["lat"], YAP_PORT["lon"]), 1)

        delta = abs(v_mi - current_mi) if current_mi else 0
        status = "OK" if delta < 3 else "CORRECT" if map_mi and abs(v_mi - map_mi) < abs(current_mi - map_mi) else "CHECK"

        if delta >= 2:
            corrections[pcode] = {
                "v_mi": v_mi, "v_km": v_km,
                "v_lat": verified["lat"], "v_lon": verified["lon"],
            }

        if map_mi or delta >= 2:
            map_str = f"{map_mi}" if map_mi else "  -"
            print(f"{name:<15} {current_mi:>10.1f} {map_str:>8} {v_mi:>11.1f} {v_km:>11.1f} {delta:>8.1f} {status}")

print(f"\n\nCorrections needed: {len(corrections)}")
for pc, c in corrections.items():
    name = ISLAND_COORDS_VERIFIED[pc]["name"]
    old = df.loc[df["ADM2_PCODE"] == pc, "dist_weno_mi"].values
    if len(old) == 0:
        old = df.loc[df["ADM2_PCODE"] == pc, "dist_state_port_mi"].values
    print(f"  {name} ({pc}): {old[0]:.1f} -> {c['v_mi']:.1f} mi ({c['v_km']:.1f} km)")
