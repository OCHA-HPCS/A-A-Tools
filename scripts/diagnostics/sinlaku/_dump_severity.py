"""Dump current severity baseline."""
import csv
rows = list(csv.DictReader(open("../data/events/sinlaku-fsm/severity/chuuk_severity.csv")))
print(f"Municipalities: {len(rows)}")
print()
hdr = f"{'Municipality':<15} {'Phase':>5} {'WtScore':>7} {'Hous':>5} {'Disp':>5} {'WASH':>5} {'Food':>5} {'Hlth':>5} {'Mort':>5}"
print(hdr)
print("-" * len(hdr))
for x in sorted(rows, key=lambda x: -float(x["weighted_score"])):
    print(f"{x['municipality']:<15} {x['severity_phase']:>5} {x['weighted_score']:>7} {x['housing']:>5} {x['displacement']:>5} {x['wash']:>5} {x['food']:>5} {x['health']:>5} {x['mortality']:>5}")

# Summary
phases = {}
for x in rows:
    p = int(x["severity_phase"])
    if p not in phases:
        phases[p] = 0
    phases[p] += 1
print(f"\nPhase distribution: {dict(sorted(phases.items()))}")
print(f"Phase 4 count: {phases.get(4, 0)}")
print(f"Phase 3 count: {phases.get(3, 0)}")
print(f"Phase 2 count: {phases.get(2, 0)}")
print(f"Phase 1 count: {phases.get(1, 0)}")
