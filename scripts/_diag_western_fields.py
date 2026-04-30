"""Diagnostic: find which fields actually have data in Western/Simbo records."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ida_maila.core import load_ida

recs = load_ida()
western = [r for r in recs if r["province_clean"] == "Western"]

print(f"Western records: {len(western)}")
print(f"\nFields WITH non-empty values:")
print(f"{'Field':<40} {'Non-empty':>10} {'Sample values'}")
print("-" * 100)

all_keys = sorted(western[0].keys())
for key in all_keys:
    vals = [r.get(key) for r in western]
    non_empty = [v for v in vals if v is not None and v != "" and v != 0 and v != 0.0]
    if non_empty:
        samples = [str(v)[:50] for v in non_empty[:3]]
        print(f"  {key:<38} {len(non_empty):>5}/{len(western)}  {samples}")

print(f"\n\nFields that are ALL empty/zero/None:")
for key in all_keys:
    vals = [r.get(key) for r in western]
    non_empty = [v for v in vals if v is not None and v != "" and v != 0 and v != 0.0]
    if not non_empty:
        print(f"  {key}")
