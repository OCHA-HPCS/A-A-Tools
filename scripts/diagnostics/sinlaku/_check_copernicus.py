"""Quick cross-check of processed Copernicus outputs against source shapefiles."""
import pandas as pd
import json
import geopandas as gpd

base = "data/events/sinlaku-fsm/sat-imagery"
proc = f"{base}/processed"
shp = f"{base}/chuuk_evnt_dmg_pt_s0_copernicus_pp"

# BUILTUP
src = gpd.read_file(f"{shp}/chuuk_evnt_dmg_pt_s0_copernicus_pp_builtup.shp")
csv = pd.read_csv(f"{proc}/copernicus_builtup_damage.csv")
geo = gpd.read_file(f"{proc}/copernicus_builtup_damage.geojson")
print("=== BUILTUP ===")
print(f"Source SHP rows: {len(src)}, CSV rows: {len(csv)}, GeoJSON rows: {len(geo)}")
print(f"CSV cols: {list(csv.columns)}")
print(f"Source damage values: {sorted(src['damage_gra'].unique())}")
print(f"CSV damage values:    {sorted(csv['damage_grade'].unique())}")
print(f"Lat range: {csv['latitude'].min():.5f} - {csv['latitude'].max():.5f}")
print(f"Lon range: {csv['longitude'].min():.5f} - {csv['longitude'].max():.5f}")
print(f"Source bbox: {src.total_bounds}")
if "ADM1NAME" in csv.columns:
    print(f"ADM1 states: {csv['ADM1NAME'].unique()}")
    print(f"Null ADM1: {csv['ADM1NAME'].isna().sum()}")

# TRANSPORT
src_t = gpd.read_file(f"{shp}/chuuk_evnt_dmg_ln_s0_copernicus_pp_transport.shp")
csv_t = pd.read_csv(f"{proc}/copernicus_transport_damage.csv")
print(f"\n=== TRANSPORT ===")
print(f"Source rows: {len(src_t)}, CSV rows: {len(csv_t)}")
print(f"Has length_m: {'length_m' in csv_t.columns}, Has WKT: {'geometry_wkt' in csv_t.columns}")
print(f"Length range: {csv_t['length_m'].min():.1f} - {csv_t['length_m'].max():.1f}")

# OBSERVED
src_o = gpd.read_file(f"{shp}/chuuk_evnt_dmg_py_s0_copernicus_pp_observedarea.shp")
csv_o = pd.read_csv(f"{proc}/copernicus_observed_areas.csv")
print(f"\n=== OBSERVED ===")
print(f"Source rows: {len(src_o)}, CSV rows: {len(csv_o)}")

# SUMMARY JSON
with open(f"{proc}/copernicus_summary.json") as f:
    s = json.load(f)
print(f"\n=== SUMMARY JSON ===")
print(json.dumps(s, indent=2))
