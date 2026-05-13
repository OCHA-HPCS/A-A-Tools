"""Check wind polygon spatial extent for SLB."""
import json
from shapely.geometry import shape
from shapely.ops import unary_union

hg = json.load(open("data/events/maila-slb/impact/hazard_geometry.json"))

for wr in hg["wind_radii"]:
    geom = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
    union = unary_union(geom) if geom.geom_type == "MultiPolygon" else geom
    b = union.bounds  # minx, miny, maxx, maxy
    bid = wr["band_id"]
    print(f"{bid}: bounds=({b[0]:.2f}, {b[1]:.2f}, {b[2]:.2f}, {b[3]:.2f})  area={union.area:.2f} deg2")

# Track extent
tps = hg["track_points"]
lats = [t["lat"] for t in tps]
lons = [t["lon"] for t in tps]
print(f"Track extent: lon=[{min(lons):.2f}, {max(lons):.2f}] lat=[{min(lats):.2f}, {max(lats):.2f}]")
print(f"Track points: {len(tps)}")

# Now check where Isabel Province is relative to wind radii
import geopandas as gpd
adm2 = gpd.read_file("data/boundaries/slb/adm2/slb_admbnda_adm2.shp")
adm2 = adm2.to_crs(epsg=4326)

# Get the 34kt union
wind34 = None
for wr in hg["wind_radii"]:
    if wr["band_id"] == "wind_34kt":
        geom = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
        wind34 = unary_union(geom) if geom.geom_type == "MultiPolygon" else geom

print("\n--- ADM2 units and distance to 34kt wind ---")
for _, row in adm2.iterrows():
    g = row.geometry
    centroid = g.centroid
    name = row.get("ADM2_EN", row.get("adm2_en", "?"))
    prov = row.get("ADM1_EN", row.get("adm1_en", "?"))
    pcode = row.get("ADM2_PCODE", row.get("adm2_Pcode", "?"))
    
    intersects = g.intersects(wind34) if wind34 else False
    if not intersects and wind34:
        dist_deg = g.distance(wind34)
        dist_km = dist_deg * 111.32
        if dist_km < 200:  # Only show units within 200km
            print(f"  NEAR-MISS: {name} ({prov}) [{pcode}] - {dist_km:.1f} km from 34kt")
    elif intersects:
        intersection = g.intersection(wind34)
        frac = intersection.area / g.area * 100
        print(f"  HIT: {name} ({prov}) [{pcode}] - {frac:.0f}% overlap")
