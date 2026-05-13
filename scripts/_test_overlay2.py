"""Direct test of overlay for fungwong-phl."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.initial_impact.overlay import (
    build_disjoint_bands,
    overlay_admin_with_bands,
    AdminUnit,
)
from scripts.initial_impact.schemas import HazardGeometry, _read_json
from scripts.initial_impact import paths
from shapely.geometry import shape

# Load hazard geometry
geom_data = _read_json(paths.hazard_geometry_file("fungwong-phl"))
hazard_geometry = HazardGeometry.from_dict(geom_data)

print(f"wind_radii: {len(hazard_geometry.wind_radii)}")

# Build disjoint bands
bands = build_disjoint_bands(hazard_geometry)
print(f"Disjoint bands: {len(bands)}")
for bid, geom in bands.items():
    print(f"  {bid}: bounds={geom.bounds}, area={geom.area:.4f}")

# Load admin
import json
with open("data/baseline/PHL/cod-ab/phl_adm1.geojson") as f:
    adm = json.load(f)

admin_units = []
for feat in adm["features"]:
    props = feat["properties"]
    g = shape(feat["geometry"])
    admin_units.append(AdminUnit(
        iso3="PHL",
        admin_level=1,
        admin_name=props.get("ADM1_EN", ""),
        admin_pcode=props.get("ADM1_PCODE", ""),
        parent_pcode=props.get("ADM0_PCODE", ""),
        geometry=g,
    ))

print(f"\nAdmin units: {len(admin_units)}")

# Test manual intersection
print("\nManual intersection check:")
for au in admin_units:
    for bid, band_geom in bands.items():
        if au.geometry.intersects(band_geom):
            inter = au.geometry.intersection(band_geom)
            print(f"  {au.admin_name} x {bid}: area={inter.area:.6f}")

# Run overlay
print("\nOverlay result:")
records = overlay_admin_with_bands(admin_units, bands, "fungwong-phl")
print(f"Records: {len(records)}")
for r in records[:5]:
    print(f"  {r.admin_name}: max_band={r.max_band}, areas={r.area_km2_by_band}")
