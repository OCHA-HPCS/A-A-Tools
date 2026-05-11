"""Quick analysis of official IDA data for SA update."""
import sys
sys.path.insert(0, ".")
from ida.official_data import load_official_ida, aggregate_official, si
from ida.core import load_pcodes

records = load_official_ida()
pcm = load_pcodes()
muni_agg, totals = aggregate_official(records, pcm)

# Regional breakdown
regions = {}
for m, agg in muni_agg.items():
    region = agg.get("region", "Unknown")
    if region not in regions:
        regions[region] = {
            "pop": 0, "hh": 0, "dead": 0, "sick": 0,
            "h_dst": 0, "h_maj": 0, "h_min": 0, "h_ok": 0,
            "disp": 0, "munis": 0, "missing": 0, "inj": 0,
        }
    regions[region]["munis"] += 1
    for k in ["pop", "hh", "dead", "sick", "h_dst", "h_maj", "h_min", "h_ok", "disp", "missing", "inj"]:
        regions[region][k] += agg.get(k, 0)

print("=== OFFICIAL IDA - Regional Summary ===")
for r, d in sorted(regions.items()):
    total_h = d["h_ok"] + d["h_min"] + d["h_maj"] + d["h_dst"]
    dmg = d["h_min"] + d["h_maj"] + d["h_dst"]
    pct = round(dmg / total_h * 100) if total_h else 0
    print(f"  {r} ({d['munis']} munis): Pop={d['pop']:,} HH={d['hh']:,} "
          f"Destroyed={d['h_dst']:,} Major={d['h_maj']:,} Partial={d['h_min']:,} "
          f"OK={d['h_ok']:,} [{pct}% damaged] IDPs={d['disp']:,} Dead={d['dead']} Sick={d['sick']:,}")

print("\n=== Top 10 Municipalities by Destroyed ===")
by_dst = sorted(muni_agg.items(), key=lambda x: x[1]["h_dst"], reverse=True)[:10]
for m, a in by_dst:
    print(f"  {m}: Destroyed={a['h_dst']} Major={a['h_maj']} Partial={a['h_min']} "
          f"OK={a['h_ok']} Pop={a['pop']:,} IDPs={a['disp']:,}")

print("\n=== Top 10 Municipalities by Displaced ===")
by_disp = sorted(muni_agg.items(), key=lambda x: x[1]["disp"], reverse=True)[:10]
for m, a in by_disp:
    print(f"  {m}: IDPs={a['disp']:,} Pop={a['pop']:,} Destroyed={a['h_dst']}")

print("\n=== STATEWIDE TOTALS ===")
total_h = totals["h_ok"] + totals["h_min"] + totals["h_maj"] + totals["h_dst"]
total_dmg = totals["h_min"] + totals["h_maj"] + totals["h_dst"]
print(f"  Population assessed: {totals['pop']:,}")
print(f"  Households assessed: {totals['hh']:,}")
print(f"  Houses assessed: {total_h:,}")
print(f"  Houses damaged: {total_dmg:,} ({round(total_dmg/total_h*100)}%)")
print(f"    Partially damaged: {totals['h_min']:,}")
print(f"    Major damage: {totals['h_maj']:,}")
print(f"    Destroyed: {totals['h_dst']:,}")
print(f"  Houses undamaged: {totals['h_ok']:,}")
print(f"  Displaced: {totals['disp']:,}")
print(f"  Dead: {totals['dead']}")
print(f"  Injured: {totals['inj']}")
print(f"  Missing: {totals['miss']}")
print(f"  Sick: {totals['sick']:,}")
print(f"  Municipalities: {len(muni_agg)}")

# Sub-regional breakdown
print("\n=== Sub-Regional Breakdown ===")
sub_regions = {}
for m, agg in muni_agg.items():
    sub = agg.get("sub_group", "") or agg.get("region", "Unknown")
    if sub not in sub_regions:
        sub_regions[sub] = {
            "region": agg.get("region", ""), "pop": 0, "hh": 0, "dead": 0,
            "sick": 0, "h_dst": 0, "h_maj": 0, "h_min": 0, "h_ok": 0,
            "disp": 0, "munis": 0,
        }
    sub_regions[sub]["munis"] += 1
    for k in ["pop", "hh", "dead", "sick", "h_dst", "h_maj", "h_min", "h_ok", "disp"]:
        sub_regions[sub][k] += agg.get(k, 0)

for sr, d in sorted(sub_regions.items(), key=lambda x: -x[1]["h_dst"]):
    total_h = d["h_ok"] + d["h_min"] + d["h_maj"] + d["h_dst"]
    print(f"  {sr} [{d['region']}] ({d['munis']} munis): "
          f"Pop={d['pop']:,} Dest={d['h_dst']} Maj={d['h_maj']} "
          f"Part={d['h_min']} OK={d['h_ok']} IDPs={d['disp']:,} "
          f"Dead={d['dead']} Sick={d['sick']:,}")
