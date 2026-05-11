"""Quick scan of all housing-related data beyond severity pillar."""
import csv, json, os
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDA_CSV = os.path.join(BASE, "data", "events", "sinlaku-fsm", "needs-assessment",
    "Initial_Damage_Assessment_IDA_-_all_versions_-_Englishen_-_2026-04-27-06-45-16.csv")

with open(IDA_CSV, "r", encoding="utf-8-sig") as f:
    rdr = csv.reader(f, delimiter=";")
    hdr = next(rdr)
    rows = list(rdr)

def safe_int(row, c):
    try:
        return int(row[c])
    except (ValueError, IndexError):
        return 0

print(f"Total IDA records: {len(rows)}\n")

# 1. Col 64: Dwelling Condition (select_one)
v64 = [row[64] for row in rows if row[64].strip()]
print(f"Col 64 (Dwelling Condition): {len(v64)} non-empty")
if v64:
    print(f"  Unique values: {sorted(set(v64))}")
print()

# 2. Displaced settlement type (cols 84-88)
print("Displaced settlement type breakdown:")
muni_col = 13
disp_by_muni = defaultdict(lambda: {"relatives": 0, "church": 0, "school": 0, "left": 0, "other": 0})
for row in rows:
    muni = row[muni_col].strip()
    if not muni:
        continue
    disp_by_muni[muni]["relatives"] += safe_int(row, 84)
    disp_by_muni[muni]["church"]    += safe_int(row, 85)
    disp_by_muni[muni]["school"]    += safe_int(row, 86)
    disp_by_muni[muni]["left"]      += safe_int(row, 87)
    disp_by_muni[muni]["other"]     += safe_int(row, 88)

total = {"relatives": 0, "church": 0, "school": 0, "left": 0, "other": 0}
for m, v in sorted(disp_by_muni.items()):
    s = sum(v.values())
    if s > 0:
        for k in total:
            total[k] += v[k]
        print(f"  {m:20s}: rel={v['relatives']:5d}  church={v['church']:5d}  school={v['school']:5d}  left={v['left']:5d}  other={v['other']:5d}  SUM={s}")
print(f"  {'GRAND TOTAL':20s}: rel={total['relatives']:5d}  church={total['church']:5d}  school={total['school']:5d}  left={total['left']:5d}  other={total['other']:5d}  SUM={sum(total.values())}")
print()

# 3. Shelter counts (Q6)
print("Shelter counts (Q6):")
sh_t = {"school": 0, "church": 0, "other": 0}
for row in rows:
    sh_t["school"] += safe_int(row, 183)
    sh_t["church"] += safe_int(row, 185)
    sh_t["other"]  += safe_int(row, 187)
print(f"  School shelters: {sh_t['school']}")
print(f"  Church shelters: {sh_t['church']}")
print(f"  Other shelters:  {sh_t['other']}")
print()

# 4. Infrastructure damage (Q5)
print("Infrastructure damage (Q5):")
infra_types = [
    ("Schools",        146, 147, 148, 149),
    ("Govt bldg",      151, 152, 153, 154),
    ("Health",         156, 157, 158, 159),
    ("Power",          161, 162, 163, 164),
    ("Community hall", 166, 167, 168, 169),
    ("Church bldg",    171, 172, 173, 174),
    ("Other",          177, 178, 179, 180),
]
for name, ok, mn, mj, ds in infra_types:
    t_ok = t_mn = t_mj = t_ds = 0
    for row in rows:
        t_ok += safe_int(row, ok)
        t_mn += safe_int(row, mn)
        t_mj += safe_int(row, mj)
        t_ds += safe_int(row, ds)
    print(f"  {name:16s}: ok={t_ok:4d}  minor={t_mn:4d}  major={t_mj:4d}  destroyed={t_ds:4d}")
print()

# 5. Housing damage full breakdown
print("Housing damage - FULL breakdown:")
h_ok = h_mn = h_mj = h_ds = 0
for row in rows:
    h_ok += safe_int(row, 65)
    h_mn += safe_int(row, 66)
    h_mj += safe_int(row, 67)
    h_ds += safe_int(row, 68)
print(f"  Undamaged:     {h_ok}")
print(f"  Minor damage:  {h_mn}  (NOT in severity formula)")
print(f"  Major damage:  {h_mj}")
print(f"  Destroyed:     {h_ds}")
print(f"  Total houses:  {h_ok + h_mn + h_mj + h_ds}")
print(f"  Severity uses (major+destroyed): {h_mj + h_ds}")
print(f"  ALL damaged (minor+major+destroyed): {h_mn + h_mj + h_ds}")
print()

# 6. Compare displaced pop vs housing damage pop
print("Displaced pop vs Housing damage pop per muni:")
ida = json.load(open(os.path.join(BASE, "data", "events", "sinlaku-fsm",
    "needs-assessment", "chuuk_ida_summary.json")))
for muni, v in sorted(ida.items()):
    dmg = v["h_minor"] + v["h_major"] + v["h_destroyed"]
    avg_hh = v["pop"] / v["hh"] if v["hh"] > 0 else 5.71
    dmg_pop = int(round(dmg * avg_hh))
    disp = v["displaced_pop"]
    flag = ""
    if disp > dmg_pop and dmg_pop > 0:
        flag = " << DISPLACED > HOUSING-DAMAGE POP"
    if disp > 0 and dmg == 0:
        flag = " << DISPLACED BUT NO HOUSING DAMAGE"
    print(f"  {muni:20s}: disp={disp:5d}  h_dmg_pop={dmg_pop:5d}  h_minor={v['h_minor']:3d}  h_major={v['h_major']:3d}  h_dest={v['h_destroyed']:3d}{flag}")

# 7. Satellite data
sat_dir = os.path.join(BASE, "data", "events", "sinlaku-fsm", "sat-imagery", "processed")
if os.path.isdir(sat_dir):
    print("\nSatellite data:")
    for fn in sorted(os.listdir(sat_dir)):
        if fn.endswith(".csv"):
            with open(os.path.join(sat_dir, fn), "r", encoding="utf-8-sig") as sf:
                sr = csv.reader(sf)
                sh = next(sr)
                srows = list(sr)
                print(f"  {fn}: {len(srows)} rows, cols={sh[:8]}")
                if "damage_grade" in sh:
                    gi = sh.index("damage_grade")
                    grades = defaultdict(int)
                    for sr2 in srows:
                        grades[sr2[gi]] += 1
                    print(f"    Damage grades: {dict(grades)}")
