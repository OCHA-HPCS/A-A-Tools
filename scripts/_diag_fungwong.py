"""Quick diagnostic for fungwong-phl overlay."""
import sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.initial_impact.run_pipeline import EVENTS, _load_admin_from_baseline

config = EVENTS["fungwong-phl"]
admins = _load_admin_from_baseline("fungwong-phl", config)
print(f"Admin units: {len(admins)}")

if admins:
    # Check bounds
    from shapely.geometry import box
    all_bounds = [a.geometry.bounds for a in admins]
    minx = min(b[0] for b in all_bounds)
    miny = min(b[1] for b in all_bounds)
    maxx = max(b[2] for b in all_bounds)
    maxy = max(b[3] for b in all_bounds)
    print(f"Admin bounds: ({minx:.2f}, {miny:.2f}) - ({maxx:.2f}, {maxy:.2f})")

# Check wind bands bounds
with open(r"data\events\fungwong-phl\impact\hazard_geometry.json") as f:
    hg = json.load(f)

from shapely.geometry import shape
for band_id, geom in hg.get("wind_bands", {}).items():
    try:
        s = shape(geom)
        b = s.bounds
        print(f"Band {band_id}: bounds=({b[0]:.2f}, {b[1]:.2f}) - ({b[2]:.2f}, {b[3]:.2f}), area={s.area:.4f}")
    except Exception as e:
        print(f"Band {band_id}: ERROR {e}")
