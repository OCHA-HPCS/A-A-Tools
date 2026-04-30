"""Compare severity scoring using different housing baseline denominators.

Compares: IDA self-reported total vs OSM buildings vs Census HH estimate.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ida.core import load_ida, si, load_pcodes, match_pc
from ida.corrections import apply_corrections

BASE = Path(__file__).resolve().parent.parent

def phase(pct):
    if pct >= 90: return 5
    if pct >= 60: return 4
    if pct >= 30: return 3
    if pct > 0: return 2
    return 1

def main():
    import geopandas as gpd

    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]

    ida_h = defaultdict(lambda: {"h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0})
    for r in sinlaku:
        m = r.get("official", r["municipality"])
        ida_h[m]["h_ok"] += si(r["h_ok"]) or 0
        ida_h[m]["h_min"] += si(r["h_minor"]) or 0
        ida_h[m]["h_maj"] += si(r["h_major"]) or 0
        ida_h[m]["h_dst"] += si(r["h_destroyed"]) or 0

    gdf = gpd.read_file(str(BASE / "data/baseline/buildings/fsm_bldg_bld_py_s0_openstreetmap_pp_buildings.shp"))
    chuuk = gdf[gdf["ADM1_PCODE"] == "FM2"]
    osm_counts = chuuk.groupby("ADM2_EN").size().to_dict()

    pop_data = {}
    with open(BASE / "data/boundaries/fsm/fsm_population_adm2.csv", "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["adm1_Pcode"] == "FM2":
                pop_data[row["adm2_Name"].strip()] = int(row.get("T_TL_2023") or 0)

    print("=" * 80)
    print("SEVERITY IMPACT COMPARISON — Alternative Housing Baselines")
    print("Indicator: pct_destroyed_plus_major (Housing pillar, 25% weight)")
    print("=" * 80)
    print()
    print("Denominators:")
    print("  IDA  = self-reported h_ok + h_minor + h_major + h_destroyed")
    print("  OSM  = OpenStreetMap building count per municipality")
    print("  HH   = Census 2023 population / 4.5 (avg household size)")
    print()
    print(f"{'Municipality':<15} {'IDA%':>6} {'OSM%':>6} {'HH%':>6}  "
          f"{'IDA_Ph':>6} {'OSM_Ph':>6} {'HH_Ph':>5}  {'Flag'}")
    print("-" * 75)

    changes = 0
    for m in sorted(ida_h.keys()):
        h = ida_h[m]
        ida_total = h["h_ok"] + h["h_min"] + h["h_maj"] + h["h_dst"]
        ida_dmg = h["h_dst"] + h["h_maj"]  # destroyed+major for severity
        if ida_total == 0:
            continue
        osm = osm_counts.get(m, 0)
        pop = pop_data.get(m, 0)
        hh_est = round(pop / 4.5) if pop else 0

        ida_pct = ida_dmg / ida_total * 100 if ida_total else 0
        osm_pct = ida_dmg / osm * 100 if osm else 0
        hh_pct = ida_dmg / hh_est * 100 if hh_est else 0

        ida_s = phase(ida_pct)
        osm_s = phase(osm_pct)
        hh_s = phase(hh_pct)
        diff = ""
        if ida_s != osm_s or ida_s != hh_s:
            diff = "<< DIFFERS"
            changes += 1

        print(f"{m:<15} {ida_pct:>5.1f}% {osm_pct:>5.1f}% {hh_pct:>5.1f}%  "
              f"{'Ph'+str(ida_s):>6} {'Ph'+str(osm_s):>6} {'Ph'+str(hh_s):>5}  {diff}")

    print("-" * 75)
    print(f"\nMunicipalities where severity phase DIFFERS by baseline: {changes}")
    print()

    # Summary: which municipalities have IDA total >> OSM (h_ok unreliable)
    print("=" * 80)
    print("RELIABILITY FLAGS — IDA total vs OSM baseline")
    print("=" * 80)
    print()
    print(f"{'Municipality':<15} {'IDA_tot':>7} {'OSM':>5} {'Ratio':>7}  {'Assessment'}")
    print("-" * 65)
    for m in sorted(ida_h.keys()):
        h = ida_h[m]
        ida_total = h["h_ok"] + h["h_min"] + h["h_maj"] + h["h_dst"]
        if ida_total == 0:
            continue
        osm = osm_counts.get(m, 0)
        if osm == 0:
            print(f"{m:<15} {ida_total:>7} {'N/A':>5} {'N/A':>7}  No OSM data (outer island)")
            continue
        ratio = ida_total / osm
        flag = ""
        if ratio > 1.3:
            flag = "OVER-REPORTED (h_ok unreliable)"
        elif ratio < 0.3:
            flag = "Under-coverage (partial assessment)"
        elif ratio < 0.7:
            flag = "Moderate coverage"
        else:
            flag = "OK — plausible"
        print(f"{m:<15} {ida_total:>7} {osm:>5} {ratio:>6.1f}x  {flag}")


if __name__ == "__main__":
    main()
