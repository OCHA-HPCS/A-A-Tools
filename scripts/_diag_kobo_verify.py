"""Verify Kobo data record count and structure for TC Maila."""
import csv
from pathlib import Path
from collections import Counter, defaultdict

CSV_DIR = Path("data/events/maila-slb/need-assessment/Kobo Data")
csv_path = sorted(CSV_DIR.glob("Initial_Damage*"))[-1]

rows = []
with open(csv_path, encoding="utf-8") as fh:
    reader = csv.reader(fh, delimiter=";")
    headers = next(reader)
    for row in reader:
        rows.append(row)

col_affected = 4
col_assess_type = 5
col_province = 7
col_ward = 8
col_village = 9
col_sub_time = 322

print(f"Total submissions: {len(rows)}")
print()

# By affected status
aff = Counter(r[col_affected].strip() for r in rows)
print("By affected status:")
for k, v in aff.most_common():
    print(f"  {k or '(blank)'}: {v}")

# By assessment type
print()
types = Counter(r[col_assess_type].strip() for r in rows)
print("By assessment type:")
for k, v in types.most_common():
    print(f"  {k or '(blank)'}: {v}")

# By province
print()
provs = Counter(r[col_province].strip() for r in rows if r[col_affected].strip() == "Yes")
print("By province (affected=Yes):")
for k, v in provs.most_common():
    print(f"  {k or '(blank)'}: {v}")

# Submission timeline
print()
dates = [r[col_sub_time].strip()[:10] for r in rows if r[col_sub_time].strip()]
date_counts = Counter(dates)
print("Submissions per day (chronological):")
for d in sorted(date_counts.keys()):
    print(f"  {d}: {date_counts[d]}")

# HH vs Community breakdown by province
print()
print("Assessment type by province:")
prov_type = defaultdict(Counter)
for r in rows:
    if r[col_affected].strip() == "Yes":
        prov_type[r[col_province].strip()][r[col_assess_type].strip()] += 1
for prov in sorted(prov_type.keys()):
    parts = ", ".join(f"{t}: {c}" for t, c in prov_type[prov].most_common())
    print(f"  {prov}: {parts}")

# Unique villages per ward for HH assessments
print()
hh_rows = [r for r in rows if r[col_affected].strip() == "Yes" and "Household" in r[col_assess_type]]
ward_vill = defaultdict(set)
ward_hh_count = Counter()
for r in hh_rows:
    w = r[col_ward].strip()
    v = r[col_village].strip()
    ward_vill[w].add(v)
    ward_hh_count[w] += 1

print(f"HH assessments: {len(hh_rows)} records across {len(ward_hh_count)} wards")
print("Top wards by HH count (records / unique villages / avg HH per village):")
for w, c in ward_hh_count.most_common(15):
    n_vill = len(ward_vill[w])
    print(f"  {w}: {c} HH records, {n_vill} villages ({c/n_vill:.1f} HH/village)")

# Community assessments: check for true duplicates (same ward+village)
print()
comm_rows = [r for r in rows if r[col_affected].strip() == "Yes" and "Community" in r[col_assess_type]]
print(f"Community assessments: {len(comm_rows)} records")
comm_wv = defaultdict(list)
for r in comm_rows:
    w = r[col_ward].strip()
    v = r[col_village].strip()
    comm_wv[(w, v)].append(r)
comm_dups = {k: v for k, v in comm_wv.items() if len(v) > 1}
print(f"Community with same ward+village (true duplicates): {len(comm_dups)} groups, {sum(len(v)-1 for v in comm_dups.values())} extra records")

# Population sanity check
print()
print("--- POPULATION SANITY CHECK ---")
# Total pop column - need to find it
col_total_pop = None
for i, h in enumerate(headers):
    if "how many people" in h.lower() and "community" in h.lower():
        col_total_pop = i
        break
if col_total_pop is None:
    for i, h in enumerate(headers):
        if "total" in h.lower() and "population" in h.lower():
            col_total_pop = i
            break
# Try Q6 pattern
if col_total_pop is None:
    for i, h in enumerate(headers):
        if "how many" in h.lower() and "people" in h.lower():
            col_total_pop = i
            break

if col_total_pop is not None:
    print(f"Population column [{col_total_pop}]: {headers[col_total_pop][:80]}")
    pops = []
    for r in rows:
        if r[col_affected].strip() == "Yes" and col_total_pop < len(r):
            val = r[col_total_pop].strip()
            if val:
                try:
                    pops.append(int(val))
                except ValueError:
                    pass
    print(f"  Records with population value: {len(pops)}")
    print(f"  Sum of reported population: {sum(pops):,}")
    print(f"  Max single record population: {max(pops) if pops else 0}")
    print(f"  Median: {sorted(pops)[len(pops)//2] if pops else 0}")
    # Community vs HH population
    comm_pops = []
    hh_pops = []
    for r in rows:
        if r[col_affected].strip() != "Yes" or col_total_pop >= len(r):
            continue
        val = r[col_total_pop].strip()
        if not val:
            continue
        try:
            p = int(val)
        except ValueError:
            continue
        if "Household" in r[col_assess_type]:
            hh_pops.append(p)
        else:
            comm_pops.append(p)
    print(f"\n  Community records with pop: {len(comm_pops)}, total={sum(comm_pops):,}")
    print(f"  HH records with pop: {len(hh_pops)}, total={sum(hh_pops):,}")
    if comm_pops:
        print(f"  Community avg pop/record: {sum(comm_pops)/len(comm_pops):.0f}")
    if hh_pops:
        print(f"  HH avg pop/record: {sum(hh_pops)/len(hh_pops):.0f}")
else:
    print("  Could not find population column!")

# Check if community + HH from same village creates double-counting
print()
print("--- DOUBLE-COUNTING RISK ---")
both_wv = set()
for r in comm_rows:
    w = r[col_ward].strip()
    v = r[col_village].strip()
    both_wv.add((w, v))

overlap = 0
overlap_hh = 0
for r in hh_rows:
    w = r[col_ward].strip()
    v = r[col_village].strip()
    if (w, v) in both_wv:
        overlap += 1
        overlap_hh += 1

print(f"Villages with BOTH community AND HH assessments: {len(both_wv & set((r[col_ward].strip(), r[col_village].strip()) for r in hh_rows))}")
print(f"HH records in villages that also have community assessment: {overlap_hh}")
print(f">>> If we sum community pop + HH pop from same village, we DOUBLE-COUNT!")
