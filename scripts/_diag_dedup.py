"""Diagnostic: Kobo-level vs analysis-level duplicate investigation.

Answers: are the 8840 dedup pairs + 1444 flagged records genuine Kobo
duplicates, or is our scoring algorithm too aggressive?
"""
import csv
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

CSV_DIR = BASE / "data" / "events" / "maila-slb" / "need-assessment" / "Kobo Data"
csv_path = sorted(CSV_DIR.glob("Initial_Damage*"))[-1]

print("=" * 70)
print("DEDUP DIAGNOSTIC — Raw Kobo CSV Analysis")
print("=" * 70)
print(f"CSV: {csv_path.name}\n")

rows = []
with open(csv_path, encoding="utf-8") as fh:
    reader = csv.reader(fh, delimiter=";")
    headers = next(reader)
    for row in reader:
        rows.append(row)

print(f"Total rows in CSV: {len(rows)}")
print(f"Total columns:     {len(headers)}")

# --- Find key columns by header substrings ---
def find_col(substring):
    for i, h in enumerate(headers):
        if substring.lower() in h.lower():
            return i
    return None

col_uuid = find_col("_uuid")
col_id = find_col("_id")
col_ward = find_col("3.3 ward")
col_village = find_col("name of the village")
col_lat_c = find_col("GPS Location of Community_latitude")
col_lon_c = find_col("GPS Location of Community_longitude")
col_lat_h = find_col("GPS Location of Household_latitude")
col_lon_h = find_col("GPS Location of Household_longitude")
col_date = find_col("Assessment Date")
col_affected = find_col("affected by Disaster")
col_sub_time = find_col("_submission_time")
col_total_pop = None
for i, h in enumerate(headers):
    if "total population" in h.lower() or h.strip() == "Q6":
        col_total_pop = i
        break
# fallback: search by pattern
if col_total_pop is None:
    for i, h in enumerate(headers):
        if "how many people" in h.lower() and "total" in h.lower():
            col_total_pop = i
            break

col_assess_type = find_col("type of assessment")

print(f"\n--- Key Column Indices ---")
print(f"  _uuid: {col_uuid}, _id: {col_id}")
print(f"  ward: {col_ward}, village: {col_village}")
print(f"  lat_comm: {col_lat_c}, lon_comm: {col_lon_c}")
print(f"  lat_hh: {col_lat_h}, lon_hh: {col_lon_h}")
print(f"  assess_date: {col_date}, affected: {col_affected}")
print(f"  submission_time: {col_sub_time}")
print(f"  assess_type: {col_assess_type}")

# --- 1. Exact duplicates at Kobo level ---
print(f"\n{'='*70}")
print("PART 1: KOBO-LEVEL EXACT DUPLICATES")
print("="*70)

if col_uuid is not None:
    uuids = [r[col_uuid] for r in rows if col_uuid < len(r)]
    uuid_counts = Counter(uuids)
    dup_uuids = {u: c for u, c in uuid_counts.items() if c > 1}
    print(f"  Unique _uuid values:   {len(uuid_counts)}")
    print(f"  Duplicate _uuid values: {len(dup_uuids)}")
    if dup_uuids:
        for u, c in sorted(dup_uuids.items(), key=lambda x: -x[1])[:5]:
            print(f"    {u}: {c} copies")

if col_id is not None:
    ids = [r[col_id] for r in rows if col_id < len(r)]
    id_counts = Counter(ids)
    dup_ids = {i: c for i, c in id_counts.items() if c > 1}
    print(f"  Unique _id values:     {len(id_counts)}")
    print(f"  Duplicate _id values:  {len(dup_ids)}")

# Full-row exact duplicates
row_tuples = [tuple(r) for r in rows]
exact_dups = len(row_tuples) - len(set(row_tuples))
print(f"  Exact row duplicates:  {exact_dups}")

# --- 2. Filter to affected=Yes (same as our pipeline) ---
print(f"\n{'='*70}")
print("PART 2: AFFECTED RECORDS ANALYSIS")
print("="*70)

affected = []
for r in rows:
    aff = r[col_affected].strip() if col_affected is not None and col_affected < len(r) else ""
    if aff == "Yes":
        affected.append(r)
