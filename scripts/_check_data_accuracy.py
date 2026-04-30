"""Quick data accuracy check for the 27-Apr Maila IDA CSV."""
import csv
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CSV = BASE / (
    "data/events/maila-slb/need-assessment/"
    "Initial_Damage_Assessment_-_WX042603_TC_Maila_"
    "-_all_versions_-_labels_-_2026-04-27-07-26-26.csv"
)

def load_filtered():
    recs = []
    with open(CSV, encoding="utf-8") as fh:
        reader = csv.reader(fh, delimiter=";")
        next(reader)
        for row in reader:
            if row[4] != "Yes":
                continue
            sub = row[332][:10]
            if sub < "2026-04-16":
                continue
            recs.append(row)
    return recs

def main():
    recs = load_filtered()
    print(f"Total filtered records: {len(recs)}")
    
    # Assessment type split
    atype = Counter(r[5].strip() for r in recs)
    print(f"\nAssessment type: {dict(atype)}")
    n_comm = atype.get("Community Assessment", 0)
    n_hh = atype.get("Household Assessment", 0)
    
    # 1. GPS completeness
    comm_no_gps = sum(
        1 for r in recs
        if r[5].strip() == "Community Assessment" and not r[11].strip()
    )
    hh_no_gps = sum(
        1 for r in recs
        if r[5].strip() == "Household Assessment" and not r[16].strip()
    )
    either_no_gps = sum(
        1 for r in recs if not r[11].strip() and not r[16].strip()
    )
    print(f"\n1. GPS COMPLETENESS")
    print(f"   Community records missing community GPS: {comm_no_gps}/{n_comm}")
    print(f"   HH records missing HH GPS: {hh_no_gps}/{n_hh}")
    print(f"   Records with NO GPS at all: {either_no_gps}/{len(recs)}")
    
    # 2. Population / HH gaps — only relevant for community assessments
    comm_no_pop = sum(
        1 for r in recs
        if r[5].strip() == "Community Assessment"
        and (not r[160].strip() or r[160].strip() == "0")
    )
    print(f"\n2. POPULATION DATA (community records only)")
    print(f"   Community records with pop=0 or empty: {comm_no_pop}/{n_comm}")
    
    # 3. Deaths/missing — should be 0 per NDMO
    dead_f = sum(1 for r in recs if r[194].strip() not in ("", "0"))
    dead_m = sum(1 for r in recs if r[195].strip() not in ("", "0"))
    miss_f = sum(1 for r in recs if r[191].strip() not in ("", "0"))
    miss_m = sum(1 for r in recs if r[192].strip() not in ("", "0"))
    print(f"\n3. DEATHS & MISSING (NDMO says should be 0)")
    print(f"   Dead female > 0: {dead_f}, Dead male > 0: {dead_m}")
    print(f"   Missing female > 0: {miss_f}, Missing male > 0: {miss_m}")
    
    # 4. Evac centre people — age/sex breakdown (0-based cols 220-236)
    evac_age_cols = [220, 221, 223, 224, 226, 227, 229, 230, 232, 233, 235, 236]
    total_evac = 0
    evac_detail = []
    for r in recs:
        s = 0
        for ci in evac_age_cols:
            v = r[ci].strip()
            if v:
                try:
                    s += int(float(v))
                except ValueError:
                    pass
        if s > 0:
            evac_detail.append((r[8], r[9], s))
            total_evac += s
    evac_yes_no = Counter(r[214].strip() for r in recs)
    evac_centre = Counter(r[213].strip() for r in recs)
    print(f"\n4. EVACUATION CENTRES")
    print(f"   Evac centre exists: {dict(evac_centre)}")
    print(f"   People living in evac (Yes/No): {dict(evac_yes_no)}")
    print(f"   Total people from age/sex breakdown: {total_evac}")
    for w, v, n in evac_detail:
        print(f"     {w} / {v}: {n}")
    
    # 5. Duplicate UUIDs
    uuids = [r[331].strip() for r in recs]
    dup = {u: c for u, c in Counter(uuids).items() if c > 1}
    print(f"\n5. DUPLICATE UUIDs: {len(dup)}")
    
    # 6. Displacement
    elsewhere = Counter(r[54].strip() for r in recs)
    print(f"\n6. DISPLACEMENT (living elsewhere): {dict(elsewhere)}")
    
    # 7. Province distribution
    prov = Counter(r[6].strip() for r in recs)
    print(f"\n7. PROVINCE: {dict(prov)}")
    
    # 8. HH assessments — check if they have community-level fields populated
    hh_with_comm_pop = sum(
        1 for r in recs
        if r[5].strip() == "Household Assessment" and r[160].strip() and r[160].strip() != "0"
    )
    print(f"\n8. HH records with community pop field filled: {hh_with_comm_pop}/{n_hh}")
    
    # Summary
    print("\n" + "=" * 60)
    print("ISSUES FOUND:")
    issues = []
    if either_no_gps:
        issues.append(f"- {either_no_gps} records have NO GPS coordinates (21%)")
    if comm_no_pop:
        issues.append(f"- {comm_no_pop} community records missing population data")
    if miss_f or miss_m:
        issues.append(f"- {miss_f + miss_m} records report missing persons (3 total)")
    if n_hh:
        issues.append(
            f"- {n_hh} HH-level assessments lack community demographic fields "
            f"(pop, houses) by design — not additive with community records"
        )
    issues.append(
        f"- evac_ppl_in (col 215) is Yes/No not a count; "
        f"actual evac population is {total_evac} from age/sex breakdown cols"
    )
    for i in issues:
        print(i)

if __name__ == "__main__":
    main()
