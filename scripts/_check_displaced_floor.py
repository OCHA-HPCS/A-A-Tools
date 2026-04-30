"""Quick check: displaced floor impact per scenario."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from affected_pop.core import compute_all_scenarios

rows, results = compute_all_scenarios()
print("Displaced floor impact by scenario:\n")
for sname, res in results.items():
    n_h = sum(1 for m in res["municipalities"] if m.get("floor_type") == "housing")
    n_d = sum(1 for m in res["municipalities"] if m.get("floor_type") == "displaced")
    total = res["affected_total"]
    print(f"{sname:25s}: {total:>6,}  (housing floor={n_h}, displaced floor={n_d})")
    for m in res["municipalities"]:
        if m.get("floor_type") == "displaced":
            print(f"    {m['adm2_name']:20s}: disp={m['displaced_pop']:>5,}  hsg_dmg={m['housing_damage_pop']:>5,}")
    print()
