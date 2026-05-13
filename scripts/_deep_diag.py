"""Deeper diagnostic."""
import json
from shapely.geometry import shape, Point, box
from shapely.validation import make_valid

with open("data/events/fungwong-phl/impact/hazard_geometry.json") as f:
    hg = json.load(f)

wr34 = [wr for wr in hg["wind_radii"] if wr["band_id"] == "wind_34kt"][0]
band34_raw = shape({"type": wr34["type"], "coordinates": wr34["coordinates"]})
band34 = make_valid(band34_raw)
print(f"Band34: valid={band34.is_valid}, type={band34.geom_type}, area={band34.area:.4f}")
print(f"  bounds: {band34.bounds}")

# Try a simple point test
test_pt = Point(124.0, 12.0)  # Should be inside 34kt band (Bicol area)
print(f"\nPoint(124,12) contains: {band34.contains(test_pt)}")
print(f"Point(124,12) within: {test_pt.within(band34)}")

# Try a box that should intersect
test_box = box(123, 11, 125, 13)
print(f"Box(123-125, 11-13) intersects: {band34.intersects(test_box)}")

# Check if band is actually a valid polygon or just lines
print(f"\nBand34 geom_type: {band34.geom_type}")
if hasattr(band34, 'geoms'):
    for i, g in enumerate(band34.geoms):
        print(f"  Sub-geom[{i}]: type={g.geom_type}, valid={g.is_valid}, area={g.area:.6f}, bounds={g.bounds}")
        if i > 5:
            print(f"  ... and {len(list(band34.geoms)) - 6} more")
            break
