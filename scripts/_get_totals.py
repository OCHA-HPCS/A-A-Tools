"""Temp script to get exact totals from new IDA data."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path(__file__).parent))

from analyze_ida import load_ida, si, compute_severity
from ida.dedup import detect_duplicates

recs = load_ida()
sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
other = [r for r in recs if r["category"] == "Other Event"]
training = [r for r in recs if r["category"] == "Training/Test"]

print(f"Sinlaku: {len(sinlaku)}")
print(f"Other: {len(other)}")
print(f"Training: {len(training)}")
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

tc = Counter(r["state_clean"] for r in training)
print(f"Training states: {dict(tc)}")

oc = Counter(r["state_clean"] for r in other)
print(f"Other states: {dict(oc)}")

# Severity phases
detect_duplicates(recs)
deduped = [r for r in sinlaku if not r.get("is_duplicate")]
_, sev = compute_severity(deduped)
phases = [s.get("derived_phase") for s in sev.values() if s.get("derived_phase")]
print(f"Severity phases: {phases}")
print(f"Phase range: {min(phases)}-{max(phases)}")
