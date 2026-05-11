"""One-off check: Chuuk municipality coverage in new IDA data."""
import pandas as pd

csv_path = r'data/events/sinlaku-fsm/needs-assessment/Initial_Damage_Assessment_IDA_-_all_versions_-_Englishen_-_2026-04-23-14-14-59.csv'
df = pd.read_csv(csv_path, sep=';')

state_col = 'General/gl2/State:'
muni_col = 'General/gl2/Municipality/Island:'
village_col = 'General/gl2/Village:'
disaster_col = 'General/gl3/Disaster Name:'
date_col = 'General/gl2/Assessment date & time:'

# === CHUUK SINLAKU-ERA RECORDS ===
chuuk_mask = df[state_col].str.lower().str.contains('chuuk', na=False)
chuuk_df = df[chuuk_mask].copy()

chuuk_df['date_str'] = chuuk_df[date_col].str[:10]
sinlaku_era = chuuk_df[chuuk_df['date_str'] >= '2026-04-08']
print(f'=== CHUUK RECORDS AFTER 2026-04-08 (Sinlaku era per module logic) ===')
print(f'Count: {len(sinlaku_era)}')
print()

sinlaku_named = chuuk_df[chuuk_df[disaster_col].str.lower().str.contains('sinlaku', na=False)]
print(f'Chuuk records with Sinlaku in disaster name: {len(sinlaku_named)}')
print()

non_sinlaku_after = sinlaku_era[~sinlaku_era[disaster_col].str.lower().str.contains('sinlaku', na=False)]
if len(non_sinlaku_after) > 0:
    print(f'Chuuk records after Apr 8 NOT named Sinlaku: {len(non_sinlaku_after)}')
    for _, r in non_sinlaku_after.iterrows():
        print(f'  Municipality: {r[muni_col]}, Village: {r[village_col]}, '
              f'Disaster: {r[disaster_col]}, Date: {r["date_str"]}')
else:
    print('All Chuuk records after Apr 8 are named Sinlaku')
print()

# Municipalities in Sinlaku-era
munis_era = sorted(sinlaku_era[muni_col].unique())
print(f'=== MUNICIPALITIES IN SINLAKU-ERA CHUUK ({len(munis_era)}) ===')
for m in munis_era:
    sub = sinlaku_era[sinlaku_era[muni_col] == m]
    cnt = len(sub)
    villages = sorted(sub[village_col].unique())
    print(f'  {m}: {cnt} records, villages: {villages}')
print()

# Duplicates
dups = sinlaku_era.groupby([muni_col, village_col, 'date_str']).size().reset_index(name='count')
dups_multi = dups[dups['count'] > 1]
if len(dups_multi) > 0:
    print(f'=== DUPLICATE RECORDS (same muni+village+date) ===')
    for _, d in dups_multi.iterrows():
        print(f'  {d[muni_col]} / {d[village_col]} / {d["date_str"]}: {d["count"]}x')
else:
    print('No duplicate records found')
print()

print(f'Date range: {sinlaku_era["date_str"].min()} to {sinlaku_era["date_str"].max()}')
print()

# === NOW CHECK against known 40 municipalities ===
known_40 = {
    'tonoas': 'Dublon (Tonoas)', 'eot': 'Eot', 'tol': 'Faichuk (Tol)',
    'fananu': 'Fananu', 'fanapanges': 'Fanapanges', 'fefen': 'Fefen',
    'fono': 'Fono', 'houk': 'Houk', 'kuttu': 'Kuttu',
    'lekinoch': 'Lekinoch', 'losap': 'Losap', 'makur': 'Makur',
    'moch': 'Moch', 'murilo': 'Murilo', 'nama': 'Nama',
    'namoluk': 'Namoluk', 'nema': 'Nema', 'nomwin': 'Nomwin',
    'oneop': 'Oneop', 'onei': 'Onei (Wonei)', 'onou': 'Onou',
    'onoun': 'Onoun', 'paata': 'Paata', 'parem': 'Param (Parem)',
    'piherech': 'Piherarh (Piherech)', 'piisemwar': 'PiisEmwar',
    'piispenau': 'PiisPenau', 'pollap': 'Pollap', 'polowat': 'Polowat',
    'pulap': 'Pulap', 'pulusuk': 'Pulusuk', 'romanum': 'Romanum',
    'ruo': 'Ruo', 'satowan': 'Satowan', 'siis': 'Siis',
    'ta': 'Ta', 'tamatam': 'Tamatam', 'udot': 'Udot',
    'uman': 'Uman', 'unanu': 'Unanu',
}

# Also check aliases
aliases = {
    'piis-emwar': 'piisemwar', 'piis emwar': 'piisemwar',
    'piis-penau': 'piispenau', 'piispaneu': 'piispenau',
    'fonoton': 'fono', 'romonum': 'romanum', 'lekinioch': 'lekinoch',
    'piherarh': 'piherech', 'wonei': 'onei', 'pollowat': 'polowat',
    'dublon': 'tonoas', 'faichuk': 'tol',
}

data_munis = set(m.lower().strip() for m in sinlaku_era[muni_col].dropna().unique())

covered = []
missing = []
for key, full_name in sorted(known_40.items(), key=lambda x: x[1]):
    if key in data_munis:
        covered.append(full_name)
    else:
        # check aliases
        found = False
        for alias, canon in aliases.items():
            if canon == key and alias in data_munis:
                covered.append(full_name)
                found = True
                break
        if not found:
            missing.append(full_name)

print(f'=== SINLAKU-ERA COVERAGE: {len(covered)}/40 municipalities ===')
print()
print(f'COVERED ({len(covered)}):')
for m in covered:
    print(f'  [x] {m}')
print()
print(f'MISSING ({len(missing)}):')
for m in missing:
    print(f'  [ ] {m}')
print()

# === Data quality: check key fields ===
print('=== DATA QUALITY CHECKS (Sinlaku-era Chuuk) ===')
pop_col = [c for c in df.columns if 'total population' in c.lower() or (c.startswith('2.') and 'population' in c.lower())]
hh_col = [c for c in df.columns if 'total number of household' in c.lower() or (c.startswith('2.') and 'household' in c.lower())]
print(f'Population-like columns: {pop_col[:5]}')
print(f'Household-like columns: {hh_col[:5]}')
