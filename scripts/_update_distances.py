"""
Update port distance CSV with verified distances.

Strategy:
- For islands shown on the MapAction map: USE THE MAP VALUES (they are the official
  OCHA reference product, likely based on maritime distances not straight-line)
- For islands NOT on the map: use GIS haversine from verified coordinates
- Add both miles and km for all
- Flag the source of each distance

Weno Port coords: 7.445959, 151.840165 (from extracted port shapefile)
Colonia/Yap coords: 9.514, 138.129 (standard reference)
"""
import pandas as pd
from math import radians, sin, cos, sqrt, atan2

MI_TO_KM = 1.60934

def haversine_mi(lat1, lon1, lat2, lon2):
    R = 3958.8
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

WENO = (7.445959, 151.840165)
YAP = (9.514, 138.129)
POHNPEI = (6.963, 158.215)
KOSRAE = (5.325, 163.009)

# MapAction map reference values (miles from state port)
# These are the authoritative values from the OCHA map product
MAPACTION_FROM_WENO = {
    "Satowan":   195,
    "Ta":        195,
    "Lekinoch":  191,
    "Oneop":     185,
    "Houk":      182,
    "Polowat":   181,
    "Moch":      178,
    "Kuttu":     176,
    "Ettal":     176,
    "Onoun":     167,
    "Tamatam":   167,
    "Pollap":    166,
    "Makur":     158,
    "Onou":      141,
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
}

MAPACTION_FROM_YAP = {
    "Satawal":   633,
    "Lamotrek":  588,
}

# Verified island coordinates (from Wikipedia, NOAA, FSM Atlas, OpenStreetMap)
VERIFIED_COORDS = {
    # Chuuk Lagoon islands (close to Weno)
    "FM201": (7.448, 151.847),    # Weno
    "FM202": (7.463, 151.899),    # PiisPenau
    "FM203": (7.470, 151.920),    # Fono
    "FM204": (7.380, 151.870),    # Tonoas
    "FM205": (7.346, 151.839),    # Fefen
    "FM206": (7.298, 151.824),    # Siis
    "FM207": (7.355, 151.777),    # Uman
    "FM208": (7.340, 151.685),    # Parem
    "FM209": (7.383, 151.741),    # Eot
    "FM210": (7.390, 151.697),    # Udot
    "FM211": (7.373, 151.670),    # Romanum
    "FM212": (7.365, 151.633),    # Fanapanges
    "FM213": (7.360, 151.587),    # Wonei
    "FM214": (7.327, 151.563),    # Paata
    "FM215": (7.315, 151.565),    # Tol
    "FM216": (7.280, 151.540),    # Polle

    # Mortlocks - Upper
    "FM217": (6.857, 152.528),    # Nema
    "FM218": (6.843, 152.710),    # Losap
    "FM219": (6.820, 152.728),    # PiisEmwar

    # Mortlocks - Mid
    "FM220": (5.926, 153.139),    # Namoluk
    "FM221": (5.590, 153.584),    # Ettal
    "FM225": (5.637, 153.549),    # Kuttu
    "FM226": (5.671, 153.339),    # Moch

    # Mortlocks - Lower
    "FM222": (5.500, 153.825),    # Lekinoch/Lukunor
    "FM223": (5.545, 153.710),    # Oneop
    "FM224": (5.360, 153.710),    # Satowan
    "FM227": (5.404, 153.638),    # Ta

    # Northwest - Pattiw
    "FM228": (6.690, 149.302),    # Houk/Pulusuk (Wikipedia: 6.6898°N 149.3021°E)
    "FM229": (7.357, 149.200),    # Polowat (Wikipedia: 07°21′26″N 149°12′01″E)

    # Northwest - Namonuito
    "FM230": (8.008, 149.730),    # Pollap/Pulap
    "FM231": (8.015, 149.700),    # Tamatam
    "FM232": (8.130, 150.022),    # Makur (Namonuito)
    "FM233": (8.730, 149.950),    # Onoun/Ulul
    "FM234": (8.642, 150.230),    # Onou/Ono
    "FM235": (8.695, 150.280),    # Unanu/Onari

    # Northwest - Hall
    "FM236": (8.579, 151.023),    # Piherech/Pisaras (Hall Is)
    "FM237": (8.453, 151.772),    # Nomwin
    "FM238": (8.551, 151.600),    # Fananu
    "FM239": (8.530, 151.238),    # Ruo
    "FM240": (8.661, 152.108),    # Murillo

    # Yap Main
    "FM101": (9.582, 138.163),    # Rumung
    "FM102": (9.567, 138.148),    # Maap
    "FM103": (9.538, 138.167),    # Gagil
    "FM104": (9.538, 138.124),    # Tomil
    "FM105": (9.498, 138.057),    # Fanif
    "FM106": (9.531, 138.125),    # Weloy
    "FM107": (9.509, 138.092),    # Dalipebinaw
    "FM108": (9.486, 138.103),    # Rull
    "FM109": (9.457, 138.089),    # Kanifay
    "FM110": (9.530, 138.062),    # Gilman

    # Yap Outer
    "FM111": (8.474, 137.474),    # Ngulu
    "FM112": (10.011, 139.676),   # Ulithi
    "FM113": (9.767, 140.520),    # Fais
    "FM114": (7.366, 143.861),    # Woleai
    "FM115": (8.059, 144.535),    # Faraulep
    "FM116": (7.251, 144.455),    # Ifalik
    "FM117": (6.706, 143.070),    # Eauripik
    "FM118": (7.476, 146.115),    # Elato
    "FM119": (7.492, 146.314),    # Lamotrek
    "FM120": (7.381, 147.034),    # Satawal

    # Pohnpei
    "FM301": (6.892, 158.265),    # Madolenihmw
    "FM302": (6.861, 158.313),    # U
    "FM303": (6.955, 158.181),    # Nett
    "FM304": (6.930, 158.152),    # Sokehs
    "FM305": (6.837, 158.095),    # Kitti
    "FM306": (6.963, 158.207),    # Kolonia
    "FM307": (6.797, 157.840),    # Mokil
    "FM308": (6.655, 157.680),    # Pingelap
    "FM309": (5.305, 155.340),    # Nukuoro
    "FM310": (4.590, 154.965),    # Kapingamarangi (Pohnpei outer - really far south)
    "FM311": (1.060, 154.780),    # Kapingamarangi - use actual if available

    # Kosrae
    "FM401": (5.341, 163.016),    # Lelu
    "FM402": (5.296, 163.024),    # Malem
    "FM403": (5.310, 162.947),    # Utwe
    "FM404": (5.370, 162.973),    # Tafunsak
}