print(f"  Affected=Yes: {len(affected)} / {len(rows)}")
print(f"  Affected=No/blank: {len(rows) - len(affected)}")

# Assessment type breakdown
if col_assess_type is not None:
    types = Counter(r[col_assess_type].strip() for r in affected if col_assess_type < len(r))
    print(f"\n  Assessment types:")
    for t, c in types.most_common():
        print(f"    {t or '(blank)'}: {c}")

# --- 3. Ward distribution (what dedup groups by) ---
print(f"\n{'='*70}")
print("PART 3: WARD DISTRIBUTION (dedup groups by ward)")
print("="*70)

ward_groups = defaultdict(list)
for r in affected:
    w = r[col_ward].strip() if col_ward is not None and col_ward < len(r) else "(blank)"
    ward_groups[w].append(r)

print(f"  Total wards: {len(ward_groups)}")
print(f"\n  Records per ward:")
for w, recs in sorted(ward_groups.items(), key=lambda x: -len(x[1])):
    n = len(recs)
    pairs = n * (n - 1) // 2
    print(f"    {w}: {n} records → {pairs} pairwise comparisons")

total_pairs = sum(len(g) * (len(g) - 1) // 2 for g in ward_groups.values())
print(f"\n  TOTAL pairwise comparisons: {total_pairs}")
print(f"  (Pipeline reported 8840 pairs exceeding threshold)")
print(f"  Hit rate: {8840/total_pairs*100:.1f}% of all pairs flagged" if total_pairs > 0 else "")

# --- 4. Deep dive: what makes pairs match? ---
print(f"\n{'='*70}")
print("PART 4: SIGNAL ANALYSIS — Why are pairs matching?")
print("="*70)

def get_val(r, col):
    if col is not None and col < len(r):
        return r[col].strip()
    return ""

def haversine_m(lat1, lon1, lat2, lon2):
    R = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def parse_lat_lon(r):
    lat_s = get_val(r, col_lat_c) or get_val(r, col_lat_h)
    lon_s = get_val(r, col_lon_c) or get_val(r, col_lon_h)
    try:
        return float(lat_s), float(lon_s)
    except (ValueError, TypeError):
        return None, None

# Sample analysis on largest ward
largest_ward = max(ward_groups.keys(), key=lambda w: len(ward_groups[w]))
lg = ward_groups[largest_ward]
print(f"\n  Largest ward: '{largest_ward}' ({len(lg)} records)")

# Check village diversity within this ward
villages_in_ward = Counter(get_val(r, col_village) for r in lg)
print(f"  Unique villages in this ward: {len(villages_in_ward)}")
for v, c in villages_in_ward.most_common(10):
    print(f"    '{v}': {c} records")

# GPS analysis within ward
gps_records = []
no_gps = 0
for r in lg:
    lat, lon = parse_lat_lon(r)
    if lat and lon:
        gps_records.append((lat, lon, r))
    else:
        no_gps += 1
print(f"\n  GPS: {len(gps_records)} with coords, {no_gps} without")

# Check GPS proximity
close_100m = 0
close_500m = 0
for i in range(len(gps_records)):
    for j in range(i+1, len(gps_records)):
        lat1, lon1, _ = gps_records[i]
        lat2, lon2, _ = gps_records[j]
        d = haversine_m(lat1, lon1, lat2, lon2)
        if d < 100:
            close_100m += 1
        elif d < 500:
            close_500m += 1
print(f"  GPS pairs <100m: {close_100m}")
print(f"  GPS pairs 100-500m: {close_500m}")

# Same-date analysis within ward
dates_in_ward = Counter(get_val(r, col_date)[:10] if col_date else "" for r in lg)
print(f"\n  Assessment dates in ward:")
for d, c in dates_in_ward.most_common(10):
    print(f"    {d or '(blank)'}: {c} records")

# --- 5. The core problem: same village, multiple LEGITIMATE records ---
print(f"\n{'='*70}")
print("PART 5: LEGITIMATE MULTI-RECORD VILLAGES (the real question)")
print("="*70)

# For community assessments, each village SHOULD have 1 record
# For HH assessments, each HH is a separate record in the same village
comm_recs = []
hh_recs = []
for r in affected:
    atype = get_val(r, col_assess_type)
    if "Household" in atype:
        hh_recs.append(r)
    else:
        comm_recs.append(r)

print(f"  Community assessments: {len(comm_recs)}")
print(f"  Household assessments: {len(hh_recs)}")

# Community: same ward+village = likely duplicate
comm_wv = defaultdict(list)
for r in comm_recs:
    w = get_val(r, col_ward)
    v = get_val(r, col_village)
    comm_wv[(w, v)].append(r)

comm_multi = {k: v for k, v in comm_wv.items() if len(v) > 1}
print(f"\n  Community records with same ward+village: {len(comm_multi)} groups")
comm_dup_records = sum(len(v) - 1 for v in comm_multi.values())
print(f"  Extra community records (true dups): {comm_dup_records}")
for (w, v), recs in sorted(comm_multi.items(), key=lambda x: -len(x[1]))[:10]:
    dates = [get_val(r, col_date)[:10] for r in recs]
    print(f"    {w}/{v}: {len(recs)} records, dates={dates}")

# HH: multiple records per village is NORMAL (1 per household)
hh_wv = defaultdict(list)
for r in hh_recs:
    w = get_val(r, col_ward)
    v = get_val(r, col_village)
    hh_wv[(w, v)].append(r)

hh_multi = {k: v for k, v in hh_wv.items() if len(v) > 1}
print(f"\n  HH records with same ward+village: {len(hh_multi)} groups")
print(f"  (This is EXPECTED — each HH is a separate record)")
for (w, v), recs in sorted(hh_multi.items(), key=lambda x: -len(x[1]))[:5]:
    print(f"    {w}/{v}: {len(recs)} HH records")

# --- 6. The scoring problem ---
print(f"\n{'='*70}")
print("PART 6: DEDUP ALGORITHM IMPACT ANALYSIS")
print("="*70)

# The problem: dedup compares ALL records within a ward pairwise.
# HH assessments from the same village will have:
#   - Same village name → village_sim=100% (weight 0.20)
#   - Same date (if done same day) → same_date (weight 0.15)
#   - Close GPS (same village area) → GPS<100m or GPS<500m (weight 0.35)
# That alone = 0.70 score, ABOVE the 0.60 threshold!
# These are NOT duplicates — they're different households.

# Simulate: how many HH pairs in same ward would exceed threshold?
print("\n  Simulating dedup on HH records in largest ward...")
hh_in_ward = [r for r in lg if "Household" in get_val(r, col_assess_type)]
comm_in_ward = [r for r in lg if "Household" not in get_val(r, col_assess_type)]
print(f"  HH records in '{largest_ward}': {len(hh_in_ward)}")
print(f"  Community records in '{largest_ward}': {len(comm_in_ward)}")

# Check: are HH records being false-positive matched?
hh_hh_pairs = len(hh_in_ward) * (len(hh_in_ward) - 1) // 2
comm_hh_pairs = len(comm_in_ward) * len(hh_in_ward)
comm_comm_pairs = len(comm_in_ward) * (len(comm_in_ward) - 1) // 2
print(f"\n  Pair types in this ward:")
print(f"    HH-HH pairs:     {hh_hh_pairs}")
print(f"    Comm-HH pairs:   {comm_hh_pairs}")
print(f"    Comm-Comm pairs:  {comm_comm_pairs}")

# Check across ALL wards
total_hh_hh = 0
total_comm_hh = 0
total_comm_comm = 0
for w, recs in ward_groups.items():
    hh = sum(1 for r in recs if "Household" in get_val(r, col_assess_type))
    comm = len(recs) - hh
    total_hh_hh += hh * (hh - 1) // 2
    total_comm_hh += comm * hh
    total_comm_comm += comm * (comm - 1) // 2

print(f"\n  ACROSS ALL WARDS:")
print(f"    HH-HH pairs:     {total_hh_hh}")
print(f"    Comm-HH pairs:   {total_comm_hh}")
print(f"    Comm-Comm pairs:  {total_comm_comm}")
print(f"    Total pairs:      {total_hh_hh + total_comm_hh + total_comm_comm}")
print(f"\n  >>> If HH records from same village score above 0.60 threshold,")
print(f"  >>> they get FALSE-POSITIVE flagged as duplicates.")
print(f"  >>> This is likely the root cause of 8840 pairs / 1444 flagged.")
