"""Minimal intersection test."""
import json
from shapely.geometry import shape

with open("data/baseline/PHL/cod-ab/phl_adm1.geojson") as f:
    adm = json.load(f)

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

# Get 34kt band
wr34 = [wr for wr in hg["wind_radii"] if wr["band_id"] == "wind_34kt"][0]
band34 = shape({"type": wr34["type"], "coordinates": wr34["coordinates"]})
print(f"Band 34kt: valid={band34.is_valid}, empty={band34.is_empty}, bounds={band34.bounds}")

# Get Region V (Bicol) - should overlap
for feat in adm["features"]:
    name = feat["properties"].get("ADM1_EN", "")
    if "Bicol" in name or "Eastern" in name:
        g = shape(feat["geometry"])
        print(f"\n{name}: valid={g.is_valid}, empty={g.is_empty}, bounds={g.bounds}")
        print(f"  intersects band34: {g.intersects(band34)}")
        print(f"  band34.intersects(g): {band34.intersects(g)}")
        # Try prepared geometry
        from shapely.prepared import prep
        pg = prep(band34)
        print(f"  prepared.intersects: {pg.intersects(g)}")
        # Try with buffer
        gb = g.buffer(0)
        print(f"  buffered.intersects: {gb.intersects(band34)}")
