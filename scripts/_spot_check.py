"""Spot-check: dump Sinlaku raw values and totals from CSV."""
import csv

with open("data/needs-assessment/Initial_Damage_Assessment_IDA_-_all_versions_-_Englishen_-_2026-04-22-10-52-06.csv", "r", encoding="utf-8") as f:
    rows = list(csv.reader(f, delimiter=";"))
data = rows[1:]

def toi(v):
    try: return int(float(v))
    except: return 0

print("=== SINLAKU RECORDS ===")
fmt = "{:<14} {:<14} {:<12} {:>5} {:>5} {:>4} {:>4} {:>4} {:>4} {:>4} {:>5} {:>5} {:>5} {:>6} {:>7} {:<10} {:<10} {:<10}"
print(fmt.format("Muni","Village","Date","HH","Pop","Dead","Inj","Sick","Miss","H_OK","H_Min","H_Maj","H_Dst","DispHH","DispPop","WaterSafe","FoodDur","Coping"))
sinlaku = []
for r in data:
    st = r[5].strip(); dt = r[8].strip()[:10]
    if st == "Chuuk" and dt >= "2026-04-08":
        d = dict(muni=r[6].strip(), vil=r[7].strip(), dt=dt,
                 hh=r[38].strip(), pop=r[39].strip(), dead=r[56].strip(),
                 inj=r[54].strip(), sick=r[53].strip(), miss=r[55].strip(),
                 h_ok=r[65].strip(), h_min=r[66].strip(), h_maj=r[67].strip(),
                 h_dst=r[68].strip(), d_hh=r[69].strip(), d_pop=r[70].strip(),
                 water=r[130].strip(), food=r[197].strip(), coping=r[217].strip())
        print(fmt.format(d["muni"],d["vil"],d["dt"],d["hh"],d["pop"],d["dead"],
                         d["inj"],d["sick"],d["miss"],d["h_ok"],d["h_min"],
                         d["h_maj"],d["h_dst"],d["d_hh"],d["d_pop"],
                         d["water"],d["food"],d["coping"]))
        sinlaku.append(d)

print(f"\n=== SINLAKU TOTALS ({len(sinlaku)} records) ===")
for k in ["pop","hh","dead","inj","sick","miss","h_ok","h_min","h_maj","h_dst","d_hh","d_pop"]:
    print(f"  {k:>8}: {sum(toi(s[k]) for s in sinlaku)}")

# Also check Other Event and Training totals
print("\n=== OTHER EVENT RECORDS (2026 non-Sinlaku) ===")
other = [r for r in data if r[8].strip()[:4] == "2026" and not (r[5].strip() == "Chuuk" and r[8].strip()[:10] >= "2026-04-08")]
print(f"Count: {len(other)}")
by_state = {}
for r in other:
    s = r[5].strip()
    by_state[s] = by_state.get(s, 0) + 1
print(f"By state: {by_state}")
by_disaster = {}
for r in other:
    dn = r[9].strip()
    by_disaster[dn] = by_disaster.get(dn, 0) + 1
print(f"By disaster: {by_disaster}")

print("\n=== TRAINING RECORDS (2025) ===")
training = [r for r in data if r[8].strip()[:4] == "2025"]
print(f"Count: {len(training)}")
by_state_t = {}
for r in training:
    s = r[5].strip()
    by_state_t[s] = by_state_t.get(s, 0) + 1
print(f"By state: {by_state_t}")

# Unique disaster names per category
print("\n=== DISASTER NAMES ===")
print("Sinlaku:", sorted(set(r[9].strip() for r in data if r[5].strip()=="Chuuk" and r[8].strip()[:10]>="2026-04-08")))
print("Other:", sorted(set(r[9].strip() for r in other)))
print("Training:", sorted(set(r[9].strip() for r in training)))

# WASH fields for Sinlaku
print("\n=== SINLAKU WASH ===")
for d in sinlaku:
    print(f"  {d['muni']:<14} water={d['water']:<5} food={d['food']:<30} coping={d['coping']}")

# Check a specific Chuuk 2025 anomalous record
print("\n=== CHUUK 2025 RECORDS (anomalous) ===")
for r in data:
    if r[5].strip() == "Chuuk" and r[8].strip()[:4] == "2025":
        print(f"  {r[6].strip()}, {r[7].strip()}, {r[8].strip()[:10]}, disaster={r[9].strip()}")
