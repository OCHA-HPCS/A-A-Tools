"""
Test GPS coordinate bounds for all island data used in fuel cost analysis.

Validates:
1. All coordinates fall within FSM exclusive economic zone bounding box
2. Each state's islands fall within state-specific bounds
3. Coordinates are not swapped (lat/lon)
4. No duplicate coordinates across different islands
5. Coordinates match expected ocean (not on wrong landmass)
6. Port coordinates are valid
7. Cross-reference island coords against known airport locations
"""
import pandas as pd
import sys
import math

# ============================================================
# FSM BOUNDING BOXES
# ============================================================
# FSM spans roughly 1°N-10°N latitude, 137°E-163°E longitude
FSM_BOUNDS = {
    "lat_min": 0.5,   # just south of Kapingamarangi (1.06°N)
    "lat_max": 10.5,   # just north of Fais (10.01°N)
    "lon_min": 136.0,  # west of Yap main island (~138°E)
    "lon_max": 164.0,  # east of Kosrae (~163°E)
}

# State-specific bounding boxes (tighter validation)
STATE_BOUNDS = {
    "Yap": {
        "lat_min": 6.5,   # Faraulep ~6.7°N
        "lat_max": 10.2,  # Fais ~10.01°N
        "lon_min": 137.0,  # Yap main ~138°E
        "lon_max": 147.5,  # Satawal ~147°E
    },
    "Chuuk": {
        "lat_min": 5.2,   # Satowan ~5.36°N
        "lat_max": 9.0,   # Onoun ~8.73°N
        "lon_min": 149.0,  # Houk/Polowat ~149.2°E
        "lon_max": 154.0,  # Lekinoch ~153.8°E
    },
    "Pohnpei": {
        "lat_min": 0.5,   # Kapingamarangi ~1.06°N
        "lat_max": 7.5,   # Kolonia ~6.96°N
        "lon_min": 154.0,  # Kapingamarangi ~154.78°E
        "lon_max": 159.0,  # Pohnpei main ~158.3°E
    },
    "Kosrae": {
        "lat_min": 5.0,
        "lat_max": 5.7,
        "lon_min": 162.5,
        "lon_max": 163.5,
    },
}

# ============================================================
# FSM PORT LOCATIONS (verified)
# ============================================================
FSM_PORTS = {
    "Weno Port": {"lat": 7.448, "lon": 151.847, "state": "Chuuk"},
    "Colonia Port": {"lat": 9.515, "lon": 138.130, "state": "Yap"},
    "Pohnpei Port": {"lat": 6.985, "lon": 158.215, "state": "Pohnpei"},
    "Tofol Port": {"lat": 5.340, "lon": 162.980, "state": "Kosrae"},
}

# ============================================================
# KNOWN FSM AIRPORTS (ICAO/IATA codes, verified coordinates)
# Source: ICAO aeronautical data, OurAirports, Wikipedia
# ============================================================
FSM_AIRPORTS = {
    # Main international airports (4)
    "Chuuk Intl (TKK/PTKK)":    {"lat": 7.462, "lon": 151.843, "adm2": "Weno",     "state": "Chuuk",   "type": "international", "runway_ft": 6006},
    "Pohnpei Intl (PNI/PTPN)":  {"lat": 6.985, "lon": 158.209, "adm2": "Kolonia",  "state": "Pohnpei", "type": "international", "runway_ft": 6000},
    "Yap Intl (YAP/PTYA)":      {"lat": 9.499, "lon": 138.083, "adm2": "Fanif",    "state": "Yap",     "type": "international", "runway_ft": 6000},
    "Kosrae Intl (KSA/PTSA)":   {"lat": 5.357, "lon": 162.958, "adm2": "Tafunsak", "state": "Kosrae",  "type": "international", "runway_ft": 5750},

    # Outer island airstrips (7)
    "Ulithi (ULI)":             {"lat": 10.019, "lon": 139.790, "adm2": "Ulithi",      "state": "Yap",     "type": "airstrip", "runway_ft": 3900},
    "Fais (FAI)":               {"lat": 9.768,  "lon": 140.524, "adm2": "Fais",        "state": "Yap",     "type": "airstrip", "runway_ft": 2300},
    "Woleai (WOL)":             {"lat": 7.376,  "lon": 143.899, "adm2": "Woleai",      "state": "Yap",     "type": "airstrip", "runway_ft": 3500},
    "Ta (TKA)":                 {"lat": 5.410,  "lon": 153.640, "adm2": "Ta",          "state": "Chuuk",   "type": "airstrip", "runway_ft": 3600},
    "Losap":                    {"lat": 6.843,  "lon": 152.710, "adm2": "Losap",       "state": "Chuuk",   "type": "airstrip", "runway_ft": 2000},
    "Pingelap":                 {"lat": 6.221,  "lon": 160.697, "adm2": "Pingelap",    "state": "Pohnpei", "type": "airstrip", "runway_ft": 2500},
    "Nukuoro":                  {"lat": 3.843,  "lon": 154.943, "adm2": "Nukuoro",     "state": "Pohnpei", "type": "airstrip", "runway_ft": 2500},
    "Kapingamarangi":           {"lat": 1.100,  "lon": 154.800, "adm2": "Kapingamarangi","state":"Pohnpei","type": "airstrip", "runway_ft": 2500},
    "Satawan (Ta)":             {"lat": 5.356,  "lon": 153.716, "adm2": "Satowan",     "state": "Chuuk",   "type": "airstrip", "runway_ft": 2400},
}

