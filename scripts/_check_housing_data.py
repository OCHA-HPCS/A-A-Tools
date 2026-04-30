"""Quick check: IDA housing damage data available for affected pop module."""
import json
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

# 1. Load IDA summary
summary_path = BASE / "data/events/sinlaku-fsm/needs-assessment/chuuk_ida_summary.json"
with open(summary_path) as f:
    ida = json.load(f)

print(f"IDA Summary: {len(ida)} municipalities")
print()

total_ok = total_min = total_maj = total_dst = 0
housing_pop = 0
total_pop = 0
for m, d in ida.items():
    ok, mn, mj, ds = d["h_ok"], d["h_minor"], d["h_major"], d["h_destroyed"]
    damaged = mn + mj + ds
    total_ok += ok
    total_min += mn
    total_maj += mj
    total_dst += ds
    total_pop += d["pop"]
    if damaged > 0:
        housing_pop += d["pop"]

total_houses = total_ok + total_min + total_maj + total_dst
total_damaged = total_min + total_maj + total_dst
print(f"Total houses: {total_houses:,}")
print(f"  OK: {total_ok:,}  Minor: {total_min:,}  Major: {total_maj:,}  Destroyed: {total_dst:,}")
print(f"  Total damaged: {total_damaged:,} ({total_damaged/total_houses*100:.1f}%)")
print(f"  Pop in munis with any housing damage: {housing_pop:,}")
print(f"  Total IDA pop: {total_pop:,}")
print()

# 2. Load severity CSV to cross-reference
sev_path = BASE / "data/events/sinlaku-fsm/severity/chuuk_severity.csv"
sev = {}
with open(sev_path) as f:
    for row in csv.DictReader(f):
        sev[row["adm2_pcode"]] = {
            "name": row["adm2_name"],
            "pop24": int(row["population_2024_est"]),
            "phase": int(row["severity_phase"]),
        }

print(f"Severity CSV: {len(sev)} municipalities")
print()

# 3. Match IDA summary to severity by pcode
print(f"{'Municipality':18s} {'Pcode':6s} Ph  {'Pop24':>6s}  {'HH':>4s}  {'OK':>3s} {'Min':>3s} {'Maj':>3s} {'Dst':>3s}  {'Damaged':>7s} {'HsgDmgPop':>10s} {'%HsDmg':>6s}")
print("-" * 115)

matched = 0
unmatched_ida = []
total_housing_damage_pop = 0
for m, d in sorted(ida.items(), key=lambda x: x[1].get("h_destroyed", 0), reverse=True):
    pcode = d["pcode"]
    ok, mn, mj, ds = d["h_ok"], d["h_minor"], d["h_major"], d["h_destroyed"]
    total = ok + mn + mj + ds
    damaged = mn + mj + ds
    pct = damaged / total * 100 if total > 0 else 0

    # Estimate people affected by housing damage
    hh = d["hh"]
    avg_hh_size = d["pop"] / hh if hh > 0 else 4.5
    ppl_damaged = int(damaged * avg_hh_size)
    total_housing_damage_pop += ppl_damaged

    s = sev.get(pcode, {})
    pop24 = s.get("pop24", "?")
    phase = s.get("phase", "?")

    if pcode in sev:
        matched += 1
    else:
        unmatched_ida.append(m)

    print(f"{m:18s} {pcode:6s} P{phase}  {pop24:>6}  {hh:>4d}  {ok:>3d} {mn:>3d} {mj:>3d} {ds:>3d}  {damaged:>7d} {ppl_damaged:>10,d} {pct:>5.1f}%")

print("-" * 115)
print(f"{'TOTAL':18s} {'':6s}     {total_pop:>6,}  {'':>4s}  {total_ok:>3d} {total_min:>3d} {total_maj:>3d} {total_dst:>3d}  {total_damaged:>7d} {total_housing_damage_pop:>10,d}")
print()
print(f"Matched IDA→Severity: {matched}/{len(ida)}")
if unmatched_ida:
    print(f"Unmatched: {unmatched_ida}")

# 4. Check which severity munis have NO IDA record
ida_pcodes = {d["pcode"] for d in ida.values()}
missing_ida = [(p, s["name"], s["pop24"], s["phase"]) for p, s in sev.items() if p not in ida_pcodes]
if missing_ida:
    print(f"\nSeverity munis with NO IDA data ({len(missing_ida)}):")
    for p, n, pop, ph in sorted(missing_ida, key=lambda x: -x[2]):
        print(f"  {n:18s} {p} P{ph} pop={pop:,}")
