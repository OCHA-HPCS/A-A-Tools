"""One-off spatial analysis: Copernicus EMS damage by municipality."""
import geopandas as gpd
import pandas as pd

BASE = "data/events/sinlaku-fsm/sat-imagery/processed"
ADM2 = "data/boundaries/fsm/adm2/fsm_admbnda_adm2.shp"

adm2 = gpd.read_file(ADM2)
chuuk = adm2[adm2["ADM1_PCODE"] == "FM2"].copy()

# --- Building damage ---
dmg = gpd.read_file(f"{BASE}/copernicus_builtup_damage.geojson").to_crs(chuuk.crs)

# sjoin with nearest fallback
joined = gpd.sjoin(dmg, chuuk[["ADM2_NAME", "ADM2_PCODE", "geometry"]], how="left", predicate="within")
unmatched_mask = joined["ADM2_NAME"].isna()
for idx in joined[unmatched_mask].index:
    pt = joined.loc[idx, "geometry"]
    nearest_idx = chuuk.geometry.distance(pt).idxmin()
    joined.loc[idx, "ADM2_NAME"] = chuuk.loc[nearest_idx, "ADM2_NAME"]

ct = pd.crosstab(joined["ADM2_NAME"], joined["damage_grade"])
for col in ["Destroyed", "Damaged", "Possibly damaged"]:
    if col not in ct.columns:
        ct[col] = 0
ct = ct[["Destroyed", "Damaged", "Possibly damaged"]]
ct["total"] = ct.sum(axis=1)
ct = ct.sort_values("total", ascending=False)
print("=== BUILDING DAMAGE BY MUNICIPALITY ===")
print(ct.to_string())
print(f"\nTotals: {ct['Destroyed'].sum()} destroyed, {ct['Damaged'].sum()} damaged, {ct['Possibly damaged'].sum()} possibly damaged, {ct['total'].sum()} total")

# --- Transport ---
tr = gpd.read_file(f"{BASE}/copernicus_transport_damage.geojson").to_crs(chuuk.crs)
tr_clipped = gpd.overlay(tr, chuuk[["ADM2_NAME", "ADM2_PCODE", "geometry"]], how="intersection")
tr_clipped["length_km"] = tr_clipped.geometry.to_crs("EPSG:32656").length / 1000
t_by_muni = tr_clipped.groupby("ADM2_NAME")["length_km"].sum().sort_values(ascending=False)
print("\n=== AFFECTED ROADS BY MUNICIPALITY (km) ===")
print(t_by_muni.round(1).to_string())
print(f"Total: {t_by_muni.sum():.1f} km")

# --- Landslides ---
obs = gpd.read_file(f"{BASE}/copernicus_observed_areas.geojson").to_crs(chuuk.crs)
ls = obs[obs["observation_type"] == "Landslide"].copy()
ls_join = gpd.overlay(ls, chuuk[["ADM2_NAME", "ADM2_PCODE", "geometry"]], how="intersection")
ls_join["area_ha"] = ls_join.geometry.to_crs("EPSG:32656").area / 10000
ls_ct = ls_join.groupby("ADM2_NAME")["area_ha"].sum().sort_values(ascending=False)
print("\n=== LANDSLIDES BY MUNICIPALITY (ha) ===")
print(ls_ct.round(2).to_string())
print(f"Total: {ls_ct.sum():.2f} ha ({len(ls)} polygons)")

# --- Residential vs Non-residential breakdown ---
res = pd.crosstab(joined["ADM2_NAME"], [joined["object_category"], joined["damage_grade"]])
print("\n=== BY CATEGORY AND MUNICIPALITY ===")
print(res.to_string())
