"""One-off regional IDA crosstab analysis for SA report."""
import csv, collections

CSV = r'c:\Users\Hussain\Fawad-Software-Projects\A-A-Tools\data\events\sinlaku-fsm\needs-assessment\Initial_Damage_Assessment_IDA_-_all_versions_-_Englishen_-_2026-04-24-06-06-54.csv'

namoneas = {'Udot','Uman','Fefen','Parem','Romanum','Tonoas','Weno','Piis-Emwar','PiisEmwar','Piis-Penau','PiisPenau','Tol','Polle','Eot'}
faichuk = {'Fanapanges','Wonei','Onei','Piherech','Siis'}
mortlocks = {'Kuttu','Losap','Moch','Ettal','Oneop','Lekinoch','Nama','Namoluk','Lekinioch','Nema','Satowan','Ta'}
northwest = {'Fananu','Fono','Houk','Makur','Murillo','Onou','Onoun','Paata','Pollap','Polowat','Ruo','Tamatam','Unanu','Nomwin'}

rows = []
with open(CSV, encoding='utf-8') as f:
    reader = csv.DictReader(f, delimiter=';')
    for r in reader:
        dn = r.get('General/gl3/Disaster Name:','').strip().lower()
        if ('sinlaku' in dn or dn in ('typhoon','')) and 'Chuuk' in r.get('General/gl2/State:',''):
            muni = r.get('General/gl2/Municipality/Island:','').strip()
            if muni == 'Onei': muni = 'Wonei'
            rows.append((muni, r))

def region(m):
    if m in namoneas: return 'Lagoon-Namoneas'
    if m in faichuk: return 'Lagoon-Faichuk'
    if m in mortlocks: return 'Mortlocks'
    if m in northwest: return 'Northwest'
    return 'Unknown'

def si(v):
    try: return int(v)
    except: return 0

muni_data = {}
for muni, r in rows:
    if muni not in muni_data:
        muni_data[muni] = []
    muni_data[muni].append(r)

fields = ['munis','pop','hh','destroyed','major','minor','undamaged',
          'displaced','sick','dead','water_unsafe','water_safe',
          'no_soap','has_soap','no_health','limited_health','yes_health',
          'no_school','limited_school','yes_school',
          'food_lt1wk','food_1wk','food_2wk','food_4wk',
          'banana_full','breadfruit_full','taro_full',
          'psycho_no','psycho_yes','meds_no','meds_limited','meds_yes',
          'coping_weak','coping_moderate','coping_strong']

reg = collections.OrderedDict()
for rname in ['Lagoon-Namoneas','Lagoon-Faichuk','Mortlocks','Northwest']:
    reg[rname] = {k:0 for k in fields}

for muni, recs in muni_data.items():
    rname = region(muni)
    if rname == 'Unknown':
        print(f'UNKNOWN REGION: {muni}')
        continue
    d = reg[rname]
    d['munis'] += 1
    r = recs[0]
    d['pop'] += si(r.get('3. Local Demographics/gl8/Number of Population:',''))
    d['hh'] += si(r.get('3. Local Demographics/gl8/Number of Households:',''))
    d['destroyed'] += si(r.get('3. Local Demographics/gl13/Number of Fully damaged/Destroyed Houses:',''))
    d['major'] += si(r.get('3. Local Demographics/gl13/Number of Houses with Major damage:',''))
    d['minor'] += si(r.get('3. Local Demographics/gl13/Number of Houses with Minor damage:',''))
    d['undamaged'] += si(r.get('3. Local Demographics/gl13/Number of Undamaged Houses:',''))
    d['displaced'] += si(r.get('3. Local Demographics/3.6 Displaced Population - Demographics/Number of Displaced Population:',''))
    d['sick'] += si(r.get('3. Local Demographics/g11/Number of People who are sick:',''))
    d['dead'] += si(r.get('3. Local Demographics/g11/Number of People who are dead:',''))
    
    ws = r.get('4. Water, Sanitation and Hygiene/gl24/4.4 Is the water safe to drink?','').strip().lower()
    if ws == 'no': d['water_unsafe'] += 1
    elif ws == 'yes': d['water_safe'] += 1
    
    soap = r.get('4. Water, Sanitation and Hygiene/gl26/4.7 Are soap and water available for handwashing in the selected shelters?','').strip().lower()
    if soap == 'no': d['no_soap'] += 1
    elif soap == 'yes': d['has_soap'] += 1
    
    ha = r.get('9. Health/9.1 Are people able to access health services?','').strip().lower()
    if ha == 'no': d['no_health'] += 1
    elif 'limited' in ha: d['limited_health'] += 1
    elif ha == 'yes': d['yes_health'] += 1
    
    ps = r.get('9. Health/9.2 Is psycho-social support available?','').strip().lower()
    if ps == 'no': d['psycho_no'] += 1
    elif ps == 'yes': d['psycho_yes'] += 1
    
    med = r.get('9. Health/9.3 Are medicines and medical supplies available?','').strip().lower()
    if med == 'no': d['meds_no'] += 1
    elif 'limited' in med: d['meds_limited'] += 1
    elif med == 'yes': d['meds_yes'] += 1
    
    sc = r.get('8. Education/8.1 Do children have access to schools?','').strip().lower()
    if sc == 'no': d['no_school'] += 1
    elif 'limited' in sc: d['limited_school'] += 1
    elif sc == 'yes': d['yes_school'] += 1
    
    fd = r.get('7. Agricultural Damage/gl30/7.2 How long is the current food supply expected to last?','').strip().lower()
    if 'less' in fd: d['food_lt1wk'] += 1
    elif '1_week' in fd or '1 week' in fd: d['food_1wk'] += 1
    elif '2_week' in fd or '2 week' in fd: d['food_2wk'] += 1
    elif '4_week' in fd or '4 week' in fd or 'more' in fd: d['food_4wk'] += 1
    
    banana = r.get('7. Agricultural Damage/gl29/Disruption Impact - Banana','').strip().lower()
    if 'full' in banana: d['banana_full'] += 1
    bf = r.get('7. Agricultural Damage/gl29/Disruption Impact - Breadfruit','').strip().lower()
    if 'full' in bf: d['breadfruit_full'] += 1
    ty = r.get('7. Agricultural Damage/gl29/Disruption Impact - Taro/Yam','').strip().lower()
    if 'full' in ty: d['taro_full'] += 1
    
    cope = r.get('12. Overall Coping:','').strip().lower()
    if 'weak' in cope: d['coping_weak'] += 1
    elif 'moderate' in cope: d['coping_moderate'] += 1
    elif 'strong' in cope: d['coping_strong'] += 1