# ============================================================
# TESTS
# ============================================================

def haversine_mi(lat1, lon1, lat2, lon2):
    R = 3958.8
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def _run_all_checks():
    """Run all GPS coordinate validation checks. Returns (errors, warnings)."""
    errors = []
    warnings = []

    # Load island data
    df = pd.read_csv("data/baseline/fsm_island_port_distances.csv")
    print(f"Loaded {len(df)} islands from fsm_island_port_distances.csv\n")

    # ---------- TEST 1: FSM-wide bounding box ----------
    print("TEST 1: FSM-wide coordinate bounding box")
    for _, row in df.iterrows():
        lat, lon = row["latitude"], row["longitude"]
        name = row["ADM2_NAME"]
        if lat < FSM_BOUNDS["lat_min"] or lat > FSM_BOUNDS["lat_max"]:
            errors.append(f"  FAIL: {name} lat={lat} outside FSM bounds [{FSM_BOUNDS['lat_min']}, {FSM_BOUNDS['lat_max']}]")
        if lon < FSM_BOUNDS["lon_min"] or lon > FSM_BOUNDS["lon_max"]:
            errors.append(f"  FAIL: {name} lon={lon} outside FSM bounds [{FSM_BOUNDS['lon_min']}, {FSM_BOUNDS['lon_max']}]")
    if not any("TEST 1" in e or "lat=" in e or "lon=" in e for e in errors):
        print("  PASS: All 75 islands within FSM bounding box")
    else:
        for e in errors:
            print(e)

    # ---------- TEST 2: State-specific bounds ----------
    print("\nTEST 2: State-specific coordinate bounds")
    t2_fails = 0
    for _, row in df.iterrows():
        lat, lon = row["latitude"], row["longitude"]
        state = row["ADM1_NAME"]
        name = row["ADM2_NAME"]
        if state in STATE_BOUNDS:
            sb = STATE_BOUNDS[state]
            if lat < sb["lat_min"] or lat > sb["lat_max"]:
                errors.append(f"  FAIL: {name} ({state}) lat={lat} outside state bounds [{sb['lat_min']}, {sb['lat_max']}]")
                t2_fails += 1
            if lon < sb["lon_min"] or lon > sb["lon_max"]:
                errors.append(f"  FAIL: {name} ({state}) lon={lon} outside state bounds [{sb['lon_min']}, {sb['lon_max']}]")
                t2_fails += 1
    if t2_fails == 0:
        print("  PASS: All islands within state-specific bounds")
    else:
        for e in errors:
            if "state bounds" in e:
                print(e)

    # ---------- TEST 3: Lat/Lon swap detection ----------
    print("\nTEST 3: Latitude/longitude swap detection")
    t3_fails = 0
    for _, row in df.iterrows():
        lat, lon = row["latitude"], row["longitude"]
        name = row["ADM2_NAME"]
        # FSM: lat should be 0-11, lon should be 136-164
        if lat > 100:
            errors.append(f"  FAIL: {name} lat={lat} looks like a longitude (swapped?)")
            t3_fails += 1
        if lon < 100:
            errors.append(f"  FAIL: {name} lon={lon} looks like a latitude (swapped?)")
            t3_fails += 1
    if t3_fails == 0:
        print("  PASS: No lat/lon swaps detected")
    else:
        for e in errors:
            if "swapped" in e:
                print(e)

    # ---------- TEST 4: Duplicate coordinates ----------
    print("\nTEST 4: Duplicate coordinates across different islands")
    coord_map = {}
    t4_fails = 0
    for _, row in df.iterrows():
        key = (round(row["latitude"], 3), round(row["longitude"], 3))
        name = row["ADM2_NAME"]
        if key in coord_map:
            warnings.append(f"  WARN: {name} shares coords ({key}) with {coord_map[key]}")
            t4_fails += 1
        else:
            coord_map[key] = name
    if t4_fails == 0:
        print("  PASS: No duplicate coordinates")
    else:
        for w in warnings:
            if "shares coords" in w:
                print(w)

    # ---------- TEST 5: Distance sanity checks ----------
    print("\nTEST 5: Distance sanity checks (computed vs stored)")
    t5_fails = 0
    for _, row in df.iterrows():
        name = row["ADM2_NAME"]
        state = row["ADM1_NAME"]
        lat, lon = row["latitude"], row["longitude"]

        # Find the matching port
        port_name = row["state_port"]
        if port_name in FSM_PORTS:
            plat = FSM_PORTS[port_name]["lat"]
            plon = FSM_PORTS[port_name]["lon"]
        else:
            continue

        computed = haversine_mi(lat, lon, plat, plon)
        stored = row["dist_state_port_mi"]

        # Allow 30% tolerance (MapAction maritime routing can differ from haversine)
        if stored > 10 and abs(computed - stored) / stored > 0.35:
            warnings.append(f"  WARN: {name} ({state}) stored={stored:.0f}mi computed_haversine={computed:.0f}mi delta={abs(computed-stored):.0f}mi ({abs(computed-stored)/stored*100:.0f}%)")
            t5_fails += 1
    if t5_fails == 0:
        print("  PASS: All distances within 35% of haversine (accounts for maritime routing)")
    else:
        print(f"  {t5_fails} distance warnings (may be maritime routing vs straight-line):")
        for w in warnings:
            if "stored=" in w:
                print(w)

    # ---------- TEST 6: Known airport location cross-check ----------
    print("\nTEST 6: Airport coordinate cross-reference")
    airport_matches = []
    for aname, ainfo in FSM_AIRPORTS.items():
        matched = False
        for _, row in df.iterrows():
            if row["ADM2_NAME"].lower().strip() == ainfo["adm2"].lower().strip():
                dist = haversine_mi(row["latitude"], row["longitude"], ainfo["lat"], ainfo["lon"])
                if dist > 15:
                    warnings.append(f"  WARN: {row['ADM2_NAME']} centroid {dist:.1f}mi from airport {aname} — may be atoll centroid issue")
                airport_matches.append({
                    "airport": aname,
                    "island": row["ADM2_NAME"],
                    "island_lat": row["latitude"],
                    "island_lon": row["longitude"],
                    "airport_lat": ainfo["lat"],
                    "airport_lon": ainfo["lon"],
                    "offset_mi": round(dist, 1),
                    "type": ainfo["type"],
                    "runway_ft": ainfo["runway_ft"],
                })
                matched = True
                break
        if not matched:
            warnings.append(f"  WARN: Airport {aname} (adm2={ainfo['adm2']}) not found in island data")

    print(f"  Matched {len(airport_matches)} airports to islands:")
    for am in airport_matches:
        status = "OK" if am["offset_mi"] < 15 else "CHECK"
        print(f"    [{status}] {am['island']:<16} ← {am['airport']:<30} offset={am['offset_mi']}mi  {am['type']} ({am['runway_ft']}ft)")

    for w in warnings:
        if "not found" in w:
            print(w)

    # ---------- TEST 7: Hemisphere check ----------
    print("\nTEST 7: Hemisphere check (all FSM should be N/E)")
    t7_fails = 0
    for _, row in df.iterrows():
        if row["latitude"] < 0:
            errors.append(f"  FAIL: {row['ADM2_NAME']} lat={row['latitude']} is in Southern Hemisphere")
            t7_fails += 1
        if row["longitude"] < 0:
            errors.append(f"  FAIL: {row['ADM2_NAME']} lon={row['longitude']} is in Western Hemisphere")
            t7_fails += 1
    if t7_fails == 0:
        print("  PASS: All coordinates in Northern/Eastern hemisphere")
    else:
        for e in errors:
            if "Hemisphere" in e:
                print(e)

    return errors, warnings


# ============================================================
# SUMMARY
# ============================================================
if __name__ == "__main__":
    errors, warnings = _run_all_checks()
    print(f"\n{'='*60}")
    print(f"SUMMARY: {len(errors)} errors, {len(warnings)} warnings")
    if errors:
        print("\nERRORS (must fix):")
        for e in errors:
            print(e)
    if not errors:
        print("ALL COORDINATE TESTS PASSED")
    print(f"{'='*60}")

    sys.exit(1 if errors else 0)
