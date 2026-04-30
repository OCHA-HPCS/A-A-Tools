"""Extract key findings from TC Maila IDA dataset."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from ida_maila.core import load_ida, aggregate_by_ward, compute_totals, PHASE_LABELS, SVC_COLS, INFRA_COLS
from ida_maila.severity import compute_severity

recs = load_ida()
ward_agg = aggregate_by_ward(recs)
totals = compute_totals(recs)
sev = compute_severity(recs)

print("=== TC MAILA IDA KEY FINDINGS — Solomon Islands (Choiseul Province) ===")
print(f"Assessment period: 17-23 April 2026")
print(f"Records: {len(recs)} community assessments")
print(f"Wards assessed: {len(ward_agg)}")
villages = set(r["village_clean"] for r in recs)
constits = set(r["constituency_clean"] for r in recs)
print(f"Villages assessed: {len(villages)}")
print(f"Constituencies: {len(constits)} ({', '.join(sorted(constits))})")
print()

print("--- POPULATION ---")
print(f"Total population assessed: {totals['pop']:,}")
print(f"Total households: {totals['hh']:,}")
print()

print("--- CASUALTIES ---")
inj_c = sum(1 for r in recs if r["injured_total"] > 0)
mis_c = sum(1 for r in recs if r["missing_total"] > 0)
ded_c = sum(1 for r in recs if r["dead_total"] > 0)
print(f"Injured: {totals['injured']:,} ({inj_c} communities reporting)")
print(f"Missing: {totals['missing']:,} ({mis_c} communities reporting)")
print(f"Deceased: {totals['dead']:,} ({ded_c} communities reporting)")
print()

print("--- HOUSING DAMAGE ---")
h = {k: sum(a[k] for a in ward_agg.values()) for k in ["h_minor","h_moderate","h_significant","h_destroyed","houses"]}
total_dmg = h["h_minor"] + h["h_moderate"] + h["h_significant"] + h["h_destroyed"]
pct = round(total_dmg / h["houses"] * 100, 1) if h["houses"] else 0
print(f"Total houses: {h['houses']:,}")
print(f"  Minor damage: {h['h_minor']:,}")
print(f"  Moderate damage: {h['h_moderate']:,}")
print(f"  Significant damage: {h['h_significant']:,}")
print(f"  Destroyed: {h['h_destroyed']:,}")
print(f"  Total damaged/destroyed: {total_dmg:,} ({pct}% of total)")
print()

print("--- SEVERITY BY WARD ---")
for w in sorted(sev):
    s = sev[w]
    p = s["derived"]
    print(f"  {w}: Phase {p} ({PHASE_LABELS[p]}) — weighted={s['weighted']:.2f}, pop={s['agg']['pop']:,}, n={s['agg']['n']}, conf={s['confidence']}")
print()

print("--- SERVICES ACCESS (Severe/Moderate counts) ---")
for col_key, label in SVC_COLS:
    cnt = sum(1 for r in recs if (r.get(col_key) or "").strip() in ("Severe", "Moderate"))
    pct_s = round(cnt / len(recs) * 100, 1)
    print(f"  {label}: {cnt}/{len(recs)} ({pct_s}%)")
print()

print("--- INFRASTRUCTURE (Destroyed/Inaccessible) ---")
for col_key, label in INFRA_COLS:
    dest = sum(1 for r in recs if (r.get(col_key) or "").strip() in ("Destroyed", "Damaged and not accessible"))
    pct_i = round(dest / len(recs) * 100, 1)
    print(f"  {label}: {dest}/{len(recs)} ({pct_i}%)")
print()

print("--- FOOD SECURITY ---")
gd = sum(1 for r in recs if (r.get("food_garden_damage") or "").strip() in ("Destroyed", "Significant Damage"))
lv = sum(1 for r in recs if str(r.get("livestock_affected", "")).strip().lower() == "yes")
cc = sum(1 for r in recs if str(r.get("cash_crops_affected", "")).strip().lower() == "yes")
fi = sum(1 for r in recs if str(r.get("fisheries_affected", "")).strip().lower() == "yes")
print(f"  Gardens destroyed/significant: {gd}/{len(recs)} ({round(gd/len(recs)*100,1)}%)")
print(f"  Livestock affected: {lv}/{len(recs)} ({round(lv/len(recs)*100,1)}%)")
print(f"  Cash crops affected: {cc}/{len(recs)} ({round(cc/len(recs)*100,1)}%)")
print(f"  Fisheries affected: {fi}/{len(recs)} ({round(fi/len(recs)*100,1)}%)")
print()

print("--- HEALTH & EDUCATION ---")
hf = sum(1 for r in recs if (r.get("health_functioning") or "").strip() == "No")
sf = sum(1 for r in recs if (r.get("school_functioning") or "").strip() == "No")
print(f"  Health facilities NOT functioning: {hf}/{len(recs)} ({round(hf/len(recs)*100,1)}%)")
print(f"  Schools NOT functioning: {sf}/{len(recs)} ({round(sf/len(recs)*100,1)}%)")
print()

print("--- WORST-HIT WARD ---")
worst_w = max(sev, key=lambda w: sev[w]["weighted"])
ws_ = sev[worst_w]
wa = ward_agg[worst_w]
print(f"  {worst_w}: Phase {ws_['derived']} ({PHASE_LABELS[ws_['derived']]})")
print(f"    Pop: {wa['pop']:,}, HH: {wa['hh']:,}")
print(f"    Destroyed: {wa['h_destroyed']}, Significant: {wa['h_significant']}")
print(f"    Injured: {wa['injured']}, Missing: {wa['missing']}, Dead: {wa['dead']}")
