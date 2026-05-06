"""Quick verification of fresh KoBo data — one-off diagnostic."""
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from ida.core import load_ida

recs = load_ida()
sinlaku = [r for r in recs if r['category'] == 'Sinlaku']
print(f"Total Sinlaku records: {len(sinlaku)}")

for r in sinlaku:
    m = r.get('municipality_clean', '').lower()
    if m in ('udot', 'nema'):
        print(f"  {r.get('municipality_clean')}: h_ok={r.get('h_ok')}, "
              f"h_minor={r.get('h_minor')}, h_major={r.get('h_major')}, "
              f"h_destroyed={r.get('h_destroyed')}")
