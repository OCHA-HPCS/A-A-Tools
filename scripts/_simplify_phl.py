"""Simplify PHL admin1 boundaries for overlay - reduce geometry detail."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import geopandas as gpd

src = ROOT / "data" / "boundaries" / "phl" / "phl_admbnda_adm1_psa_namria_20231106.shp"
dest = ROOT / "data" / "baseline" / "PHL" / "cod-ab" / "phl_adm1.geojson"

print(f"Loading {src}...")
gdf = gpd.read_file(str(src))
print(f"  {len(gdf)} features, columns: {list(gdf.columns)}")

# Simplify geometries (0.01 degrees ~ 1km tolerance)
print("Simplifying geometries (0.01 degree tolerance)...")
gdf.geometry = gdf.geometry.simplify(0.01, preserve_topology=True)

# Ensure WGS84
if gdf.crs and not gdf.crs.is_geographic:
    gdf = gdf.to_crs("EPSG:4326")

# Remove old file
if dest.exists():
    dest.unlink()

print(f"Writing simplified GeoJSON...")
gdf.to_file(str(dest), driver="GeoJSON")
size_mb = dest.stat().st_size / 1024 / 1024
print(f"  Written: {size_mb:.1f} MB (from original shapefile)")
