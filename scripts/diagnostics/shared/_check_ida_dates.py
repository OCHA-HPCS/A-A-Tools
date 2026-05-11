import csv
from collections import Counter

with open("data/needs-assessment/Initial_Damage_Assessment_IDA_-_all_versions_-_Englishen_-_2026-04-22-10-52-06.csv", "r", encoding="utf-8") as f:
    reader = csv.reader(f, delimiter=";")
    header = next(reader)
    rows = list(reader)

state_col = 5; muni_col = 6; village_col = 7; date_col = 8
disaster_col = 9; dtype_col = 10

recs = []
for r in rows:
    d = r[date_col][:10] if len(r[date_col]) > 9 else r[date_col]
    recs.append((r[state_col], r[muni_col], r[village_col], d, r[dtype_col], r[disaster_col]))

print("=== ALL RECORDS BY DATE ===")
for s, m, v, d, dt, dn in sorted(recs, key=lambda x: x[3]):
    print(f"  {d} | {s:8} | {m:18} | {v:30} | {dt:10} | {dn}")

r2026 = [x for x in recs if x[3].startswith("2026")]
pre_apr = [x for x in r2026 if x[3] < "2026-04"]
apr_plus = [x for x in r2026 if x[3] >= "2026-04"]

print(f"\nTotal records: {len(recs)}")
print(f"2025 records: {sum(1 for x in recs if x[3].startswith('2025'))}")
print(f"2026 records: {len(r2026)}")
print(f"  Pre-April 2026: {len(pre_apr)}")
print(f"  April 2026+: {len(apr_plus)}")

print("\n=== PRE-SINLAKU 2026 RECORDS (before Apr 11) ===")
for s, m, v, d, dt, dn in sorted(r2026, key=lambda x: x[3]):
    if d < "2026-04-11":
        print(f"  {d} | {s:8} | {m:18} | {v:30} | {dt:10} | {dn}")

print("\n=== DUPLICATE VILLAGE+DATE COMBOS ===")
seen = Counter()
for s, m, v, d, dt, dn in recs:
    seen[(s, m, v.lower(), d)] += 1
for key, count in sorted(seen.items(), key=lambda x: -x[1]):
    if count > 1:
        print(f"  {count}x | {key[0]:8} | {key[1]:18} | {key[2]:30} | {key[3]}")
