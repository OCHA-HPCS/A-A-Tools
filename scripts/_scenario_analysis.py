"""Scenario analysis for affected population model targeting 35-36K."""
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).parent))
from ida.sheet_affected_pop import compute_affected_pop, CENTRAL_FRACTIONS
from analyze_ida import load_ida, load_pcodes, match_pc, si


def build_muni_agg():
    """Build muni_agg using the same key names as sheet_affected_pop expects."""
    pcm = load_pcodes()
    recs = load_ida()
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    muni_agg = {}
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        if not info:
            continue
        name = info["name"]
        if name not in muni_agg:
            muni_agg[name] = {"h_min": 0, "h_maj": 0, "h_dst": 0,
                              "disp": 0, "pop": 0, "hh": 0}
        muni_agg[name]["h_min"] += si(r["h_minor"]) or 0
        muni_agg[name]["h_maj"] += si(r["h_major"]) or 0
        muni_agg[name]["h_dst"] += si(r["h_destroyed"]) or 0
        muni_agg[name]["disp"] += si(r["disp_pop"]) or 0
        muni_agg[name]["pop"] += si(r["pop"]) or 0
        muni_agg[name]["hh"] += si(r["hh"]) or 0
    return pcm, muni_agg


def run_scenario(pcm, muni_agg, fractions, use_floor=True):
    """Run a scenario with custom fractions (mimics compute_affected_pop)."""
    results = []
    for name, info in sorted(pcm.items(), key=lambda x: x[1]["pcode"]):
        phase = info.get("phase", 1)
        pop = info.get("pop24") or info.get("pop23") or 0
        if not pop:
            continue

        fraction = fractions.get(phase, 0)
        severity_affected = pop * fraction

        # IDA floor
        a = muni_agg.get(info["name"], {})
        h_damaged = (a.get("h_min", 0) or 0) + (a.get("h_maj", 0) or 0) + (a.get("h_dst", 0) or 0)
        hh = a.get("hh", 0) or 0
        ida_pop = a.get("pop", 0) or 0
        avg_hh_size = ida_pop / hh if hh > 0 else 4.5
        housing_damage_pop = min(round(h_damaged * avg_hh_size), pop)
        displaced_pop = min(a.get("disp", 0) or 0, pop)

        if use_floor:
            effective_floor = max(housing_damage_pop, displaced_pop)
            affected = round(max(severity_affected, effective_floor))
            floor_type = None
            if affected > round(severity_affected):
                floor_type = "displaced" if displaced_pop > housing_damage_pop else "housing"
        else:
            affected = round(severity_affected)
            floor_type = None

        results.append({
            "pcode": info["pcode"], "name": info["name"], "phase": phase,
            "population": pop, "affected": affected, "floor_type": floor_type,
            "severity_affected": round(severity_affected),
            "housing_damage_pop": housing_damage_pop,
            "displaced_pop": displaced_pop,
        })

    total = sum(r["affected"] for r in results)
    return results, total


def print_scenario(results, total, label, fractions):
    print(f"\n{'='*70}")
    print(f"  {label}")
    print(f"  Fractions: P4={fractions[4]:.0%}, P3={fractions[3]:.0%}, P2={fractions[2]:.0%}, P1={fractions[1]:.0%}")
    print(f"{'='*70}")

    phase_pop = defaultdict(int)
    phase_aff = defaultdict(int)
    phase_count = defaultdict(int)
    floor_count = 0
    for r in results:
        p = r["phase"]
        phase_pop[p] += r["population"]
        phase_aff[p] += r["affected"]
        phase_count[p] += 1
        if r["floor_type"]:
            floor_count += 1

    print(f"  Phase | Munis | Population |  Affected | Fraction")
    print(f"  ------|-------|------------|-----------|--------")
    for p in sorted(phase_pop.keys()):
        print(f"    {p}   |  {phase_count[p]:2d}  | {phase_pop[p]:>10,} | {phase_aff[p]:>9,} | {fractions[p]:.0%}")
    print(f"  Total |  {sum(phase_count.values()):2d}  | {sum(phase_pop.values()):>10,} | {total:>9,} |")
    print(f"  IDA floors applied: {floor_count} municipalities")
    print()


# ── Main ──
pcm, muni_agg = build_muni_agg()

# Current model
print("\n" + "="*70)
print("  CURRENT MODEL")
print("="*70)
results, total = run_scenario(pcm, muni_agg, CENTRAL_FRACTIONS, "Current")
print_scenario(results, total, "Current (baseline)", CENTRAL_FRACTIONS)

# Scenario A: Lower Phase 3 to 70%
fracs_a = {4: 1.00, 3: 0.70, 2: 0.25, 1: 0.05}
results_a, total_a = run_scenario(pcm, muni_agg, fracs_a, "A")
print_scenario(results_a, total_a, "Scenario A: P3=70%, P2=25%", fracs_a)

