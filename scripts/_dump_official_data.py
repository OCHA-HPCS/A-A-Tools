"""Dump official IDA municipality-level data for SA update."""
import sys
sys.path.insert(0, ".")
from ida.official_data import load_official_ida
from ida.core import si

recs = load_official_ida()
print(f"Total municipalities: {len(recs)}")
print()

# Sort by destroyed descending
recs_sorted = sorted(recs, key=lambda x: -(si(x.get("h_destroyed")) or 0))

hdr = f"{'Municipality':<15} {'Region':<12} {'Pop':>8} {'HH':>6} {'Dest':>6} {'Major':>6} {'Part':>6} {'OK':>6} {'IDPs':>6} {'Dead':>5} {'Sick':>5}"
print(hdr)
print("-" * len(hdr))

for r in recs_sorted:
    m = r.get("municipality_clean", "?")
    reg = (r.get("region") or "?")[:11]
    pop = si(r.get("pop")) or 0
    hh = si(r.get("hh")) or 0
    hd = si(r.get("h_destroyed")) or 0
    hm = si(r.get("h_major")) or 0
    hp = si(r.get("h_minor")) or 0
    ho = si(r.get("h_ok")) or 0
    idp = si(r.get("disp_pop")) or 0
    dead = si(r.get("dead")) or 0
    sick = si(r.get("sick")) or 0
    print(f"{m:<15} {reg:<12} {pop:>8} {hh:>6} {hd:>6} {hm:>6} {hp:>6} {ho:>6} {idp:>6} {dead:>5} {sick:>5}")

# Totals
print("-" * len(hdr))
tp = sum(si(r.get("pop")) or 0 for r in recs)
th = sum(si(r.get("hh")) or 0 for r in recs)
td = sum(si(r.get("h_destroyed")) or 0 for r in recs)
tm = sum(si(r.get("h_major")) or 0 for r in recs)
tprt = sum(si(r.get("h_minor")) or 0 for r in recs)
tok = sum(si(r.get("h_ok")) or 0 for r in recs)
tidp = sum(si(r.get("disp_pop")) or 0 for r in recs)
tdead = sum(si(r.get("dead")) or 0 for r in recs)
tsick = sum(si(r.get("sick")) or 0 for r in recs)
print(f"{'TOTAL':<15} {'':12} {tp:>8} {th:>6} {td:>6} {tm:>6} {tprt:>6} {tok:>6} {tidp:>6} {tdead:>5} {tsick:>5}")

# Regional aggregation
print("\n\nREGIONAL SUMMARY:")
regions = {}
for r in recs:
    reg = r.get("region") or "Unknown"
    if reg not in regions:
        regions[reg] = {"munis": 0, "pop": 0, "hh": 0, "dest": 0, "major": 0, "partial": 0, "ok": 0, "idps": 0, "dead": 0, "sick": 0}
    regions[reg]["munis"] += 1
    regions[reg]["pop"] += si(r.get("pop")) or 0
    regions[reg]["hh"] += si(r.get("hh")) or 0
    regions[reg]["dest"] += si(r.get("h_destroyed")) or 0
    regions[reg]["major"] += si(r.get("h_major")) or 0
    regions[reg]["partial"] += si(r.get("h_minor")) or 0
    regions[reg]["ok"] += si(r.get("h_ok")) or 0
    regions[reg]["idps"] += si(r.get("disp_pop")) or 0
    regions[reg]["dead"] += si(r.get("dead")) or 0
    regions[reg]["sick"] += si(r.get("sick")) or 0

for reg, d in regions.items():
    total_h = d["dest"] + d["major"] + d["partial"] + d["ok"]
    dmg_rate = ((d["dest"] + d["major"] + d["partial"]) / total_h * 100) if total_h > 0 else 0
    print(f"  {reg}: {d['munis']} munis, pop {d['pop']}, HH {d['hh']}, "
          f"houses {total_h} (dest {d['dest']}, maj {d['major']}, part {d['partial']}, ok {d['ok']}), "
          f"dmg {dmg_rate:.0f}%, IDPs {d['idps']}, dead {d['dead']}, sick {d['sick']}")

# Sub-regional
print("\n\nSUB-REGIONAL SUMMARY:")
subregions = {}
for r in recs:
    sr = r.get("sub_region") or r.get("region") or "Unknown"
    if sr not in subregions:
        subregions[sr] = {"munis": 0, "pop": 0, "dest": 0, "major": 0, "partial": 0, "ok": 0, "idps": 0, "dead": 0, "sick": 0}
    subregions[sr]["munis"] += 1
    subregions[sr]["pop"] += si(r.get("pop")) or 0
    subregions[sr]["dest"] += si(r.get("h_destroyed")) or 0
    subregions[sr]["major"] += si(r.get("h_major")) or 0
    subregions[sr]["partial"] += si(r.get("h_minor")) or 0
    subregions[sr]["ok"] += si(r.get("h_ok")) or 0
    subregions[sr]["idps"] += si(r.get("disp_pop")) or 0
    subregions[sr]["dead"] += si(r.get("dead")) or 0
    subregions[sr]["sick"] += si(r.get("sick")) or 0

for sr, d in subregions.items():
    total_h = d["dest"] + d["major"] + d["partial"] + d["ok"]
    dmg_rate = ((d["dest"] + d["major"] + d["partial"]) / total_h * 100) if total_h > 0 else 0
    print(f"  {sr}: {d['munis']} munis, pop {d['pop']}, "
          f"houses {total_h} (dest {d['dest']}, maj {d['major']}, part {d['partial']}, ok {d['ok']}), "
          f"dmg {dmg_rate:.0f}%, IDPs {d['idps']}, dead {d['dead']}, sick {d['sick']}")

# Displacement table
print("\n\nDISPLACEMENT BY MUNICIPALITY (sorted by IDPs):")
recs_idps = sorted(recs, key=lambda x: -(si(x.get("disp_pop")) or 0))
for r in recs_idps:
    idp = si(r.get("disp_pop")) or 0
    if idp > 0:
        m = r.get("municipality_clean", "?")
        pop = si(r.get("pop")) or 0
        pct = (idp / pop * 100) if pop > 0 else 0
        print(f"  {m:<15} pop {pop:>6}, IDPs {idp:>5} ({pct:.0f}%)")
