"""Restore both population columns: keep 2024 estimates AND add 2023 Census.

The previous update replaced population_2024_est with 2023 Census values.
This script:
1. Restores population_2024_est from backup (original COD-PS x 1.009 values)
2. Adds population_2023_census column with the census-scaled values
3. Updates population_source to cite both

Applies to:
  - data/boundaries/fsm/fsm_population_adm2.csv (adds T_TL_2023 column)
  - data/events/sinlaku-fsm/severity/chuuk_severity.csv (adds population_2023_census)
"""

import csv
import shutil
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

# ── 2023 Census official state totals ──
CENSUS_2023 = {"Chuuk": 33885, "Yap": 10739, "Pohnpei": 26102, "Kosrae": 5092}

# ── Age-sex columns in COD-AB ──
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


def fix_codab():
    """Restore COD-AB: keep original 2024 est in main columns, add T_TL_2023."""
    pop_path = BASE / "data" / "boundaries" / "fsm" / "fsm_population_adm2.csv"
    bak_path = pop_path.with_suffix(".csv.bak_pre2023census")

    # Read backup (original 2024-est values)
    with open(bak_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        bak_fields = reader.fieldnames
        bak_rows = list(reader)

    # Build lookup of original values by pcode
    orig = {}
    for r in bak_rows:
        orig[r["adm2_Pcode"]] = {col: r[col] for col in AGE_COLS if col in r}

    # Read current file (has 2023-scaled values in the main columns)
    with open(pop_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cur_fields = list(reader.fieldnames)
        cur_rows = list(reader)

    # Current T_TL values are the 2023 census-scaled — save them
    census_lookup = {}
    for r in cur_rows:
        census_lookup[r["adm2_Pcode"]] = r["T_TL"]

    # Restore original 2024 est values
    for r in cur_rows:
        pc = r["adm2_Pcode"]
        if pc in orig:
            for col in AGE_COLS:
                if col in orig[pc]:
                    r[col] = orig[pc][col]

    # Add T_TL_2023 column after T_TL
    if "T_TL_2023" not in cur_fields:
        idx = cur_fields.index("T_TL") + 1
        cur_fields.insert(idx, "T_TL_2023")

    for r in cur_rows:
        r["T_TL_2023"] = census_lookup.get(r["adm2_Pcode"], "")

    # Write
    with open(pop_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cur_fields)
        writer.writeheader()
        writer.writerows(cur_rows)

    # Verify
    state_2024 = {}
    state_2023 = {}
    for r in cur_rows:
        st = r["adm1Name"]
        state_2024[st] = state_2024.get(st, 0) + int(r["T_TL"] or 0)
        state_2023[st] = state_2023.get(st, 0) + int(r["T_TL_2023"] or 0)

    print("COD-AB fsm_population_adm2.csv:")
    print(f"  {'State':<10} {'2024 est':>10} {'2023 Census':>12}")
    for st in ["Chuuk", "Yap", "Pohnpei", "Kosrae"]:
        print(f"  {st:<10} {state_2024[st]:>10,} {state_2023[st]:>12,}")
    print(f"  {'TOTAL':<10} {sum(state_2024.values()):>10,} "
          f"{sum(state_2023.values()):>12,}")


def fix_severity():
    """Add population_2023_census column and restore population_2024_est."""
    sev_path = BASE / "data" / "events" / "sinlaku-fsm" / "severity" / "chuuk_severity.csv"

    # Read current (has 2023 census values in population_2024_est)
    with open(sev_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)

    # Save current values (2023 census-scaled) before restoring
    census_vals = {r["adm2_pcode"]: r["population_2024_est"] for r in rows}

    # Load original 2024 estimates from COD-AB backup
    bak_path = BASE / "data" / "boundaries" / "fsm" / "fsm_population_adm2.csv.bak_pre2023census"
    with open(bak_path, "r", encoding="utf-8-sig") as f:
        bak_reader = csv.DictReader(f)
        bak_rows = list(bak_reader)
    # COD-AB only covers Chuuk municipalities matching the severity CSV
    orig_pop = {}
    for r in bak_rows:
        if r["adm1Name"] == "Chuuk":
            orig_pop[r["adm2_Pcode"]] = r["T_TL"]

    # Add population_2023_census column after population_2024_est
    if "population_2023_census" not in fields:
        idx = fields.index("population_2024_est") + 1
        fields.insert(idx, "population_2023_census")

    for r in rows:
        pc = r["adm2_pcode"]
        # Restore original 2024 estimate
        if pc in orig_pop:
            r["population_2024_est"] = orig_pop[pc]
        # Add 2023 census column
        r["population_2023_census"] = census_vals.get(pc, "")
        # Update source
        r["population_source"] = (
            "2024 est: COD-PS FSM (HDX) 2010 Census x 1.009; "
            "2023 Census: stats.gov.fm"
        )

    # Write
    with open(sev_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    total_2024 = sum(int(r["population_2024_est"]) for r in rows)
    total_2023 = sum(int(r["population_2023_census"]) for r in rows)
    print(f"\nSeverity CSV (Chuuk, 40 munis):")
    print(f"  population_2024_est total:    {total_2024:,}")
    print(f"  population_2023_census total: {total_2023:,}")
    print(f"  Source: {rows[0]['population_source']}")


if __name__ == "__main__":
    fix_codab()
    fix_severity()
    print("\nDone — both columns now present in both files.")
