"""Check spatial overlap between wind bands and PHL admin units."""
import json
from shapely.geometry import shape

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

with open("data/baseline/PHL/cod-ab/phl_adm1.geojson") as f:
    adm = json.load(f)

print(f"Admin features: {len(adm['features'])}")

for band_id, geom in hg.get("wind_bands", {}).items():
    s = shape(geom)
    b = s.bounds
    print(f"{band_id}: bounds=({b[0]:.1f}, {b[1]:.1f}) - ({b[2]:.1f}, {b[3]:.1f})")
    
    count = 0
    for feat in adm["features"]:
        ag = shape(feat["geometry"])
        if s.intersects(ag):
            count += 1
            name = feat["properties"].get("ADM1_EN", feat["properties"].get("adm1_name", "?"))
            print(f"  Intersects: {name}")
    print(f"  Total: {count}")
