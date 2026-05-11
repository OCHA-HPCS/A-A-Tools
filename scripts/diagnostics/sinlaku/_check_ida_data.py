"""Check IDA data from JSON summary against the report."""
import json
import csv

# Read JSON summary
with open('data/events/sinlaku-fsm/needs-assessment/chuuk_ida_summary.json', 'r') as f:
    data = json.load(f)

# Read severity CSV for phase info
sev = {}
with open('data/events/sinlaku-fsm/severity/chuuk_severity.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        sev[row['adm2_pcode']] = row

# Print complete data for ALL municipalities
print("=== COMPLETE IDA SUMMARY ===")
header = f"{'Municipality':<15} {'PCode':<7} {'Region':<12} {'Sub-group':<22} {'n':>3} {'Pop':>7} {'HH':>6} {'OK':>5} {'Min':>5} {'Maj':>5} {'Dest':>5} {'Disp':>6} {'Dead':>4} {'Inj':>4} {'Miss':>4} {'Sick':>5} {'Phase':>5}"
print(header)
print("-" * len(header))

totals = {'hh':0, 'ok':0, 'min':0, 'maj':0, 'dest':0, 'disp':0, 'dead':0, 'inj':0, 'miss':0, 'sick':0}
regions = {}

for name, d in sorted(data.items(), key=lambda x: x[1].get('pcode', '')):
    pc = d.get('pcode', '')
    phase = sev.get(pc, {}).get('severity_phase', '?')
    region = d.get('region', '')
    sub = d.get('sub_group', '')
    n = d.get('n', 0)
    pop = d.get('pop', 0)
    hh = d.get('hh', 0)
    ok = d.get('h_ok', 0)
    mn = d.get('h_minor', 0)
    mj = d.get('h_major', 0)
    dt = d.get('h_destroyed', 0)
    dp = d.get('displaced_pop', 0)
    dd = d.get('dead', 0)
    ij = d.get('injured', 0)
    ms = d.get('missing', 0)
    sk = d.get('sick', 0)

    for k, v in [('hh',hh),('ok',ok),('min',mn),('maj',mj),('dest',dt),('disp',dp),('dead',dd),('inj',ij),('miss',ms),('sick',sk)]:
        totals[k] += v

    # Regional aggregation
    key = (region, sub)
    if key not in regions:
        regions[key] = {'hh':0, 'ok':0, 'min':0, 'maj':0, 'dest':0, 'disp':0, 'dead':0, 'inj':0, 'miss':0, 'sick':0, 'count':0, 'pop':0}
    for k, v in [('hh',hh),('ok',ok),('min',mn),('maj',mj),('dest',dt),('disp',dp),('dead',dd),('inj',ij),('miss',ms),('sick',sk),('pop',pop)]:
        regions[key][k] += v
    regions[key]['count'] += 1

    src = d.get('source_type', sev.get(pc, {}).get('source_type', ''))
    print(f"{name:<15} {pc:<7} {region:<12} {sub:<22} {n:>3} {pop:>7} {hh:>6} {ok:>5} {mn:>5} {mj:>5} {dt:>5} {dp:>6} {dd:>4} {ij:>4} {ms:>4} {sk:>5} {phase:>5}")

print("-" * len(header))
print(f"{'TOTALS':<15} {'':7} {'':12} {'':22} {'':3} {'':7} {totals['hh']:>6} {totals['ok']:>5} {totals['min']:>5} {totals['maj']:>5} {totals['dest']:>5} {totals['disp']:>6} {totals['dead']:>4} {totals['inj']:>4} {totals['miss']:>4} {totals['sick']:>5}")

print("\n=== REGIONAL / SUB-REGIONAL SUMMARY ===")
header2 = f"{'Region':<12} {'Sub-group':<22} {'Munis':>5} {'Pop':>7} {'HH':>6} {'OK':>5} {'Min':>5} {'Maj':>5} {'Dest':>5} {'Disp':>6} {'Dead':>4} {'Sick':>5}"
print(header2)
print("-" * len(header2))

region_totals = {}
for (region, sub), vals in sorted(regions.items()):
    if region not in region_totals:
        region_totals[region] = {'hh':0, 'ok':0, 'min':0, 'maj':0, 'dest':0, 'disp':0, 'dead':0, 'sick':0, 'count':0, 'pop':0}
    for k in ['hh','ok','min','maj','dest','disp','dead','sick','pop','count']:
        region_totals[region][k] += vals[k]
    print(f"{region:<12} {sub:<22} {vals['count']:>5} {vals['pop']:>7} {vals['hh']:>6} {vals['ok']:>5} {vals['min']:>5} {vals['maj']:>5} {vals['dest']:>5} {vals['disp']:>6} {vals['dead']:>4} {vals['sick']:>5}")

print("-" * len(header2))
print("\n=== REGION TOTALS ===")
for region, vals in sorted(region_totals.items()):
    pct = (vals['dest']+vals['maj'])/vals['hh']*100 if vals['hh'] > 0 else 0
    print(f"{region:<12} {vals['count']:>5} munis  Pop={vals['pop']:>7}  HH={vals['hh']:>6}  OK={vals['ok']:>5}  Min={vals['min']:>5}  Maj={vals['maj']:>5}  Dest={vals['dest']:>5}  %D+M={pct:>5.1f}%  Disp={vals['disp']:>6}  Dead={vals['dead']:>4}  Sick={vals['sick']:>5}")

# Grand total
t = totals
pct = (t['dest']+t['maj'])/t['hh']*100 if t['hh'] > 0 else 0
print(f"\n{'GRAND TOTAL':12} HH={t['hh']}  OK={t['ok']}  Min={t['min']}  Maj={t['maj']}  Dest={t['dest']}  %D+M={pct:.1f}%  Disp={t['disp']}  Dead={t['dead']}  Inj={t['inj']}  Miss={t['miss']}  Sick={t['sick']}")
print(f"Total damaged (Dest+Maj+Min): {t['dest']+t['maj']+t['min']}")
print(f"Damage rate: {(t['hh']-t['ok'])/t['hh']*100:.1f}%")
