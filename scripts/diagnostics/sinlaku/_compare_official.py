"""Compare KoBo-derived IDA analysis against Official DECEM/IOM validated data."""
import sys
sys.path.insert(0, ".")
from ida.core import load_ida, load_pcodes, match_pc, si
from ida.official_data import load_official_ida, aggregate_official

# Load KoBo data (our analysis)
recs = load_ida()
sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
pcm = load_pcodes()
for r in sinlaku:
    info, mt = match_pc(r["municipality"], pcm)
    r["official"] = info["name"] if info else r["municipality"]

# Aggregate KoBo
kobo_totals = {
    "pop": sum(si(x.get("pop")) or 0 for x in sinlaku),
    "hh": sum(si(x.get("hh")) or 0 for x in sinlaku),
    "dead": sum(si(x.get("dead")) or 0 for x in sinlaku),
    "injured": sum(si(x.get("injured")) or 0 for x in sinlaku),
    "missing": sum(si(x.get("missing")) or 0 for x in sinlaku),
    "sick": sum(si(x.get("sick")) or 0 for x in sinlaku),
    "disp": sum(si(x.get("disp_pop")) or 0 for x in sinlaku),
    "h_ok": sum(si(x.get("h_ok")) or 0 for x in sinlaku),
    "h_minor": sum(si(x.get("h_minor")) or 0 for x in sinlaku),
    "h_major": sum(si(x.get("h_major")) or 0 for x in sinlaku),
    "h_destroyed": sum(si(x.get("h_destroyed")) or 0 for x in sinlaku),
}

# Load official data
official_recs = load_official_ida()
_, off_totals = aggregate_official(official_recs)

print("=" * 70)
print(f"{'Metric':<25} {'KoBo (Our)':>15} {'Official':>15} {'Diff':>10} {'Status':>8}")
print("=" * 70)
comparisons = [
    ("Municipalities", len(sinlaku), len(official_recs)),
    ("Population", kobo_totals["pop"], off_totals["pop"]),
    ("Households", kobo_totals["hh"], off_totals["hh"]),
    ("Dead", kobo_totals["dead"], off_totals["dead"]),
    ("Injured", kobo_totals["injured"], off_totals["inj"]),
    ("Missing", kobo_totals["missing"], off_totals["miss"]),
    ("Sick", kobo_totals["sick"], off_totals["sick"]),
    ("Displaced", kobo_totals["disp"], off_totals["disp"]),
    ("Houses Undamaged", kobo_totals["h_ok"], off_totals["h_ok"]),
    ("Houses Partial/Minor", kobo_totals["h_minor"], off_totals["h_min"]),
    ("Houses Major", kobo_totals["h_major"], off_totals["h_maj"]),
    ("Houses Destroyed", kobo_totals["h_destroyed"], off_totals["h_dst"]),
]

mismatches = 0
for label, kobo, official in comparisons:
    diff = kobo - official
    status = "OK" if diff == 0 else "MISMATCH"
    if diff != 0:
        mismatches += 1
    print(f"{label:<25} {kobo:>15,} {official:>15,} {diff:>+10,} {status:>8}")

total_h_kobo = kobo_totals["h_ok"] + kobo_totals["h_minor"] + kobo_totals["h_major"] + kobo_totals["h_destroyed"]
total_h_off = off_totals["h_ok"] + off_totals["h_min"] + off_totals["h_maj"] + off_totals["h_dst"]
diff = total_h_kobo - total_h_off
status = "OK" if diff == 0 else "MISMATCH"
if diff != 0:
    mismatches += 1
print(f"{'Total Houses':<25} {total_h_kobo:>15,} {total_h_off:>15,} {diff:>+10,} {status:>8}")

print("=" * 70)
if mismatches == 0:
    print("\nRESULT: ALL FIELDS MATCH - Our data is aligned to official IDA.")
else:
    print(f"\nRESULT: {mismatches} field(s) differ between KoBo source and official.")
    print("This is expected - official data went through DECEM/IOM validation.")
    print("The official figures should be used as authoritative reference.")

print(f"\nOur KoBo source: IDA_FSM_2026-05-01-11-08-59.csv (42 Sinlaku records)")
print(f"Official source: ida_sinlaku_raw_plusLookup.xlsx (SPREP, May 2026)")

# Municipality-level comparison for key differences
print("\n" + "=" * 70)
print("MUNICIPALITY-LEVEL DIFFERENCES (Houses Destroyed)")
print("=" * 70)
kobo_by_muni = {}
for r in sinlaku:
    m = r.get("official") or r["municipality"]
    kobo_by_muni[m] = {
        "h_dst": si(r.get("h_destroyed")) or 0,
        "h_maj": si(r.get("h_major")) or 0,
        "disp": si(r.get("disp_pop")) or 0,
        "pop": si(r.get("pop")) or 0,
    }

off_by_muni = {}
for rec in official_recs:
    m = rec["municipality_clean"]
    off_by_muni[m] = {
        "h_dst": si(rec.get("h_destroyed")) or 0,
        "h_maj": si(rec.get("h_major")) or 0,
        "disp": si(rec.get("disp_pop")) or 0,
        "pop": si(rec.get("pop")) or 0,
    }

diffs_found = []
for m in sorted(set(list(kobo_by_muni.keys()) + list(off_by_muni.keys()))):
    k = kobo_by_muni.get(m, {"h_dst": 0, "h_maj": 0, "disp": 0, "pop": 0})
    o = off_by_muni.get(m, {"h_dst": 0, "h_maj": 0, "disp": 0, "pop": 0})
    if k["h_dst"] != o["h_dst"] or k["h_maj"] != o["h_maj"] or k["disp"] != o["disp"]:
        diffs_found.append((m, k, o))

if diffs_found:
    print(f"{'Municipality':<15} {'KoBo Dest':>10} {'Off Dest':>10} "
          f"{'KoBo Maj':>10} {'Off Maj':>10} {'KoBo IDPs':>10} {'Off IDPs':>10}")
    print("-" * 75)
    for m, k, o in diffs_found:
        print(f"{m:<15} {k['h_dst']:>10} {o['h_dst']:>10} "
              f"{k['h_maj']:>10} {o['h_maj']:>10} {k['disp']:>10} {o['disp']:>10}")
else:
    print("No municipality-level differences found!")
