"""Check SLB boundary files for P-codes."""
import os, sys
try:
    import geopandas as gpd
except ImportError:
    print("geopandas not available"); sys.exit(1)

BASE = os.path.join(os.path.dirname(__file__), "..")
slb_dir = os.path.join(BASE, "data", "boundaries", "slb")

for f in sorted(os.listdir(slb_dir)):
    if not f.endswith(".shp"):
        continue
    path = os.path.join(slb_dir, f)
    gdf = gpd.read_file(path)
    print(f"\n{f}: {len(gdf)} features")
    print(f"  Columns: {list(gdf.columns)}")
    # Show all rows for admin name/pcode columns
    name_cols = [c for c in gdf.columns if "name" in c.lower() or "pcode" in c.lower() or "pcod" in c.lower()]
    if name_cols:
        print(gdf[name_cols].to_string())
