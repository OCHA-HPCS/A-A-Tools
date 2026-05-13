"""Check near-miss admin units with names, provinces, and populations."""
import json, csv
from shapely.geometry import shape
from shapely.ops import unary_union
import geopandas as gpd

# Load wind 34kt polygon
hg = json.load(open("data/events/maila-slb/impact/hazard_geometry.json"))
wind34 = None
for wr in hg["wind_radii"]:
    if wr["band_id"] == "wind_34kt":
        geom = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
        wind34 = unary_union(geom)

# Load admin boundaries
adm2 = gpd.read_file("data/boundaries/slb/adm2/slb_admbnda_adm2.shp")
adm2 = adm2.to_crs(epsg=4326)

# Print column names to find the right ones
print("Columns:", list(adm2.columns))
print()

# Load census data
census = {}
with open("data/boundaries/slb/slb_population_adm2.csv", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    print("Census columns:", reader.fieldnames)
    for row in reader:
        pcode = row.get("adm2_Pcode", row.get("ADM2_PCODE", ""))
        pop = row.get("T_TL", row.get("total", "0"))
        try:
            census[pcode] = int(float(pop))
        except:
            census[pcode] = 0

print(f"\nCensus has {len(census)} entries, total pop: {sum(census.values()):,}")
print()

# Analyze each admin unit
print("=== ALL ADM2 UNITS SORTED BY DISTANCE TO 34KT WIND ===")
print(f"{'Status':<12} {'Pcode':<12} {'Province':<20} {'Name':<30} {'Pop':>8} {'Dist/Overlap':>15}")
print("-" * 100)

results = []
for _, row in adm2.iterrows():
    g = row.geometry
    # Try various column name patterns
    pcode = ""
    for col in ["ADM2_PCODE", "adm2_Pcode", "adm2Pcode"]:
        if col in row.index:
            pcode = str(row[col])
            break
    
    name = ""
    for col in ["ADM2_EN", "adm2_en", "adm2Name_en", "ADM2_NAME"]:
        if col in row.index:
            name = str(row[col])
            break
    
    prov = ""
    for col in ["ADM1_EN", "adm1_en", "adm1Name_en", "ADM1_NAME"]:
        if col in row.index:
            prov = str(row[col])
            break
    
    pop = census.get(pcode, 0)
    
    intersects = g.intersects(wind34)
    if intersects:
        intersection = g.intersection(wind34)
        frac = intersection.area / g.area * 100
        results.append(("HIT", pcode, prov, name, pop, 0, frac))
    else:
        dist_deg = g.distance(wind34)
        dist_km = dist_deg * 111.32
        results.append(("MISS", pcode, prov, name, pop, dist_km, 0))

# Sort: HITs first (by overlap desc), then MISSes by distance asc
results.sort(key=lambda x: (0 if x[0] == "HIT" else 1, -x[6] if x[0] == "HIT" else x[5]))

total_hit_pop = 0
total_near_miss_pop = 0
for status, pcode, prov, name, pop, dist_km, frac in results:
    if status == "HIT":
        total_hit_pop += pop
        print(f"{'HIT':<12} {pcode:<12} {prov:<20} {name:<30} {pop:>8,} {f'{frac:.0f}% overlap':>15}")
    elif dist_km < 200:
        total_near_miss_pop += pop
        print(f"{'NEAR-MISS':<12} {pcode:<12} {prov:<20} {name:<30} {pop:>8,} {f'{dist_km:.1f} km':>15}")

print()
print(f"Direct HIT population (census): {total_hit_pop:,}")
print(f"Near-miss (<200km) population:   {total_near_miss_pop:,}")
print(f"Combined total:                  {total_hit_pop + total_near_miss_pop:,}")