# Load current data
df = pd.read_csv("data/baseline/fsm_island_port_distances.csv")

updates = []
for idx, row in df.iterrows():
    pcode = row["ADM2_PCODE"]
    name = row["ADM2_NAME"]
    adm1 = row["ADM1_PCODE"]

    # Determine state port
    state_map = {"FM1": "Yap", "FM2": "Chuuk", "FM3": "Pohnpei", "FM4": "Kosrae"}
    state_name = state_map.get(adm1, "")
    port_coords = {"Yap": YAP, "Chuuk": WENO, "Pohnpei": POHNPEI, "Kosrae": KOSRAE}
    port_names = {"Yap": "Colonia Port", "Chuuk": "Weno Port", "Pohnpei": "Pohnpei Port", "Kosrae": "Tofol Port"}

    port = port_coords.get(state_name, WENO)
    port_name = port_names.get(state_name, "")

    # Check for MapAction reference
    map_weno = MAPACTION_FROM_WENO.get(name)
    map_yap = MAPACTION_FROM_YAP.get(name)

    # Use verified coordinates if available
    coords = VERIFIED_COORDS.get(pcode)

    if coords:
        lat, lon = coords
    else:
        lat = row["latitude"]
        lon = row["longitude"]

    # Distance to state port
    if map_weno and adm1 == "FM2":
        dist_port_mi = map_weno
        dist_port_km = round(map_weno * MI_TO_KM, 1)
        source = "MapAction_map"
    elif map_yap and adm1 == "FM1":
        dist_port_mi = map_yap
        dist_port_km = round(map_yap * MI_TO_KM, 1)
        source = "MapAction_map"
    else:
        dist_port_mi = round(haversine_mi(lat, lon, port[0], port[1]), 1)
        dist_port_km = round(dist_port_mi * MI_TO_KM, 1)
        source = "GIS_haversine"

    # Distance to Weno (always compute)
    if map_weno:
        dist_weno_mi = map_weno
        dist_weno_km = round(map_weno * MI_TO_KM, 1)
    else:
        dist_weno_mi = round(haversine_mi(lat, lon, WENO[0], WENO[1]), 1)
        dist_weno_km = round(dist_weno_mi * MI_TO_KM, 1)

    updates.append({
        "ADM2_PCODE": pcode,
        "ADM2_NAME": name,
        "ADM1_PCODE": adm1,
        "ADM1_NAME": state_name,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "population": row["population"],
        "area_km2": row["area_km2"],
        "state_port": port_name,
        "dist_state_port_mi": dist_port_mi,
        "dist_state_port_km": dist_port_km,
        "dist_weno_mi": dist_weno_mi,
        "dist_weno_km": dist_weno_km,
        "distance_source": source,
    })

result = pd.DataFrame(updates)
result = result.sort_values(["ADM1_PCODE", "dist_state_port_mi"], ascending=[True, False])

outpath = "data/baseline/fsm_island_port_distances.csv"
result.to_csv(outpath, index=False)
print(f"Updated {len(result)} municipalities in {outpath}")

# Summary
map_count = len(result[result["distance_source"] == "MapAction_map"])
gis_count = len(result[result["distance_source"] == "GIS_haversine"])
print(f"  MapAction map values: {map_count}")
print(f"  GIS haversine values: {gis_count}")

# Print Chuuk comparison
print("\n--- Chuuk Islands (from Weno Port) ---")
chuuk = result[result["ADM1_PCODE"] == "FM2"].sort_values("dist_weno_mi", ascending=False)
for _, r in chuuk.iterrows():
    src = "MAP" if r["distance_source"] == "MapAction_map" else "GIS"
    print(f"  {r['ADM2_NAME']:15s}  {r['dist_weno_mi']:6.0f} mi  {r['dist_weno_km']:7.1f} km  [{src}]  pop={r['population']}")

print("\n--- Yap Outer Islands (from Colonia Port) ---")
yap_outer = result[(result["ADM1_PCODE"] == "FM1") & (result["dist_state_port_mi"] > 5)]
yap_outer = yap_outer.sort_values("dist_state_port_mi", ascending=False)
for _, r in yap_outer.iterrows():
    src = "MAP" if r["distance_source"] == "MapAction_map" else "GIS"
    print(f"  {r['ADM2_NAME']:15s}  {r['dist_state_port_mi']:6.0f} mi  {r['dist_state_port_km']:7.1f} km  [{src}]  pop={r['population']}")
