"""Temp script: map IDA / satellite / SDR coverage per municipality."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from ida.core import load_ida, load_pcodes, match_pc, si
from ida.severity import compute_severity
from ida.satellite import (load_builtup_csv, spatial_join_adm2, aggregate_by_municipality,
    load_wfp_csv, spatial_join_wfp_adm2, aggregate_wfp_by_municipality)

recs = load_ida()
pcm = load_pcodes()
for r in recs:
    if r['state_clean'] == 'Chuuk':
        info, mt = match_pc(r['municipality'], pcm)
        r['official'] = info['name'] if info else ''
sinlaku = [r for r in recs if r['category'] == 'Sinlaku']
deduped = [r for r in sinlaku if not r.get('is_duplicate')]
_, sev_results = compute_severity(deduped)

sat_rows = load_builtup_csv()
sat_rows = spatial_join_adm2(sat_rows)
cop_agg = aggregate_by_municipality(sat_rows)

wfp_rows = load_wfp_csv()
wfp_rows = spatial_join_wfp_adm2(wfp_rows)
wfp_agg = aggregate_wfp_by_municipality(wfp_rows)

all_munis = {v['name'] for v in pcm.values()}
ida_munis = set(sev_results.keys())
cop_munis = set(cop_agg.keys())
wfp_munis = set(wfp_agg.keys())
sat_munis = cop_munis | wfp_munis

print("=== COVERAGE ===")
print(f"Total: {len(all_munis)} | IDA: {len(ida_munis)} | Cop: {len(cop_munis)} | WFP: {len(wfp_munis)}")
print()

no_ida = all_munis - ida_munis
for m in sorted(no_ida):
    src = []
    if m in cop_munis: src.append("COP")
    if m in wfp_munis: src.append("WFP")
    if not src: src.append("SDR-ONLY")
    print(f"  NO-IDA: {m:18s} -> {' + '.join(src)}")

print()
for m in sorted(ida_munis & sat_munis):
    src = []
    if m in cop_munis: src.append("COP")
    if m in wfp_munis: src.append("WFP")
    print(f"  IDA+SAT: {m:18s} -> IDA (precedence) + {'+'.join(src)}")

print()
print("=== Satellite-only municipalities (cop/wfp agg) ===")
for m in sorted(sat_munis - ida_munis):
    cop = cop_agg.get(m, {})
    wfp = wfp_agg.get(m, {})
    cop_dst = cop.get("destroyed", 0) + cop.get("damaged", 0)
    wfp_dmg = wfp.get("likely_damaged", 0)
    wfp_tot = wfp.get("total", 0)
    cop_tot = cop.get("total", 0)
    print(f"  {m:18s} cop_total={cop_tot} cop_dmg={cop_dst} | wfp_total={wfp_tot} wfp_likely_dmg={wfp_dmg}")

# Also show current severity csv source_type
import csv
from ida.core import SEV_PATH
with open(SEV_PATH, "r", encoding="utf-8") as f:
    sev_csv = {row["adm2_name"]: row for row in csv.DictReader(f)}
print()
print("=== CURRENT SOURCE_TYPE per municipality ===")
for m in sorted(all_munis):
    row = sev_csv.get(m, {})
    phase = row.get("severity_phase", "?")
    src_type = row.get("source_type", "?")
    has_ida = "IDA" if m in ida_munis else "   "
    has_sat = "SAT" if m in sat_munis else "   "
    print(f"  {m:18s} Phase {phase} src={src_type:25s} [{has_ida}] [{has_sat}]")
