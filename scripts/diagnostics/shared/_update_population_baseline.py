"""Update COD-AB population CSV with 2023 FSM Census baseline.

Source: 2023 FSM Population and Housing Census (stats.gov.fm)
Published: 21-Apr-2026
Reference: https://stats.gov.fm/topics/social/population-statistics/

Municipality-level data is scaled proportionally from existing distribution
to match 2023 Census state totals. The municipality-level 2023/2024 census
breakdown (shared by IOM Chuuk) will replace these estimates when available.

State totals (2023 PHC):
  FSM Total: 75,817
  Chuuk: 33,885
  Yap: 10,739
  Pohnpei: 26,102
  Kosrae: 5,092

Run:
    python scripts/_update_population_baseline.py
"""

import csv
import shutil
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
POP_PATH = BASE / "data" / "boundaries" / "fsm" / "fsm_population_adm2.csv"
BACKUP_PATH = POP_PATH.with_suffix(".csv.bak_pre2023census")

# Official 2023 Census state totals from stats.gov.fm
CENSUS_2023 = {
    "Chuuk": 33885,
    "Yap": 10739,
    "Pohnpei": 26102,
    "Kosrae": 5092,
}

# Age-sex columns to scale
AGE_COLS = [
    "T_TL", "T_00_04", "T_05_09", "T_10_14", "T_15_19", "T_20_24",
    "T_25_29", "T_30_34", "T_35_39", "T_40_44", "T_45_49", "T_50_54",
    "T_55_59", "T_60_64", "T_65_74", "T_75Plus",
    "M_TL", "M_0_4", "M_5_9", "M_10_14", "M_15_19", "M_20_24",
    "M_25_29", "M_30_34", "M_35_39", "M_40_44", "M_45_49", "M_50_54",
    "M_55_59", "M_60_64", "M_65_74", "M_75Plus",
    "F_TL", "F_0_4", "F_5_9", "F_10_14", "F_15_19", "F_20_24",
    "F_25_29", "F_30_34", "F_35_39", "F_40_44", "F_45_49", "F_50_54",
    "F_55_59", "F_60_64", "F_65_74", "F_75Plus",
]


def main():
    # Read current data
    with open(POP_PATH, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    # Calculate current state totals
    state_totals = {}
    for r in rows:
        st = r["adm1Name"]
        state_totals[st] = state_totals.get(st, 0) + int(r["T_TL"] or 0)

    # Compute scaling factors
    factors = {}
    for st, census_pop in CENSUS_2023.items():
        current = state_totals.get(st, 1)
        factors[st] = census_pop / current
    print("Scaling factors:")
    for st in sorted(factors):
        print(f"  {st}: {factors[st]:.4f} "
              f"({state_totals[st]:,} -> {CENSUS_2023[st]:,})")

    # Backup original
    shutil.copy2(POP_PATH, BACKUP_PATH)
    print(f"\nBackup: {BACKUP_PATH.name}")

    # Scale each municipality's population columns
    for r in rows:
        st = r["adm1Name"]
        factor = factors.get(st, 1.0)
        for col in AGE_COLS:
            if col in r and r[col]:
                r[col] = str(round(int(r[col]) * factor))

    # Verify state totals match census
    print("\nVerification (state totals after scaling):")
    state_new = {}
    for r in rows:
        st = r["adm1Name"]
        state_new[st] = state_new.get(st, 0) + int(r["T_TL"] or 0)
    for st in ["Chuuk", "Yap", "Pohnpei", "Kosrae"]:
        diff = abs(state_new[st] - CENSUS_2023[st])
        ok = "OK" if diff <= len([r for r in rows if r["adm1Name"] == st]) else "MISMATCH"
        print(f"  {st}: {state_new[st]:,} (target: {CENSUS_2023[st]:,}, "
              f"diff: {diff}) [{ok}]")
    total = sum(state_new.values())
    print(f"  FSM Total: {total:,} (target: 75,817)")

    # Write updated CSV
    with open(POP_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nUpdated: {POP_PATH.name}")
    print("Source: 2023 FSM Population & Housing Census (stats.gov.fm)")


if __name__ == "__main__":
    main()
