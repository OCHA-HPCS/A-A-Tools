"""Quick analysis: affected population estimates from IDA severity data."""
import csv, re

rows = list(csv.DictReader(open("data/events/sinlaku-fsm/severity/chuuk_severity.csv")))
total_pop = sum(int(r["population_2024_est"]) for r in rows)

phases = {}
for r in rows:
    p = int(r["severity_phase"])
    pop = int(r["population_2024_est"])
    if p not in phases:
        phases[p] = {"count": 0, "pop": 0, "scores": []}
    phases[p]["count"] += 1
    phases[p]["pop"] += pop
    m = re.search(r"weighted=(\d+\.\d+)", r["justification"])
    if m:
        phases[p]["scores"].append((r["adm2_name"], float(m.group(1)), pop))

print(f"Total municipalities: {len(rows)}")
print(f"Total population (2024 est): {total_pop:,}")
print()
for p in sorted(phases.keys(), reverse=True):
    d = phases[p]
    pct = d["pop"] / total_pop * 100
    print(f"Phase {p}: {d['count']} municipalities, pop={d['pop']:,} ({pct:.1f}%)")

print()
p34 = phases.get(3, {"pop": 0})["pop"] + phases.get(4, {"pop": 0})["pop"]
p234 = p34 + phases.get(2, {"pop": 0})["pop"]
print(f"Phase 3+4 (moderate+high): {p34:,} ({p34/total_pop*100:.1f}%)")
print(f"Phase 2+3+4 (low+mod+high): {p234:,} ({p234/total_pop*100:.1f}%)")
print(f"Official figure: 34,000 ({34000/total_pop*100:.1f}%)")

print()
print("=== WEIGHTED AFFECTED ESTIMATES ===")
scenarios = [
    ("Conservative (P4=100%, P3=70%, P2=20%, P1=0%)", {4: 1.0, 3: 0.70, 2: 0.20, 1: 0.0}),
    ("Moderate (P4=100%, P3=80%, P2=30%, P1=5%)", {4: 1.0, 3: 0.80, 2: 0.30, 1: 0.05}),
    ("Liberal (P4=100%, P3=90%, P2=50%, P1=10%)", {4: 1.0, 3: 0.90, 2: 0.50, 1: 0.10}),
]
for name, weights in scenarios:
    est = sum(phases[p]["pop"] * weights.get(p, 0) for p in phases)
    print(f"  {name}: {est:,.0f}")

# Reverse-engineer: what Phase 3 fraction yields 34K?
p4pop = phases[4]["pop"]
p3pop = phases[3]["pop"]
p2pop = phases[2]["pop"]
x = (34000 - p4pop - p2pop * 0.2) / p3pop
print(f"  To reach 34K with P4=100%, P2=20%, P1=0%: Phase 3 fraction = {x:.2f} ({x*100:.0f}%)")

print()
print("=== SEVERITY-SCORE WEIGHTED ESTIMATE ===")
total_weighted = 0
for r in rows:
    pop = int(r["population_2024_est"])
    m = re.search(r"weighted=(\d+\.\d+)", r["justification"])
    if m:
        ws = float(m.group(1))
        frac = (ws - 1.0) / 4.0  # normalize 1-5 to 0-1
        total_weighted += pop * frac
    else:
        total_weighted += pop * 0.5  # SDR-sourced, assume mid-range
print(f"  Score-proportional affected (linear 1-5 -> 0-100%): {total_weighted:,.0f}")

print()
print("=== PHASE 3 DETAIL (to see spread) ===")
if 3 in phases:
    for name, score, pop in sorted(phases[3]["scores"], key=lambda x: x[1]):
        print(f"  {name:15s} score={score:.2f}  pop={pop:,}")
