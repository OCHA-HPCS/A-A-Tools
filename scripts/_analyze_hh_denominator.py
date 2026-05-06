"""Quick analysis: Impact of changing % Damage denominator from housing total to IDA-reported HH.

New direction from Punya:
  - Use total pop/HH reported in the IDA as denominator
  - Don't use undamaged house (h_ok) data from IDA (reporting issues)
  - Formula: % Damage = (h_destroyed + h_major) / HH * 100
"""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ida.core import load_ida, si, load_pcodes, match_pc
from ida.corrections import apply_corrections


def phase(pct):
    if pct >= 90: return 5
    if pct >= 60: return 4
    if pct >= 30: return 3
    if pct > 0: return 2
    return 1


PHASE_LABELS = {5: "Extreme", 4: "High", 3: "Moderate", 2: "Low", 1: "Minimal"}


def main():
    recs = load_ida()
    apply_corrections(recs)
    pcm = load_pcodes()

    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]
        r["pcode"] = info["pcode"] if info else ""

    # Aggregate per municipality
    agg = defaultdict(lambda: {
        "n": 0, "hh": 0, "pop": 0,
        "h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0, "pcode": ""
    })
    for r in sinlaku:
        m = r.get("official", r["municipality"])
        a = agg[m]
        a["n"] += 1
        a["hh"] += si(r["hh"]) or 0
        a["pop"] += si(r["pop"]) or 0
        a["h_ok"] += si(r["h_ok"]) or 0
        a["h_min"] += si(r["h_minor"]) or 0
        a["h_maj"] += si(r["h_major"]) or 0
        a["h_dst"] += si(r["h_destroyed"]) or 0
        if not a["pcode"]:
            a["pcode"] = r.get("pcode", "")

    # Print header
    hdr = (f"{'Municipality':<15} {'PCode':<6} {'n':>2} {'HH':>5} {'Pop':>6} "
           f"{'h_ok':>5} {'h_min':>5} {'h_maj':>5} {'h_dst':>5} {'TotH':>5} | "
           f"{'Cur%':>6} {'CurPh':>5} | {'HH%':>6} {'HHPh':>4} | {'Change':<10}")
    print(hdr)
    print("-" * len(hdr))

    changes = []
    for m in sorted(agg.keys()):
        a = agg[m]
        h_total = a["h_ok"] + a["h_min"] + a["h_maj"] + a["h_dst"]
        dmg = a["h_dst"] + a["h_maj"]

        # Current method: denominator = housing total (h_ok + h_minor + h_major + h_destroyed)
        cur_pct = (dmg / h_total * 100) if h_total > 0 else 0
        cur_ph = phase(cur_pct)

        # New method: denominator = IDA-reported HH
        hh = a["hh"]
        hh_pct = (dmg / hh * 100) if hh > 0 else 0
        hh_ph = phase(hh_pct)

        change = ""
        if cur_ph != hh_ph:
            change = f"Ph{cur_ph}->{hh_ph}"
            changes.append((m, a["pcode"], cur_ph, hh_ph, cur_pct, hh_pct, hh, h_total, dmg))

        print(f"{m:<15} {a['pcode']:<6} {a['n']:>2} {hh:>5} {a['pop']:>6} "
              f"{a['h_ok']:>5} {a['h_min']:>5} {a['h_maj']:>5} {a['h_dst']:>5} {h_total:>5} | "
              f"{cur_pct:>5.1f}% {cur_ph:>5} | {hh_pct:>5.1f}% {hh_ph:>4} | {change:<10}")

    print(f"\n{'='*80}")
    print(f"PHASE CHANGES SUMMARY: {len(changes)} municipalities affected")
    print(f"{'='*80}")
    print(f"{'Municipality':<15} {'PCode':<6} {'Current':>10} {'New':>10} {'Direction':<6} "
          f"{'Cur%':>7} {'HH%':>7} {'HH':>5} {'TotH':>5} {'Dmg':>5}")
    print("-" * 90)
    for m, pc, old, new, cpct, hpct, hh, htot, dmg in changes:
        direction = "UP" if new > old else "DOWN"
        print(f"{m:<15} {pc:<6} {'Phase '+str(old):>10} {'Phase '+str(new):>10} {direction:<6} "
              f"{cpct:>6.1f}% {hpct:>6.1f}% {hh:>5} {htot:>5} {dmg:>5}")

    # Key insight
    print(f"\n{'='*80}")
    print("KEY INSIGHT:")
    print("  Current formula: % Damage = (destroyed + major) / (h_ok + h_minor + h_major + h_destroyed)")
    print("  New formula:     % Damage = (destroyed + major) / HH_from_IDA")
    print(f"\n  Rationale: h_ok (undamaged houses) reporting has issues across IDA.")
    print(f"  Using HH from total pop field is more reliable denominator.")
    print(f"\n  NOTE: For Yap (Lamotrek, Satawal) - only 2 records with outer island HH.")


if __name__ == "__main__":
    main()
