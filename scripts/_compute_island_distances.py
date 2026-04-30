"""
Compute distances from Weno Port (Chuuk state port) and Colonia Port (Yap state port)
to all outer island municipalities. Uses ADM2 centroids from the extracted shapefiles.
Produces data/baseline/fsm_island_port_distances.csv for the logistics/distance visual.
"""
import geopandas as gpd
import pandas as pd
from math import radians, sin, cos, sqrt, atan2
import csv
import os

def haversine_mi(lat1, lon1, lat2, lon2):
    """Great-circle distance in miles between two points."""
    R = 3958.8  # Earth radius in miles
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km between two points."""
    R = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

# State ports (from extracted port data and known locations)
STATE_PORTS = {
    "Chuuk": {"name": "Weno Port", "lat": 7.445959, "lon": 151.840165},
    "Yap":   {"name": "Colonia Port", "lat": 9.514, "lon": 138.129},
    "Pohnpei": {"name": "Pohnpei Port", "lat": 6.963, "lon": 158.215},
    "Kosrae": {"name": "Tofol Port", "lat": 5.325, "lon": 163.009},
}

# Load ADM2 polygons - get unique municipalities with centroids
adm2 = gpd.read_file("data/undac_extract/ppkx_extract/commondata/202_admn/fsm_admn_ad2_py_s1_gov_pp_municipalities.shp")

# Deduplicate (the shapefile has multi-part polygons listed separately)
adm2_unique = adm2.dissolve(by="ADM2_PCODE", aggfunc="first").reset_index()
adm2_unique["centroid"] = adm2_unique.geometry.centroid
adm2_unique["cent_lon"] = adm2_unique.centroid.x
adm2_unique["cent_lat"] = adm2_unique.centroid.y

print(f"Unique ADM2 municipalities: {len(adm2_unique)}")

# Load population data for enrichment
pop = pd.read_csv("data/boundaries/fsm/fsm_population_adm2.csv")
pop_dict = {r["adm2_Pcode"]: int(r["T_TL"]) for _, r in pop.iterrows()}

# Compute distances
rows = []
for _, muni in adm2_unique.iterrows():
    pcode = muni["ADM2_PCODE"]
    adm1 = muni["ADM1_PCODE"]
    name = muni["ADM2_EN"]
    state = muni.get("ADM1_EN", "")
    lat = muni["cent_lat"]
    lon = muni["cent_lon"]
    
    # Determine state port
    state_map = {"FM1": "Yap", "FM2": "Chuuk", "FM3": "Pohnpei", "FM4": "Kosrae"}
    state_name = state_map.get(adm1, "")
    port = STATE_PORTS.get(state_name, {})
    
    if port:
        dist_mi = round(haversine_mi(lat, lon, port["lat"], port["lon"]), 1)
        dist_km = round(haversine_km(lat, lon, port["lat"], port["lon"]), 1)
    else:
        dist_mi = None
        dist_km = None
    
    # Also compute distance to Weno specifically (for Chuuk outer islands context)
    weno = STATE_PORTS["Chuuk"]
    dist_weno_mi = round(haversine_mi(lat, lon, weno["lat"], weno["lon"]), 1)
    dist_weno_km = round(haversine_km(lat, lon, weno["lat"], weno["lon"]), 1)
    
    rows.append({
        "ADM2_PCODE": pcode,
        "ADM2_NAME": name,
        "ADM1_PCODE": adm1,
        "ADM1_NAME": state_name,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "population": pop_dict.get(pcode, ""),
        "area_km2": round(muni.get("area_km2", 0), 2) if muni.get("area_km2") else "",
        "state_port": port.get("name", ""),
        "dist_state_port_mi": dist_mi,
        "dist_state_port_km": dist_km,
        "dist_weno_mi": dist_weno_mi,
        "dist_weno_km": dist_weno_km,
    })

# Sort by state then distance
df = pd.DataFrame(rows)
df = df.sort_values(["ADM1_PCODE", "dist_state_port_mi"], ascending=[True, False])

# Write output
os.makedirs("data/baseline", exist_ok=True)
outpath = "data/baseline/fsm_island_port_distances.csv"
df.to_csv(outpath, index=False)
print(f"\nWritten {len(df)} municipalities to {outpath}")

# Print Chuuk outer islands (the ones from the map)
print("\n--- Chuuk Outer Islands (distance from Weno Port) ---")
chuuk = df[df["ADM1_PCODE"] == "FM2"].sort_values("dist_weno_mi", ascending=False)
for _, r in chuuk.iterrows():
    if r["dist_weno_mi"] > 5:  # Skip lagoon islands very close to Weno
        print(f"  {r['ADM2_NAME']:20s}  {r['dist_weno_mi']:6.1f} mi  ({r['dist_weno_km']:6.1f} km)  pop={r['population']}")

# Also print Yap outer islands
print("\n--- Yap Outer Islands (distance from Colonia Port) ---")
yap = df[df["ADM1_PCODE"] == "FM1"].sort_values("dist_state_port_mi", ascending=False)
for _, r in yap.iterrows():
    if r["dist_state_port_mi"] and r["dist_state_port_mi"] > 5:
        print(f"  {r['ADM2_NAME']:20s}  {r['dist_state_port_mi']:6.1f} mi  ({r['dist_state_port_km']:6.1f} km)  pop={r['population']}")
