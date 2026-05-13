"""Check PHL admin unit bounds."""
import json
from shapely.geometry import shape

with open("data/baseline/PHL/cod-ab/phl_adm1.geojson") as f:
    adm = json.load(f)

for feat in adm["features"]:
    g = shape(feat["geometry"])
    b = g.bounds
    name = feat["properties"].get("ADM1_EN", "?")
    print(f"{name}: ({b[0]:.2f}, {b[1]:.2f}) - ({b[2]:.2f}, {b[3]:.2f}), valid={g.is_valid}, empty={g.is_empty}, area={g.area:.4f}")
