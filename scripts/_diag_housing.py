"""Diagnostic: dump housing data per ward and province."""
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))

from report_maila.core import load_ida_data, build_severity_rows, aggregate_ida_by_ward

recs, ward_agg, totals, sev_results = load_ida_data()
severity_rows = build_severity_rows(sev_results, ward_agg)
ward_report_agg = aggregate_ida_by_ward(recs, ward_agg)

print("=== Per-Ward Housing Data ===")
header = f"{'Ward':<20} {'Province':<12} {'Houses':<8} {'Minor':<8} {'Moderate':<10} {'Signif':<8} {'Destr':<8} {'TotalDmg':<10} {'Recs':<6}"
print(header)
print("-" * len(header))
for sr in sorted(severity_rows, key=lambda x: x['ward']):
    w = sr['ward']
    ida = ward_report_agg.get(w, {})
    h = ida.get('houses', 0)
    mi = ida.get('h_minor', 0)
    mo = ida.get('h_moderate', 0)
    si = ida.get('h_significant', 0)
    de = ida.get('h_destroyed', 0)
    tot = mi + mo + si + de
    n = ida.get('records', 0)
    prov = sr.get('province', '')
    print(f"{w:<20} {prov:<12} {h:<8} {mi:<8} {mo:<10} {si:<8} {de:<8} {tot:<10} {n:<6}")

print()
print("=== Per-Province Totals ===")
prov_totals = defaultdict(lambda: {
    'houses': 0, 'minor': 0, 'moderate': 0, 'significant': 0,
    'destroyed': 0, 'records': 0, 'wards': 0
})
for sr in severity_rows:
    w = sr['ward']
    ida = ward_report_agg.get(w, {})
    p = sr['province']
    prov_totals[p]['houses'] += ida.get('houses', 0)
    prov_totals[p]['minor'] += ida.get('h_minor', 0)
    prov_totals[p]['moderate'] += ida.get('h_moderate', 0)
    prov_totals[p]['significant'] += ida.get('h_significant', 0)
    prov_totals[p]['destroyed'] += ida.get('h_destroyed', 0)
    prov_totals[p]['records'] += ida.get('records', 0)
    prov_totals[p]['wards'] += 1

for p, d in sorted(prov_totals.items()):
    total_dmg = d['minor'] + d['moderate'] + d['significant'] + d['destroyed']
    print(f"  {p}: {d['wards']} wards, {d['records']} records, "
          f"{d['houses']} houses, minor={d['minor']}, moderate={d['moderate']}, "
          f"significant={d['significant']}, destroyed={d['destroyed']}, "
          f"total_dmg={total_dmg}")

# Also check: what does _agg_chart_housing_by_province produce?
print()
print("=== Chart aggregation (from generate_report_maila._agg_chart_housing_by_province) ===")
from report_maila.analysis_sectoral import analyze_housing
analyses_housing = analyze_housing(severity_rows, ward_report_agg)
table = analyses_housing.get("table", [])
groups = defaultdict(lambda: {"minor": 0, "moderate": 0, "significant": 0, "destroyed": 0})
for r in table:
    if r["houses"] == 0:
        continue
    g = groups[r["province"]]
    g["minor"] += r["h_minor"]
    g["moderate"] += r["h_moderate"]
    g["significant"] += r["h_significant"]
    g["destroyed"] += r["h_destroyed"]

for p, g in sorted(groups.items()):
    tot = g['minor'] + g['moderate'] + g['significant'] + g['destroyed']
    print(f"  {p}: minor={g['minor']}, moderate={g['moderate']}, "
          f"significant={g['significant']}, destroyed={g['destroyed']}, total={tot}")
