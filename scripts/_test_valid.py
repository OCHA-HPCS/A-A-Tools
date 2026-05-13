"""Test with make_valid."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid

with open("data/baseline/PHL/cod-ab/phl_adm1.geojson") as f:
    adm = json.load(f)

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

wr34 = [wr for wr in hg["wind_radii"] if wr["band_id"] == "wind_34kt"][0]
band34 = shape({"type": wr34["type"], "coordinates": wr34["coordinates"]})
print(f"Band 34kt: valid={band34.is_valid}")
band34 = make_valid(band34)
print(f"After make_valid: valid={band34.is_valid}, type={band34.geom_type}")

for feat in adm["features"]:
    name = feat["properties"].get("ADM1_EN", "")
    g = shape(feat["geometry"])
    if g.intersects(band34):
        inter = g.intersection(band34)
        print(f"  {name}: intersects! area={inter.area:.4f}")
