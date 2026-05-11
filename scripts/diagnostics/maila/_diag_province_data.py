"""Diagnostic: check all key fields per province to find zero/missing data."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ida_maila.core import load_ida, si, aggregate_by_ward, compute_totals

recs = load_ida()
provinces = sorted(set(r["province_clean"] for r in recs))

for prov in provinces:
    pr = [r for r in recs if r["province_clean"] == prov]
    totals = compute_totals(pr)
    ward_agg = aggregate_by_ward(pr)
    
    print(f"\n{'='*60}")
    print(f"PROVINCE: {prov}  ({len(pr)} records)")
    print(f"{'='*60}")
    
    print(f"\n-- Totals from compute_totals() --")
    for k, v in sorted(totals.items()):
        flag = " *** ZERO" if v == 0 and k not in ("dead",) else ""
        print(f"  {k:25s} = {v}{flag}")
    
    print(f"\n-- Ward Aggregation --")
    for ward, a in sorted(ward_agg.items()):
        print(f"  {ward}: n={a['n']}, pop={a['pop']}, hh={a['hh']}, "
              f"houses={a['houses']}, h_minor={a['h_minor']}, "
              f"h_mod={a['h_moderate']}, h_sig={a['h_significant']}, "
              f"h_dest={a['h_destroyed']}, "
              f"injured={a['injured']}, missing={a['missing']}, dead={a['dead']}")
    
    print(f"\n-- Sample raw record fields (first 3) --")
    for r in pr[:3]:
        print(f"  Village: {r['village_clean']}, Ward: {r['ward_clean']}")
        # Demographics
        print(f"    total_pop={r.get('total_pop')}, total_hh={r.get('total_hh')}, "
              f"total_houses={r.get('total_houses')}")
        # Housing (computed)
        print(f"    h_minor={r.get('h_minor')}, h_moderate={r.get('h_moderate')}, "
              f"h_significant={r.get('h_significant')}, h_destroyed={r.get('h_destroyed')}")
        # Housing raw
        print(f"    houses_minor={r.get('houses_minor')}, "
              f"houses_moderate={r.get('houses_moderate')}, "
              f"houses_significant={r.get('houses_significant')}, "
              f"houses_destroyed={r.get('houses_destroyed')}")
        # Casualties
        print(f"    injured_total={r.get('injured_total')}, "
              f"missing_total={r.get('missing_total')}, "
              f"dead_total={r.get('dead_total')}")
        # Services
        print(f"    svc_health={r.get('svc_health')}, svc_education={r.get('svc_education')}, "
              f"svc_water={r.get('svc_water')}, svc_food={r.get('svc_food')}")
        # Food
        print(f"    food_garden_damage={r.get('food_garden_damage')}, "
              f"livestock_affected={r.get('livestock_affected')}")
        # Health
        print(f"    health_functioning={r.get('health_functioning')}")
        # Infrastructure
        print(f"    road_condition={r.get('road_condition')}, "
              f"bridge_condition={r.get('bridge_condition')}")
        print()

    # Check which numeric fields are ALL zero across province
    print(f"-- Fields that are ALL zero/empty across all {len(pr)} records --")
    check_fields = [
        "total_pop", "total_hh", "total_houses",
        "h_minor", "h_moderate", "h_significant", "h_destroyed",
        "houses_minor", "houses_moderate", "houses_significant", "houses_destroyed",
        "injured_total", "missing_total", "dead_total",
        "kitchen_partial", "kitchen_destroyed",
        "evac_ppl",
    ]
    for f in check_fields:
        vals = [r.get(f) for r in pr]
        numeric = [si(v) or 0 if not isinstance(v, (int, float)) else v for v in vals]
        total = sum(numeric)
        non_zero = sum(1 for v in numeric if v != 0)
        if total == 0:
            print(f"  {f:30s}  ALL ZERO  (raw samples: {vals[:3]})")
        else:
            print(f"  {f:30s}  total={total}, non_zero_count={non_zero}/{len(pr)}")
