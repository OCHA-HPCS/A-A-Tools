"""Recompute ADM2 centroids from the COD-AB shapefile and update the CSV.

Source: data/boundaries/fsm/adm2/fsm_admbnda_adm2.shp (HDX COD-AB)
Output: data/boundaries/fsm/fsm_adm2_centroids.csv
"""

import csv
import math
from pathlib import Path

import geopandas as gpd

BASE = Path(__file__).resolve().parent.parent
SHP_PATH = BASE / "data" / "boundaries" / "fsm" / "adm2" / "fsm_admbnda_adm2.shp"
CSV_PATH = BASE / "data" / "boundaries" / "fsm" / "fsm_adm2_centroids.csv"


def main():
    # Load shapefile and reproject to WGS84
    gdf = gpd.read_file(SHP_PATH)
    print(f"Loaded shapefile: {len(gdf)} features, CRS={gdf.crs}")
    gdf_wgs84 = gdf.to_crs("EPSG:4326")

    # Compute representative point using the LARGEST sub-polygon
    # (handles MultiPolygons with misattributed parts like Kapingamarangi)
    def _best_representative_point(geom):
        if geom.geom_type == "MultiPolygon":
            largest = max(geom.geoms, key=lambda p: p.area)
            return largest.representative_point()
        return geom.representative_point()

    gdf_wgs84["rep_point"] = gdf_wgs84.geometry.apply(_best_representative_point)

    # Build fresh centroids
    fresh = []
    for _, row in gdf_wgs84.iterrows():
        pt = row["rep_point"]
        fresh.append({
            "adm2_pcode": row["ADM2_PCODE"],
            "adm2_name": row["ADM2_NAME"],
            "adm1_pcode": row["ADM1_PCODE"],
            "centroid_lat": round(pt.y, 6),
            "centroid_lon": round(pt.x, 6),
        })

    fresh.sort(key=lambda r: r["adm2_pcode"])

    # Load existing CSV for comparison
    existing = {}
    if CSV_PATH.exists():
        with open(CSV_PATH, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                existing[r["adm2_pcode"]] = (
                    float(r["centroid_lat"]), float(r["centroid_lon"])
                )

    # Compare and report
    print(f"\n{'PCODE':<8} {'NAME':<16} {'FRESH_LAT':>10} {'FRESH_LON':>11}"
          f" {'OLD_LAT':>10} {'OLD_LON':>11} {'DIST':>7} STATUS")
    print("-" * 90)

    mismatches = 0
    for rec in fresh:
        pc = rec["adm2_pcode"]
        flat, flon = rec["centroid_lat"], rec["centroid_lon"]
        old = existing.get(pc)
        if old:
            dist = math.sqrt((flat - old[0])**2 + (flon - old[1])**2)
            status = "CHANGED" if dist > 0.001 else "ok"
            if dist > 0.001:
                mismatches += 1
            print(f"{pc:<8} {rec['adm2_name']:<16} {flat:10.6f} {flon:11.6f}"
                  f" {old[0]:10.6f} {old[1]:11.6f} {dist:7.4f} {status}")
        else:
            mismatches += 1
            print(f"{pc:<8} {rec['adm2_name']:<16} {flat:10.6f} {flon:11.6f}"
                  f" {'---':>10} {'---':>11} {'---':>7} NEW")

    print(f"\nTotal changes: {mismatches}")

    # Write fresh CSV
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "adm2_pcode", "adm2_name", "adm1_pcode", "centroid_lat", "centroid_lon"
        ])
        w.writeheader()
        w.writerows(fresh)

    print(f"\nWrote {len(fresh)} records to {CSV_PATH}")


if __name__ == "__main__":
    main()
