"""Check if wind bands reach PHL."""
import json
from shapely.geometry import shape

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

for wr in hg.get("wind_radii", []):
    s = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
    b = s.bounds
    print(f"{wr['band_id']}: west={b[0]:.2f}, south={b[1]:.2f}, east={b[2]:.2f}, north={b[3]:.2f}")

# PHL eastern extent: ~127E at furthest
# Check if 34kt band (widest) reaches 127E or further west
print()
print("PHL eastern provinces extend to ~127E at most")
wr34 = [wr for wr in hg.get("wind_radii", []) if wr["band_id"] == "wind_34kt"][0]
s34 = shape({"type": wr34["type"], "coordinates": wr34["coordinates"]})
print(f"34kt band western extent: {s34.bounds[0]:.2f}")
print(f"Gap to PHL: {s34.bounds[0] - 127:.2f} degrees ({(s34.bounds[0] - 127) * 111:.0f} km)")