print('=== REGIONAL IDA CROSSTAB (Municipality-level aggregation) ===\n')
for rname, d in reg.items():
    total_h = d['destroyed']+d['major']+d['minor']+d['undamaged']
    pct = f"{(d['destroyed']+d['major'])/total_h*100:.1f}%" if total_h>0 else 'N/A'
    drate = f"{d['displaced']/d['pop']*100:.1f}%" if d['pop']>0 else 'N/A'
    print(f'--- {rname} ({d["munis"]} municipalities) ---')
    print(f'  Pop: {d["pop"]:,}  HH: {d["hh"]:,}')
    print(f'  Housing: {d["destroyed"]} destroyed, {d["major"]} major, {d["minor"]} minor, {d["undamaged"]} undamaged  [{pct} destroyed+major]')
    print(f'  Displaced: {d["displaced"]:,} [{drate}]  Sick: {d["sick"]:,}  Dead: {d["dead"]}')
    print(f'  Water unsafe: {d["water_unsafe"]}/{d["munis"]}  No soap: {d["no_soap"]}/{d["munis"]}')
    print(f'  Health: no={d["no_health"]} limited={d["limited_health"]} yes={d["yes_health"]}')
    print(f'  Meds: no={d["meds_no"]} limited={d["meds_limited"]} yes={d["meds_yes"]}')
    print(f'  Psycho: no={d["psycho_no"]} yes={d["psycho_yes"]}')
    print(f'  School: no={d["no_school"]} limited={d["limited_school"]} yes={d["yes_school"]}')
    print(f'  Food: <1wk={d["food_lt1wk"]} 1wk={d["food_1wk"]} 2wk={d["food_2wk"]} 4wk+={d["food_4wk"]}')
    print(f'  Crops destroyed: banana={d["banana_full"]} breadfruit={d["breadfruit_full"]} taro={d["taro_full"]}')
    print(f'  Coping: weak={d["coping_weak"]} moderate={d["coping_moderate"]} strong={d["coping_strong"]}')
    print()

# Combined views
lc = {k: reg['Lagoon-Namoneas'][k]+reg['Lagoon-Faichuk'][k] for k in fields}
oc = {k: reg['Mortlocks'][k]+reg['Northwest'][k] for k in fields}
for label, c in [('LAGOON COMBINED', lc), ('OUTER ISLANDS COMBINED', oc)]:
    th = c['destroyed']+c['major']+c['minor']+c['undamaged']
    pct = f"{(c['destroyed']+c['major'])/th*100:.1f}%" if th>0 else 'N/A'
    dr = f"{c['displaced']/c['pop']*100:.1f}%" if c['pop']>0 else 'N/A'
    print(f'--- {label} ({c["munis"]} municipalities) ---')
    print(f'  Pop: {c["pop"]:,}  HH: {c["hh"]:,}')
    print(f'  Housing: {c["destroyed"]} destroyed, {c["major"]} major, {c["minor"]} minor  [{pct}]')
    print(f'  Displaced: {c["displaced"]:,} [{dr}]  Sick: {c["sick"]:,}')
    print(f'  Water unsafe: {c["water_unsafe"]}/{c["munis"]}  No soap: {c["no_soap"]}/{c["munis"]}')
    print(f'  Health no: {c["no_health"]}/{c["munis"]}  Psycho no: {c["psycho_no"]}/{c["munis"]}')
    print(f'  Food <1wk: {c["food_lt1wk"]}/{c["munis"]}')
    print(f'  Crops destroyed: banana={c["banana_full"]} breadfruit={c["breadfruit_full"]} taro={c["taro_full"]}')
    print(f'  Coping: weak={c["coping_weak"]} moderate={c["coping_moderate"]} strong={c["coping_strong"]}')
    print()
