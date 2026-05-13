"""Inspect hazard geometry wind_radii."""
import json

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

wr = hg.get("wind_radii", [])
print(f"wind_radii: {len(wr)} entries")

if wr:
    print(f"First entry keys: {list(wr[0].keys())}")
    for i, r in enumerate(wr[:5]):
        bid = r.get("band_id")
        gtype = r.get("type")
        coords = r.get("coordinates", [])
        print(f"  [{i}] band_id={bid}, type={gtype}, coords_len={len(coords)}")
else:
    print("NO wind_radii found!")
    
# Also check sinlaku for comparison
with open("data/events/sinlaku-fsm/impact/hazard_geometry.json") as f:
    hg2 = json.load(f)
wr2 = hg2.get("wind_radii", [])
print(f"\nsinlaku wind_radii: {len(wr2)} entries")
if wr2:
    print(f"First entry keys: {list(wr2[0].keys())}")
    r = wr2[0]
    print(f"  band_id={r.get('band_id')}, type={r.get('type')}")
