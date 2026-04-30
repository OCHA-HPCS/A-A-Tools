"""Update Chuuk severity CSV: apply IDA thresholds + SDR evidence, restrict Phase 5.

Phase 5 (Catastrophe) is reserved for municipalities with IDA-confirmed >=90%
housing destruction or equivalent extreme indicators. SDR-only evidence is
insufficient for Phase 5.

Changes:
  Downgrades (Phase 5 -> 4, no IDA to justify 90%+ threshold):
    FM201 Weno, FM204 Tonoas, FM233 Onoun
  Upgrades (IDA-based):
    FM210 Udot -> Phase 5 (100% housing destroyed)
    FM232 Makur -> Phase 4 (75% housing)
    FM234 Onou -> Phase 4 (61% housing + food <1 week)
    FM217 Nema -> Phase 3 (mortality 5.9/1000 + no health)
    FM225 Kuttu -> Phase 3 (food 1 week + no safe water)
  Justification cleanup: remove misleading "confirms Phase 5" annotations
"""

import csv
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "events" / "sinlaku-fsm" / "severity" / "chuuk_severity.csv"

# pcode -> (new_phase, new_label, justification_replacement_or_None)
UPDATES = {
    # === Phase 5 -> Phase 4 downgrades (no IDA to justify 90%+ threshold) ===
    "FM201": (
        4, "Phase 4 – High impact",
        "State capital; roads impassable; hospitals on backup power only; 75% power distribution damage; government facilities without running water; contaminated rainwater catchments; communications disruption; fuel/water shortages; civil unrest linked to supply shortages (IFRC #2); 4 fatalities statewide; village-level blackout in Wichap, Epinup, Neauo, Mwan, Sapuk, Penia, Peniesene, Tunuk, Mechitiw with all power and phone lines down (SitRep #2); Governor's Office, Admin Building, Education, DPS jail flooded and damaged (SitRep #2/#3); Governor's Decree USD 200,000 (SitRep #3); storm center 9 mi NNW of lagoon at 150 mph sustained (SitRep #3); CDEOC SitRep #4-6 confirm ongoing infrastructure collapse but no IDA housing data yet -- Phase 4 (no IDA to confirm >=90% housing threshold for Phase 5)"
    ),
    "FM204": (
        4, "Phase 4 – High impact",
        "1 confirmed fatality on Tonoas (IFRC #1); 4 fatalities statewide (IFRC #2); 100% power distribution damage; documented severe infrastructure damage; fatality confirmed as falling tree on Tonoas (SitRep #2); CDEOC SitRep #4-6 confirm severity -- Phase 4 (no IDA to confirm >=90% housing threshold for Phase 5)"
    ),
    "FM233": (
        4, "Phase 4 – High impact",
        "CDEOC-documented damage; housing and crop damage reported; CDEOC SitRep #4-6 confirm damage -- Phase 4 (no IDA to confirm >=90% housing threshold for Phase 5)"
    ),

    # === Phase 4 -> Phase 5 upgrade (IDA-confirmed extreme destruction) ===
    "FM210": (
        5, "Phase 5 – Extreme impact / critical conditions",
        "Lagoon municipality; near-total power blackout; 75% distribution damage; disrupted access to health/water services; IDA (21 Apr): ALL 655 houses destroyed (100% of HH), 2 dead, 1000 sick, 277 displaced, food <1 week, Weak coping -- Phase 5 confirmed: 100% housing destruction exceeds 90% IDA threshold"
    ),

    # === Phase 3 -> Phase 4 upgrades (IDA-based) ===
    "FM232": (
        4, "Phase 4 – High impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (21-22 Apr): 9 destroyed + 15 major (75% of 32 HH), 66 displaced (41% of pop), food 1 week, Strong coping -- Phase 4: 75% housing exceeds 60% IDA threshold"
    ),
    "FM234": (
        4, "Phase 4 – High impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (21 Apr): 9 destroyed + 10 major (61% of 31 HH), 51 displaced (29% of pop), food <1 week, Strong coping -- Phase 4: 61% housing exceeds 60% IDA threshold"
    ),

    # === Phase 2 -> Phase 3 upgrades (IDA-based) ===
    "FM217": (
        3, "Phase 3 – Moderate impact",
        "Outer island; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; farthest from storm track; IDA (19-21 Apr): 1 dead, 3 missing (mortality 5.9/1000 = Phase 4 threshold), no health access (village 1 of 2 submissions); 3 houses destroyed, food 2 weeks -- Phase 3: mortality rate and health access gaps drive upgrade from Phase 2"
    ),
    "FM225": (
        3, "Phase 3 – Moderate impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (19 Apr): 4 minor damage, 0 displaced, food 1 week, no safe water, Moderate coping -- Phase 3: food 1 week (Phase 4 indicator) + no safe water drive upgrade from Phase 2"
    ),

    # === Justification cleanup (phase stays same, fix misleading annotations) ===
    "FM207": (
        4, "Phase 4 – High impact",
        "CDEOC-documented damage to homes and infrastructure; confirmed in both IFRC field reports; explicit food/water shortage for sheltered people (SitRep #3); IDA (22 Apr): 150 destroyed + 120 major (73% of 530 HH), 1779 displaced (69% of pop), 127 sick, food <1 week, no health access -- Phase 4: 73% housing is above 60% but below 90% Phase 5 threshold"
    ),
    "FM208": (
        4, "Phase 4 – High impact",
        "CDEOC-documented damage to homes and infrastructure; confirmed in both IFRC field reports; water shortage explicitly reported (SitRep #3); IDA (22 Apr): 12 destroyed + 27 major (42% of 92 HH), 79 displaced (23% of pop), 1 dead, food <1 week, no health access -- Phase 4: food/health indicators drive severity despite Phase 3 housing level"
    ),
    "FM211": (
        4, "Phase 4 – High impact",
        "Lagoon municipality; near-total power blackout; 75% distribution damage; disrupted access to health/water services; IDA (20 Apr): 26 houses destroyed + 46 major damage (41% of 178 HH), 290 displaced (33% of pop), no health access, Weak coping -- Phase 4: health access gap and weak coping upgrade from Phase 3"
    ),
    "FM219": (
        2, "Phase 2 – Low impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (21 Apr): 1 house destroyed, 25 minor damage, 4 displaced (2% of pop), Moderate coping -- Phase 2: minimal structural damage"
    ),
    "FM220": (
        2, "Phase 2 – Low impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (20 Apr): no housing damage, 0 displaced, food 3 weeks, Moderate coping -- Phase 2: no structural damage"
    ),
    "FM227": (
        2, "Phase 2 – Low impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (19 Apr): 3 minor damage, 0 displaced, food 2 weeks, Moderate coping -- Phase 2: minimal damage, food situation borderline"
    ),
    "FM230": (
        2, "Phase 2 – Low impact",
        "Outer island; Pattiw group closest to storm track; no specific damage report but storm stalled near-stationary offshore (IFRC #2); likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (21 Apr): 4 minor damage, 44 displaced (4% of pop), food 2 weeks, safe water (2 weeks), Strong coping -- Phase 2: strong coping, minimal structural damage"
    ),
    "FM235": (
        4, "Phase 4 – High impact",
        "Outer island; no specific damage report; extreme remoteness; likely underreported due to communication blackout; subsistence livelihoods at risk; IDA (21 Apr): 8 destroyed + 32 major (69% of 58 HH), 126 displaced (65% of pop), 36 sick, food 2 weeks -- Phase 4: 69% housing exceeds 60% threshold"
    ),
    "FM236": (
        4, "Phase 4 – High impact",
        "CDEOC-documented significant damage to homes and infrastructure; named as Piherarh in IFRC reports; Facebook Live video shows flattened trees and roofs peeled (SitRep #2); displaced Piherarh community on Weno needs immediate shelters (SitRep #3); IDA (19 Apr): 1 destroyed + 8 major, 109 displaced (48% of pop), food <1 week, Moderate coping -- Phase 4: food <1 week and 48% displacement drive upgrade from Phase 3"
    ),
}

