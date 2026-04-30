"""Examine key extracted shapefiles from ppkx."""
import geopandas as gpd
from collections import Counter

# Ports
ports = gpd.read_file("data/undac_extract/ppkx_extract/commondata/232_tran/chuuk_tran_por_pt_s0_fsmatlas_pp_ports.shp")
print("PORTS:")
print(ports.to_string())

# Copernicus damage - built-up
print("\nCopernicus damage (built-up):")
dmg = gpd.read_file("data/undac_extract/ppkx_extract/commondata/213_evnt/chuuk_evnt_dmg_pt_s0_copernicus_pp_builtup.shp")
print(f"  Total: {len(dmg)} features")
print(f"  Damage grades: {dict(Counter(dmg['damage_gra']))}")
print(dmg[["obj_type", "damage_gra", "det_method"]].head(10).to_string())

# Copernicus transport damage
print("\nCopernicus transport damage:")
tdmg = gpd.read_file("data/undac_extract/ppkx_extract/commondata/213_evnt/chuuk_evnt_dmg_ln_s0_copernicus_pp_transport.shp")
print(f"  Total: {len(tdmg)} features")
print(f"  Damage grades: {dict(Counter(tdmg['damage_gra']))}")

# Settlements
print("\nSettlements (Chuuk only):")
stl = gpd.read_file("data/undac_extract/ppkx_extract/commondata/229_stle/fsm_stle_stl_pt_s0_openstreetmap_pp_settlements.shp")
chuuk = stl[stl["ADM1_PCODE"] == "FM2"]
print(f"  Total Chuuk settlements: {len(chuuk)}")
print(chuuk[["name", "ADM2_PCODE", "population"]].head(20).to_string())

# ADM2 municipalities with geometry
print("\nADM2 municipalities:")
adm2 = gpd.read_file("data/undac_extract/ppkx_extract/commondata/202_admn/fsm_admn_ad2_py_s1_gov_pp_municipalities.shp")
chuuk_adm2 = adm2[adm2["ADM1_PCODE"] == "FM2"]
print(f"  Total: {len(adm2)}, Chuuk: {len(chuuk_adm2)}")
print(chuuk_adm2[["ADM2_EN", "ADM2_PCODE", "area_km2"]].to_string())
