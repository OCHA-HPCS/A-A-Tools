"""Add source_type column to chuuk_severity.csv.

Priority:
  1. IDA  – municipality has IDA submission in latest KoboToolbox export
  2. Sat Imagery/Copernicus – main lagoon island covered by Copernicus EMS, no IDA
  3. SDR  – everything else (outer islands without IDA or Copernicus)
"""

import csv
import glob
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SEVERITY_CSV = ROOT / "data/events/sinlaku-fsm/severity/chuuk_severity.csv"
IDA_DIR = ROOT / "data/events/sinlaku-fsm/needs-assessment"

# Mapping from IDA municipality names to severity CSV adm2_name
# Mapping from IDA municipality names to severity CSV adm2_name
IDA_NAME_MAP = {
    "PiisPenau": "Piis-Penau",
    "PiisEmwar": "Piis-Emwar",
    "Onei": "Wonei",
}


def load_ida_municipalities() -> set:
    """Return set of Chuuk municipality names that have IDA submissions."""
    # Find latest IDA export by filename sort
    csvs = sorted(IDA_DIR.glob("Initial_Damage_Assessment_IDA_*.csv"))
    if not csvs:
        print("WARNING: No IDA export CSVs found")
        return set()
    latest = csvs[-1]
    print(f"Using IDA export: {latest.name}")

    munis = set()
    with open(latest, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            if row.get("General/gl2/State:") == "Chuuk":
                name = row.get("General/gl2/Municipality/Island:", "")
                # Normalise to severity CSV name
                name = IDA_NAME_MAP.get(name, name)
                if name:
                    munis.add(name)
    return munis


def classify_source_type(row: dict, ida_munis: set) -> str:
    adm2 = row.get("adm2_name", "")
    main_outer = row.get("main_outer", "")

    # Priority 1: IDA data available for this municipality
    if adm2 in ida_munis:
        return "IDA"

    # Priority 2: Copernicus satellite imagery covers Main lagoon islands
    if main_outer == "Main":
        return "Sat Imagery/Copernicus"

    # Priority 3: SDR (SitReps, IFRC reports, etc.)
    return "SDR"


def main():
    ida_munis = load_ida_municipalities()
    print(f"Chuuk municipalities with IDA: {len(ida_munis)}")

    rows = []
    with open(SEVERITY_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        # Remove any existing source_type columns from previous runs
        fieldnames = [f for f in fieldnames if f != "source_type"]
        for row in reader:
            row["source_type"] = classify_source_type(row, ida_munis)
            rows.append(row)

    # Insert single source_type after 'source', before 'justification'
    insert_idx = fieldnames.index("justification")
    fieldnames.insert(insert_idx, "source_type")

    with open(SEVERITY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Print summary
    counts = {}
    for row in rows:
        st = row["source_type"]
        counts[st] = counts.get(st, 0) + 1
    print(f"Updated {len(rows)} rows in {SEVERITY_CSV.name}")
    for st, n in sorted(counts.items()):
        print(f"  {st}: {n}")


if __name__ == "__main__":
    main()
