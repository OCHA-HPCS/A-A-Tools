"""Temporary script to get current test values."""
import sys
sys.path.insert(0, '.')
from analyze_ida import load_ida, si
from collections import Counter

recs = load_ida()
sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
other = [r for r in recs if r["category"] == "Other Event"]
training = [r for r in recs if r["category"] == "Training/Test"]

print(f"Total records: {len(recs)}")
print(f"Sinlaku: {len(sinlaku)}")
print(f"Other: {len(other)}")
print(f"Training: {len(training)}")

sc = Counter(r["state_clean"] for r in recs)
print(f"State counts: Pohnpei={sc['Pohnpei']}, Chuuk={sc['Chuuk']}, Yap={sc['Yap']}, Kosrae={sc['Kosrae']}")

print()
print("--- Sinlaku totals ---")
print(f"pop: {sum(si(r['pop']) or 0 for r in sinlaku)}")
print(f"hh: {sum(si(r['hh']) or 0 for r in sinlaku)}")
print(f"dead: {sum(si(r['dead']) or 0 for r in sinlaku)}")
print(f"injured: {sum(si(r['injured']) or 0 for r in sinlaku)}")
print(f"sick: {sum(si(r['sick']) or 0 for r in sinlaku)}")
print(f"missing: {sum(si(r['missing']) or 0 for r in sinlaku)}")
print(f"h_ok: {sum(si(r['h_ok']) or 0 for r in sinlaku)}")
print(f"h_minor: {sum(si(r['h_minor']) or 0 for r in sinlaku)}")
print(f"h_major: {sum(si(r['h_major']) or 0 for r in sinlaku)}")
print(f"h_destroyed: {sum(si(r['h_destroyed']) or 0 for r in sinlaku)}")
print(f"disp_pop: {sum(si(r['disp_pop']) or 0 for r in sinlaku)}")
print(f"disp_hh: {sum(si(r['disp_hh']) or 0 for r in sinlaku)}")

print()
print("--- Sinlaku states ---")
sin_states = Counter(r["state_clean"] for r in sinlaku)
print(f"Chuuk: {sin_states['Chuuk']}, Yap: {sin_states['Yap']}")

print()
print("--- Sinlaku municipalities ---")
munis = sorted(set(r["municipality"].strip() for r in sinlaku))
print(munis)
print(f"Count: {len(munis)}")

print()
print("--- Makur records ---")
makur = [r for r in sinlaku if r["municipality"].strip() == "Makur" and r["date_parsed"] == "2026-04-18"]
print(f"Makur 2026-04-18: {len(makur)}")

print()
print("--- Other event Pohnpei count ---")
other_states = Counter(r["state_clean"] for r in other)
print(f"Other Pohnpei: {other_states['Pohnpei']}")