# New source field for municipalities getting CDEOC #4-6 added
CDEOC_456_SOURCE = "CDEOC SitRep #4 (15 Apr); CDEOC SitRep #5 (16 Apr); CDEOC SitRep #6 (16 Apr)"

# Municipalities that should get CDEOC #4-6 source addition (lagoon + documented)
CDEOC_456_PCODES = {
    "FM201", "FM204", "FM207", "FM208", "FM233",  # already in UPDATES
    "FM203", "FM205", "FM206", "FM209", "FM212", "FM213", "FM214", "FM215", "FM216",  # lagoon
    "FM231", "FM238",  # documented outer island
}


def main():
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = list(reader.fieldnames)
        rows = [dict(r) for r in reader]

    phase_changes = []
    source_updates = []

    for row in rows:
        pcode = row.get("adm2_pcode", "")

        # Apply phase/justification updates
        if pcode in UPDATES:
            new_phase, new_label, new_just = UPDATES[pcode]
            old_phase = row["severity_phase"]
            old_label = row["severity_label"]

            row["severity_phase"] = str(new_phase)
            row["severity_label"] = new_label
            row["justification"] = new_just
            row["date_assigned"] = "2026-04-24"

            if old_phase != str(new_phase):
                phase_changes.append(f"  {pcode} {row['adm2_name']}: {old_label} -> {new_label}")
            else:
                source_updates.append(f"  {pcode} {row['adm2_name']}: justification updated (phase unchanged: {new_label})")

        # Add CDEOC #4-6 to source field where relevant
        if pcode in CDEOC_456_PCODES:
            existing_src = row["source"]
            if "CDEOC SitRep #4" not in existing_src:
                row["source"] = existing_src + "; " + CDEOC_456_SOURCE

    # Write
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Updated {CSV_PATH.name}")
    print(f"\nPhase changes ({len(phase_changes)}):")
    for c in phase_changes:
        print(c)
    print(f"\nJustification updates ({len(source_updates)}):")
    for s in source_updates:
        print(s)
    print(f"\nCDEOC #4-6 source added to {len(CDEOC_456_PCODES)} municipalities")


if __name__ == "__main__":
    main()
