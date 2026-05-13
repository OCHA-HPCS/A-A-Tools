"""Diagnostic: dump current geographic breakdown."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ida_maila.core import load_ida, aggregate_by_ward

recs = load_ida()
wards = set(r['ward_clean'] for r in recs)
consts = set(r['constituency_clean'] for r in recs)
provs = set(r['province_clean'] for r in recs)
print(f'Provinces ({len(provs)}): {sorted(provs)}')
print(f'Constituencies ({len(consts)}): {sorted(consts)}')
print(f'Wards ({len(wards)}): {sorted(wards)}')
print(f'Total records: {len(recs)}')
print()

# Ward to constituency+province mapping
wc = {}
for r in recs:
    w = r['ward_clean']
    c = r['constituency_clean']
    p = r['province_clean']
    if w not in wc:
        wc[w] = (c, p)
print("WARD_CONSTITUENCY = {")
for w in sorted(wc):
    print(f'    "{w}": "{wc[w][0]}",')
print("}")
print()

# Province per ward
print("Ward -> Province:")
for w in sorted(wc):
    print(f'  {w}: {wc[w][1]}')