# Scenario B: Lower Phase 3 to 65%, Phase 2 to 20%
fracs_b = {4: 1.00, 3: 0.65, 2: 0.20, 1: 0.05}
results_b, total_b = run_scenario(pcm, muni_agg, fracs_b, "B")
print_scenario(results_b, total_b, "Scenario B: P3=65%, P2=20%", fracs_b)

# Scenario C: Lower Phase 4 to 90%, Phase 3 to 65%, Phase 2 to 20%
fracs_c = {4: 0.90, 3: 0.65, 2: 0.20, 1: 0.05}
results_c, total_c = run_scenario(pcm, muni_agg, fracs_c, "C")
print_scenario(results_c, total_c, "Scenario C: P4=90%, P3=65%, P2=20%", fracs_c)

# Scenario D: Phase 3=60%, Phase 2=15%
fracs_d = {4: 1.00, 3: 0.60, 2: 0.15, 1: 0.05}
results_d, total_d = run_scenario(pcm, muni_agg, fracs_d, "D")
print_scenario(results_d, total_d, "Scenario D: P3=60%, P2=15%", fracs_d)

# Scenario E: P4=95%, P3=65%, P2=25%, P1=3%
fracs_e = {4: 0.95, 3: 0.65, 2: 0.25, 1: 0.03}
results_e, total_e = run_scenario(pcm, muni_agg, fracs_e, "E")
print_scenario(results_e, total_e, "Scenario E: P4=95%, P3=65%, P2=25%, P1=3%", fracs_e)

# Scenario F: P4=100%, P3=70%, P2=20%, P1=5%
fracs_f = {4: 1.00, 3: 0.70, 2: 0.20, 1: 0.05}
results_f, total_f = run_scenario(pcm, muni_agg, fracs_f, "F")
print_scenario(results_f, total_f, "Scenario F: P4=100%, P3=70%, P2=20%", fracs_f)

# Scenario G: No floor (pure severity-based)
fracs_g = {4: 1.00, 3: 0.80, 2: 0.30, 1: 0.05}
results_g, total_g = run_scenario(pcm, muni_agg, fracs_g, use_floor=False)
print_scenario(results_g, total_g, "Scenario G: Current fractions, NO IDA floor", fracs_g)

# Scenario H: P4=100%, P3=55%, P2=15%, P1=5%
fracs_h = {4: 1.00, 3: 0.55, 2: 0.15, 1: 0.05}
results_h, total_h = run_scenario(pcm, muni_agg, fracs_h)
print_scenario(results_h, total_h, "Scenario H: P3=55%, P2=15%", fracs_h)

# Scenario I: P4=100%, P3=50%, P2=15%, P1=5%
fracs_i = {4: 1.00, 3: 0.50, 2: 0.15, 1: 0.05}
results_i, total_i = run_scenario(pcm, muni_agg, fracs_i)
print_scenario(results_i, total_i, "Scenario I: P3=50%, P2=15%", fracs_i)

# Scenario J: P4=90%, P3=55%, P2=15%, P1=5%
fracs_j = {4: 0.90, 3: 0.55, 2: 0.15, 1: 0.05}
results_j, total_j = run_scenario(pcm, muni_agg, fracs_j)
print_scenario(results_j, total_j, "Scenario J: P4=90%, P3=55%, P2=15%", fracs_j)

# Scenario K: P4=90%, P3=50%, P2=15%, P1=3%
fracs_k = {4: 0.90, 3: 0.50, 2: 0.15, 1: 0.03}
results_k, total_k = run_scenario(pcm, muni_agg, fracs_k)
print_scenario(results_k, total_k, "Scenario K: P4=90%, P3=50%, P2=15%, P1=3%", fracs_k)

# Scenario L: P4=85%, P3=55%, P2=15%, P1=5%
fracs_l = {4: 0.85, 3: 0.55, 2: 0.15, 1: 0.05}
results_l, total_l = run_scenario(pcm, muni_agg, fracs_l)
print_scenario(results_l, total_l, "Scenario L: P4=85%, P3=55%, P2=15%", fracs_l)

# Scenario M: P4=90%, P3=45%, P2=10%, P1=3%
fracs_m = {4: 0.90, 3: 0.45, 2: 0.10, 1: 0.03}
results_m, total_m = run_scenario(pcm, muni_agg, fracs_m)
print_scenario(results_m, total_m, "Scenario M: P4=90%, P3=45%, P2=10%, P1=3%", fracs_m)

# Scenario N: No floor + P4=100%, P3=85%, P2=35%, P1=5%
fracs_n = {4: 1.00, 3: 0.85, 2: 0.35, 1: 0.05}
results_n, total_n = run_scenario(pcm, muni_agg, fracs_n, use_floor=False)
print_scenario(results_n, total_n, "Scenario N: P3=85%, P2=35%, NO floor", fracs_n)

# Scenario O: No floor + P4=100%, P3=80%, P2=40%, P1=10%
fracs_o = {4: 1.00, 3: 0.80, 2: 0.40, 1: 0.10}
results_o, total_o = run_scenario(pcm, muni_agg, fracs_o, use_floor=False)
print_scenario(results_o, total_o, "Scenario O: P3=80%, P2=40%, P1=10%, NO floor", fracs_o)

