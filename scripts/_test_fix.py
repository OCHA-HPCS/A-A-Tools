"""Quick test of fixed dedup + aggregation."""
import sys
sys.path.insert(0, "scripts")
from ida_maila.core import load_ida, aggregate_by_ward, compute_totals
from ida_maila.dedup import detect_duplicates

recs = load_ida()
print(f"Loaded: {len(recs)} records")

# Run dedup
pairs = detect_duplicates(recs)
n_dup = sum(1 for r in recs if r.get("is_duplicate"))
print(f"Dedup pairs: {len(pairs)}, records flagged: {n_dup}")

# Aggregation
agg = aggregate_by_ward(recs)
totals = compute_totals(recs)
print(f"\nWards: {len(agg)}")
print(f"Pop: {totals['pop']:,}")
print(f"HH: {totals['hh']:,}")
print(f"Houses: {totals['houses']:,}")
print(f"Injured: {totals['injured']}")
print(f"Missing: {totals['missing']}")
print(f"Dead: {totals['dead']}")
print(f"Houses damaged: {totals['h_total_damaged']:,}")

# Breakdown
n_comm = sum(1 for r in recs if "Household" not in (r.get("assess_type") or ""))
n_hh = sum(1 for r in recs if "Household" in (r.get("assess_type") or ""))
print(f"\nRecord types: {n_comm} community, {n_hh} household")
print(f"Active (non-dup): {len(recs) - n_dup}")

# Compare with old naive sum for reference
naive_pop = sum(int(r.get("total_pop") or 0) for r in recs if not r.get("is_duplicate"))
print(f"\nNaive pop sum (all non-dup): {naive_pop:,}")
print(f"Correct pop (community-first): {totals['pop']:,}")
print(f"Difference avoided: {naive_pop - totals['pop']:,}")
