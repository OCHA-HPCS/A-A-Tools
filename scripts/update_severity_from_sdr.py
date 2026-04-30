"""Update severity CSV with new evidence from SDR PDFs (CDEOC SitRep #2, #3).

No phase changes — enriches sources and justifications for affected municipalities.
"""

import csv
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "severity" / "chuuk_severity.csv"

# Map pcode -> (source_addition, justification_addition)
UPDATES = {
    "FM201": (  # Weno
        "CDEOC SitRep #2 (9-10 Apr); CDEOC SitRep #3 (12 Apr)",
        "; village-level blackout in Wichap, Epinup, Neauo, Mwan, Sapuk, Penia, Peniesene, Tunuk, Mechitiw with all power and phone lines down (SitRep #2); Governor's Office, Admin Building, Education, DPS jail flooded and damaged (SitRep #2/#3); Governor's Decree USD 200,000 (SitRep #3); storm center 9 mi NNW of lagoon at 150 mph sustained (SitRep #3)"
    ),
    "FM204": (  # Tonoas
        "CDEOC SitRep #2 (9-10 Apr)",
        "; fatality confirmed as falling tree on Tonoas (SitRep #2)"
    ),
    "FM205": (  # Fefen
        "CDEOC SitRep #2 (9-10 Apr); CDEOC SitRep #3 (12 Apr)",
        "; 2 boats capsized off Fefen coast, 1 person missing at sea (SitRep #2); explicit food/water shortage for sheltered people (SitRep #3); shelters in schools and churches (SitRep #2)"
    ),
    "FM207": (  # Uman
        "CDEOC SitRep #3 (12 Apr)",
        "; explicit food/water shortage for sheltered people (SitRep #3)"
    ),
    "FM208": (  # Parem
        "CDEOC SitRep #3 (12 Apr)",
        "; water shortage explicitly reported (SitRep #3)"
    ),
    "FM209": (  # Eot
        "CDEOC SitRep #2 (9-10 Apr)",
        "; shelters in schools/churches confirmed (SitRep #2)"
    ),
    "FM212": (  # Fanapanges
        "CDEOC SitRep #2 (9-10 Apr); CDEOC SitRep #3 (12 Apr)",
        "; food shortage for people in shelters reported (SitRep #3); shelters in schools/churches (SitRep #2)"
    ),
    "FM214": (  # Paata
        "CDEOC SitRep #2 (9-10 Apr)",
        "; shelters in schools/churches at 'Paata Sepeta' confirmed (SitRep #2)"
    ),
    "FM236": (  # Piherech (Piherarh)
        "CDEOC SitRep #2 (9-10 Apr); CDEOC SitRep #3 (12 Apr)",
        "; Facebook Live video shows flattened trees and roofs peeled (SitRep #2); displaced Piherarh community on Weno needs immediate shelters (SitRep #3)"
    ),
}


def main():
    # Read
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = list(reader.fieldnames)
        rows = [dict(r) for r in reader]

    updated = 0
    for row in rows:
        pcode = row.get("adm2_pcode", "")
        if pcode in UPDATES:
            src_add, just_add = UPDATES[pcode]
            # Append source
            existing_src = row["source"]
            if src_add not in existing_src:
                row["source"] = existing_src + "; " + src_add
            # Append justification
            existing_just = row["justification"]
            if just_add.lstrip("; ")[:30] not in existing_just:
                row["justification"] = existing_just + just_add
            updated += 1
            print(f"  Updated {pcode} ({row['adm2_name']})")

    # Write
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nUpdated {updated} rows in {CSV_PATH.name}")


if __name__ == "__main__":
    main()
