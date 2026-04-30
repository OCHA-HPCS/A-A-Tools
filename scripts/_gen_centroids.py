"""Generate ADM2 centroids from shapefile for reference."""
import csv
import geopandas as gpd

gdf = gpd.read_file("data/boundaries/fsm/adm2/fsm_admbnda_adm2.shp")
# Reproject to WGS84 for lat/lon
gdf = gdf.to_crs(epsg=4326)

# Compute centroids in WGS84
gdf["centroid_lon"] = gdf.geometry.centroid.x
gdf["centroid_lat"] = gdf.geometry.centroid.y

# Write CSV
out_path = "data/boundaries/fsm/fsm_adm2_centroids.csv"
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["adm2_pcode", "adm2_name", "adm1_pcode", "centroid_lat", "centroid_lon"])
    for _, row in gdf.iterrows():
        w.writerow([
            row["ADM2_PCODE"],
            row["ADM2_NAME"],
            row["ADM1_PCODE"],
            round(row["centroid_lat"], 6),
            round(row["centroid_lon"], 6),
        ])

print(f"Wrote {len(gdf)} centroids to {out_path}")
print()
# Show Chuuk (FM2xx)
for _, row in gdf[gdf["ADM1_PCODE"] == "FM2"].iterrows():
    print(f"{row['ADM2_PCODE']:8s} {row['ADM2_NAME']:20s} lat={row['centroid_lat']:.6f} lon={row['centroid_lon']:.6f}")