# Scenario P: Floor capped at severity*1.5 (partial floor)
# For this we need a custom run
def run_capped_floor(pcm, muni_agg, fractions, cap_mult=1.5):
    """Floor is capped at cap_mult * severity_affected."""
    results = []
    for name, info in sorted(pcm.items(), key=lambda x: x[1]["pcode"]):
        phase = info.get("phase", 1)
        pop = info.get("pop24") or info.get("pop23") or 0
        if not pop:
            continue
        fraction = fractions.get(phase, 0)
        severity_affected = pop * fraction

        a = muni_agg.get(info["name"], {})
        h_damaged = (a.get("h_min", 0) or 0) + (a.get("h_maj", 0) or 0) + (a.get("h_dst", 0) or 0)
        hh = a.get("hh", 0) or 0
        ida_pop = a.get("pop", 0) or 0
        avg_hh_size = ida_pop / hh if hh > 0 else 4.5
        housing_damage_pop = min(round(h_damaged * avg_hh_size), pop)
        displaced_pop = min(a.get("disp", 0) or 0, pop)
        effective_floor = max(housing_damage_pop, displaced_pop)

        # Cap the floor
        max_floor = round(severity_affected * cap_mult)
        capped_floor = min(effective_floor, max_floor)
        affected = round(max(severity_affected, capped_floor))
        floor_type = None
        if affected > round(severity_affected):
            floor_type = "capped"

        results.append({
            "pcode": info["pcode"], "name": info["name"], "phase": phase,
            "population": pop, "affected": affected, "floor_type": floor_type,
        })
    return results, sum(r["affected"] for r in results)

# Scenario P: Current fracs + floor capped at 1.2x severity
fracs_p = {4: 1.00, 3: 0.80, 2: 0.30, 1: 0.05}
results_p, total_p = run_capped_floor(pcm, muni_agg, fracs_p, cap_mult=1.2)
print_scenario(results_p, total_p, "Scenario P: Current fracs, floor capped 1.2x", fracs_p)

# Scenario Q: P4=100%, P3=65%, P2=20% + floor capped at 1.3x
fracs_q = {4: 1.00, 3: 0.65, 2: 0.20, 1: 0.05}
results_q, total_q = run_capped_floor(pcm, muni_agg, fracs_q, cap_mult=1.3)
print_scenario(results_q, total_q, "Scenario Q: P3=65%, P2=20%, floor capped 1.3x", fracs_q)

# Scenario R: P4=100%, P3=70%, P2=25% + floor capped at 1.2x
fracs_r = {4: 1.00, 3: 0.70, 2: 0.25, 1: 0.05}
results_r, total_r = run_capped_floor(pcm, muni_agg, fracs_r, cap_mult=1.2)
print_scenario(results_r, total_r, "Scenario R: P3=70%, P2=25%, floor capped 1.2x", fracs_r)

# Summary table
print("\n" + "="*70)
print("  SUMMARY TABLE")
print("="*70)
print(f"  {'Scenario':<45s} | {'Total':>8s} | {'Delta':>7s}")
print(f"  {'-'*45}-+-{'-'*8}-+-{'-'*7}")
scenarios = [
    ("Current (P4=100% P3=80% P2=30% P1=5%)", total),
    ("A: P4=100% P3=70% P2=25% P1=5%", total_a),
    ("B: P4=100% P3=65% P2=20% P1=5%", total_b),
    ("C: P4=90% P3=65% P2=20% P1=5%", total_c),
    ("D: P4=100% P3=60% P2=15% P1=5%", total_d),
    ("E: P4=95% P3=65% P2=25% P1=3%", total_e),
    ("F: P4=100% P3=70% P2=20% P1=5%", total_f),
    ("G: Current fractions, NO IDA floor", total_g),
    ("H: P4=100% P3=55% P2=15% P1=5%", total_h),
    ("I: P4=100% P3=50% P2=15% P1=5%", total_i),
    ("J: P4=90% P3=55% P2=15% P1=5%", total_j),
    ("K: P4=90% P3=50% P2=15% P1=3%", total_k),
    ("L: P4=85% P3=55% P2=15% P1=5%", total_l),
    ("M: P4=90% P3=45% P2=10% P1=3%", total_m),
    ("N: P3=85% P2=35%, NO floor", total_n),
    ("O: P3=80% P2=40% P1=10%, NO floor", total_o),
    ("P: Current fracs, floor capped 1.2x", total_p),
    ("Q: P3=65% P2=20%, floor capped 1.3x", total_q),
    ("R: P3=70% P2=25%, floor capped 1.2x", total_r),
]
target_lo, target_hi = 35000, 36000
for label, t in scenarios:
    delta = t - total
    marker = " <-- IN RANGE" if target_lo <= t <= target_hi else ""
    print(f"  {label:<45s} | {t:>8,} | {delta:>+7,}{marker}")
print(f"\n  Target range: {target_lo:,} - {target_hi:,}")
