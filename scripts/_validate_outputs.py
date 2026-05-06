"""Cross-output validation: verify affected pop + region/name consistency
across Severity CSV, GIS Export, and IDA Analysis Excel."""
import csv
import glob
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
EVENT_DIR = ROOT / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
SEV_DIR = ROOT / "data" / "events" / "sinlaku-fsm" / "severity"

# Find latest files
sev_csv = SEV_DIR / "chuuk_severity.csv"
gis_xlsx = sorted(EVENT_DIR.glob("IDA_GIS_Export_*.xlsx"))[-1]
ida_xlsx = sorted(EVENT_DIR.glob("IDA_Analysis_Sinlaku_*.xlsx"))[-1]

print(f"Severity CSV: {sev_csv.name}")
print(f"GIS Export:   {gis_xlsx.name}")
print(f"IDA Analysis: {ida_xlsx.name}")
print()

# ── 1. Load severity CSV ──
sev_data = {}
with open(sev_csv, encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        pcode = row["adm2_pcode"]
        sev_data[pcode] = {
            "name": row["adm2_name"],
            "region": row["region"],
            "sub_group": row["sub_group"],
            "phase": int(row["severity_phase"]),
            "affected_pop": int(row.get("affected_pop_central", 0) or 0),
        }

print(f"Severity CSV: {len(sev_data)} municipalities")

# ── 2. Load GIS Export ──
wb_gis = load_workbook(gis_xlsx, read_only=True)
ws_gis = wb_gis.active
gis_headers = [c.value for c in next(ws_gis.iter_rows(min_row=1, max_row=1))]
gis_data = {}
for row in ws_gis.iter_rows(min_row=2, values_only=True):
    rd = dict(zip(gis_headers, row))
    pcode = rd.get("adm2_pcode")
    if pcode and pcode.startswith("FM"):
        # GIS may have multiple rows per pcode (one per IDA record)
        # Only keep first occurrence or sum
        if pcode not in gis_data:
            gis_data[pcode] = {
                "name": rd.get("adm2_name"),
                "region": rd.get("region"),
                "affected_pop": int(rd.get("affected_pop_central") or 0),
            }
wb_gis.close()
print(f"GIS Export:   {len(gis_data)} municipalities")

# ── 3. Load Affected Population sheet from IDA ──
wb_ida = load_workbook(ida_xlsx, read_only=True)
ws_aff = wb_ida["Affected Population"]
# Table headers are in row 5
aff_headers = [c.value for c in list(ws_aff.iter_rows(min_row=5, max_row=5))[0]]
aff_data = {}
for row in ws_aff.iter_rows(min_row=6, values_only=True):
    rd = dict(zip(aff_headers, row))
    pcode = rd.get("P-code")
    if pcode and pcode.startswith("FM"):
        aff_data[pcode] = {
            "name": rd.get("Municipality"),
            "affected_pop": int(rd.get("Affected Population (Central)") or 0),
        }
wb_ida.close()
print(f"IDA AffPop:   {len(aff_data)} municipalities")

# ── 4. Cross-validation ──
errors = []

# Check all 42 present
if len(sev_data) != 42:
    errors.append(f"Severity CSV has {len(sev_data)} munis, expected 42")
if len(gis_data) < 42:
    errors.append(f"GIS Export has {len(gis_data)} munis, expected >= 42")
if len(aff_data) != 42:
    errors.append(f"IDA AffPop has {len(aff_data)} munis, expected 42")

# Cross-check affected pop values
for pcode in sorted(sev_data.keys()):
    sev_aff = sev_data[pcode]["affected_pop"]
    name = sev_data[pcode]["name"]
    
    # vs GIS
    if pcode in gis_data:
        gis_aff = gis_data[pcode]["affected_pop"]
        if sev_aff != gis_aff:
            errors.append(f"{name} ({pcode}): Severity={sev_aff} vs GIS={gis_aff}")
    else:
        errors.append(f"{name} ({pcode}): MISSING from GIS Export")
    
    # vs IDA sheet
    if pcode in aff_data:
        ida_aff = aff_data[pcode]["affected_pop"]
        if sev_aff != ida_aff:
            errors.append(f"{name} ({pcode}): Severity={sev_aff} vs IDA={ida_aff}")
    else:
        errors.append(f"{name} ({pcode}): MISSING from Affected Population sheet")

# Check regions consistent between severity CSV and GIS
for pcode in sorted(sev_data.keys()):
    if pcode in gis_data:
        sev_reg = sev_data[pcode]["region"]
        gis_reg = gis_data[pcode]["region"]
        if sev_reg != gis_reg:
            errors.append(f"{sev_data[pcode]['name']} ({pcode}): region mismatch: Severity='{sev_reg}' vs GIS='{gis_reg}'")

# Check Onei name
onei_pcodes = [p for p, d in sev_data.items() if "onei" in d["name"].lower() or "onie" in d["name"].lower()]
for p in onei_pcodes:
    if sev_data[p]["name"] != "Onei":
        errors.append(f"Name error: {p} = '{sev_data[p]['name']}' (expected 'Onei')")

# Check Yap municipalities
yap_pcodes = ["FM119", "FM120"]
for p in yap_pcodes:
    if p not in sev_data:
        errors.append(f"Yap {p}: MISSING from severity CSV")
    else:
        if "Yap" not in sev_data[p]["region"]:
            errors.append(f"Yap {p}: region='{sev_data[p]['region']}' (expected 'Yap - Lamotrek/Satawal')")

# Report
print(f"\n{'='*60}")
if errors:
    print(f"FAILED: {len(errors)} errors found:")
    for e in errors:
        print(f"  ✗ {e}")
    sys.exit(1)
else:
    print("ALL CHECKS PASSED")
    print(f"  ✓ 42 municipalities in all 3 outputs")
    print(f"  ✓ Affected pop values consistent (Severity CSV = GIS = IDA)")
    print(f"  ✓ Regions consistent between outputs")
    print(f"  ✓ 'Onei' name correct")
    print(f"  ✓ Yap municipalities present with correct region")
    total = sum(d["affected_pop"] for d in sev_data.values())
    print(f"  ✓ Total affected population: {total:,}")
