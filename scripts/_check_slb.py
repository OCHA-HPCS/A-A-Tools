import geopandas as gpd
gdf = gpd.read_file('data/boundaries/slb/adm2/slb_admbnda_adm2.shp')
print(gdf.columns.tolist())
western = gdf[gdf['ADM2_PCODE'].str.startswith('SB0202')]
print(f'\nWestern Province wards ({len(western)}):')
for _, r in western.iterrows():
    print(f"  {r['ADM2_PCODE']} {r['ADM2_NAME']} parent={r.get('ADM1_PCODE','?')}")
print(f'\nAll ADM1 codes:')
print(gdf['ADM1_PCODE'].unique())
print(f'\nWards per province:')
print(gdf.groupby('ADM1_PCODE')['ADM2_PCODE'].count())
