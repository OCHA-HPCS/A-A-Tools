"""Test Region V (Bicol) directly against sub-geom[5]."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

wr34 = [wr for wr in hg["wind_radii"] if wr["band_id"] == "wind_34kt"][0]
band34 = make_valid(shape({"type": wr34["type"], "coordinates": wr34["coordinates"]}))

# Get sub-geom[5] directly
subgeom5 = list(band34.geoms)[5]
print(f"Sub-geom[5]: bounds={subgeom5.bounds}")

with open("data/baseline/PHL/cod-ab/phl_adm1.geojson") as f:
    adm = json.load(f)

for feat in adm["features"]:
    name = feat["properties"].get("ADM1_EN", "")
    if "Bicol" in name:
        g = shape(feat["geometry"])
        print(f"\n{name}: bounds={g.bounds}")
        print(f"  intersects sub5: {g.intersects(subgeom5)}")
        print(f"  intersects band34: {g.intersects(band34)}")
        
        # Check each sub-geom
        for i, sg in enumerate(band34.geoms):
            if g.intersects(sg):
                print(f"  Intersects sub-geom[{i}]!")
        
        # Try buffer(0) on both
        g2 = g.buffer(0)
        b2 = band34.buffer(0)
        print(f"  buffered intersects: {g2.intersects(b2)}")
