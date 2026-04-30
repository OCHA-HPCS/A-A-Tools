"""Quick status breakdown: Chuuk sub-regions vs other islands (Sinlaku only)."""
import csv
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CSV = BASE / "data/events/sinlaku-fsm/needs-assessment/IDA_FSM_2026-04-29-15-32-53.csv"

def load(path):
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter=";"))
    return rows[0], rows[1:]

h, data = load(CSV)

def is_sinlaku(row):
    d = row[9].strip().lower() if len(row) > 9 else ""
    return "sinlaku" in d

sinlaku = [r for r in data if is_sinlaku(r)]

# Chuuk sub-region classification
LAGOON = {
    "Weno", "Tonoas", "Tol", "Fefen", "Udot", "Uman", "Fono", "Eot",
    "Parem", "Piherech", "Romanum", "PiisEmwar", "PiisPenau",
    "Fanapanges", "Siis", "Ta", "Onou",
}
MORTLOCKS = {
    "Namoluk", "Losap", "Satowan", "Oneop", "Kuttu", "Moch",
    "Ettal", "Onei", "Tamatam", "Lekinoch",
}
NORTHWEST = {"Pollap", "Polowat", "Houk"}
NORTH = {
    "Murillo", "Nomwin", "Fananu", "Onoun", "Makur", "Ruo", "Polle",
    "Paata", "Unanu",
}

chuuk_lagoon = []
chuuk_mortlocks = []
chuuk_northwest = []
chuuk_north = []
chuuk_unknown = []
other_states = []

for r in sinlaku:
    state = r[5].strip()
    muni = r[6].strip()
    if state.lower() == "chuuk":
        if muni in LAGOON:
            chuuk_lagoon.append(r)
        elif muni in MORTLOCKS:
            chuuk_mortlocks.append(r)
        elif muni in NORTHWEST:
            chuuk_northwest.append(r)
        elif muni in NORTH:
            chuuk_north.append(r)
        else:
            chuuk_unknown.append(r)
    else:
        other_states.append(r)

print("=" * 70)
print("TC SINLAKU - BREAKDOWN: Chuuk vs Other Islands")
print(f"Total Sinlaku records: {len(sinlaku)}")
print("=" * 70)

print(f"\n  CHUUK STATE TOTAL: {len(chuuk_lagoon)+len(chuuk_mortlocks)+len(chuuk_northwest)+len(chuuk_north)+len(chuuk_unknown)} records")
print("  " + "-" * 50)

print(f"\n  Chuuk Lagoon:         {len(chuuk_lagoon):2d} records / {len(chuuk_lagoon)} municipalities")
for r in sorted(chuuk_lagoon, key=lambda x: x[6]):
    print(f"      {r[6]:20s} | {r[7]}")

print(f"\n  Mortlocks (South):    {len(chuuk_mortlocks):2d} records / {len(chuuk_mortlocks)} municipalities")
for r in sorted(chuuk_mortlocks, key=lambda x: x[6]):
    print(f"      {r[6]:20s} | {r[7]}")

print(f"\n  Northwest Islands:     {len(chuuk_northwest):2d} records / {len(chuuk_northwest)} municipalities")
for r in sorted(chuuk_northwest, key=lambda x: x[6]):
    print(f"      {r[6]:20s} | {r[7]}")

print(f"\n  Northern Islands:      {len(chuuk_north):2d} records / {len(chuuk_north)} municipalities")
for r in sorted(chuuk_north, key=lambda x: x[6]):
    print(f"      {r[6]:20s} | {r[7]}")

if chuuk_unknown:
    print(f"\n  Unclassified Chuuk:    {len(chuuk_unknown):2d} records")
    for r in chuuk_unknown:
        print(f"      {r[6]:20s} | {r[7]}")

print(f"\n  " + "-" * 50)
print(f"  OTHER STATES (Yap Outer Islands): {len(other_states)} records")
for r in sorted(other_states, key=lambda x: (x[5], x[6])):
    print(f"      {r[5]:10s} / {r[6]:15s} | {r[7]}")

print(f"\n  {'='*50}")
print(f"  SUMMARY TABLE")
print(f"  {'='*50}")
print(f"  {'Region':<25s} {'Records':>8s} {'Munis':>6s}")
print(f"  {'-'*25} {'-'*8} {'-'*6}")
print(f"  {'Chuuk Lagoon':<25s} {len(chuuk_lagoon):>8d} {len(chuuk_lagoon):>6d}")
print(f"  {'Chuuk Mortlocks':<25s} {len(chuuk_mortlocks):>8d} {len(chuuk_mortlocks):>6d}")
print(f"  {'Chuuk Northwest':<25s} {len(chuuk_northwest):>8d} {len(chuuk_northwest):>6d}")
print(f"  {'Chuuk Northern':<25s} {len(chuuk_north):>8d} {len(chuuk_north):>6d}")
if chuuk_unknown:
    print(f"  {'Chuuk Unclassified':<25s} {len(chuuk_unknown):>8d} {len(chuuk_unknown):>6d}")
print(f"  {'Yap Outer Islands':<25s} {len(other_states):>8d} {len(other_states):>6d}")
print(f"  {'-'*25} {'-'*8} {'-'*6}")
print(f"  {'TOTAL':<25s} {len(sinlaku):>8d} {len(sinlaku):>6d}")
print()

# Percentage breakdown
total_chuuk = len(chuuk_lagoon) + len(chuuk_mortlocks) + len(chuuk_northwest) + len(chuuk_north) + len(chuuk_unknown)
print(f"  Chuuk total:        {total_chuuk} / {len(sinlaku)} = {total_chuuk/len(sinlaku)*100:.0f}%")
print(f"  Other islands:      {len(other_states)} / {len(sinlaku)} = {len(other_states)/len(sinlaku)*100:.0f}%")
print(f"  Chuuk Lagoon share: {len(chuuk_lagoon)} / {total_chuuk} = {len(chuuk_lagoon)/total_chuuk*100:.0f}% of Chuuk")
print(f"  Chuuk Outer share:  {total_chuuk - len(chuuk_lagoon)} / {total_chuuk} = {(total_chuuk-len(chuuk_lagoon))/total_chuuk*100:.0f}% of Chuuk")
