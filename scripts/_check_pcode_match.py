"""Compare census and shapefile admin unit names and pcodes."""
import csv
import geopandas as gpd

# Census data with names
print("=== CENSUS DATA (50 entries) ===")
census_rows = []
with open("data/boundaries/slb/slb_population_adm2.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        pop = int(float(row["T_TL"]))
        census_rows.append((row["adm2_Pcode"], row["adm1_Name"], row["adm2_Name"], pop))
        print(f"  {row['adm2_Pcode']:<12} {row['adm1_Name']:<20} {row['adm2_Name']:<35} {pop:>8,}")

print()
print("=== SHAPEFILE DATA (50 entries) ===")
adm2 = gpd.read_file("data/boundaries/slb/adm2/slb_admbnda_adm2.shp")
shp_rows = []
for _, row in adm2.iterrows():
    shp_rows.append((row["ADM2_PCODE"], row["ADM1_NAME"], row["ADM2_NAME"]))
    print(f"  {row['ADM2_PCODE']:<12} {row['ADM1_NAME']:<20} {row['ADM2_NAME']:<35}")

# Now try to match by ADM1 + name similarity
print()
print("=== MATCHING BY PROVINCE (ADM1) ===")
census_by_prov = {}
for pc, prov, name, pop in census_rows:
    census_by_prov.setdefault(prov, []).append((pc, name, pop))

shp_by_prov = {}
for pc, prov, name in shp_rows:
    shp_by_prov.setdefault(prov, []).append((pc, name))

for prov in sorted(set(list(census_by_prov.keys()) + list(shp_by_prov.keys()))):
    c = census_by_prov.get(prov, [])
    s = shp_by_prov.get(prov, [])
    total_pop = sum(x[2] for x in c)
    print(f"\n--- {prov} (Census: {len(c)} units / {total_pop:,}, Shapefile: {len(s)} units) ---")
    print(f"  Census pcodes: {[x[0] for x in c]}")
    print(f"  Census names:  {[x[1] for x in c]}")
    print(f"  SHP pcodes:    {[x[0] for x in s]}")
    print(f"  SHP names:     {[x[1] for x in s]}")
