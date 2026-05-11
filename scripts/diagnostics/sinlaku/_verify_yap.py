"""Quick verification of Yap in all outputs."""
import pandas as pd
import openpyxl

# 1. Severity CSV
print("=== SEVERITY CSV ===")
sev = pd.read_csv("data/events/sinlaku-fsm/severity/severity_Sinlaku_29042026-17h48CEST.csv", encoding="utf-8-sig")
print(f"Total: {len(sev)} rows")
print(sev["adm1_name"].value_counts().to_dict())
yap = sev[sev["adm1_name"] == "Yap"]
print(f"Yap entries:\n{yap[['adm2_name','severity_phase','source_type']].to_string()}")

# 2. GIS Export
print("\n=== GIS EXPORT ===")
wb = openpyxl.load_workbook("data/events/sinlaku-fsm/needs-assessment/IDA_GIS_Export_29042026-17h48CEST.xlsx")
ws = wb.active
headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
print(f"Total rows: {ws.max_row - 1}, Headers: {headers[:8]}")
adm1_col = headers.index("adm1_name") + 1 if "adm1_name" in headers else None
adm2_col = headers.index("adm2_name") + 1 if "adm2_name" in headers else None
if adm1_col:
    yap_gis = [(ws.cell(r, adm2_col).value, ws.cell(r, adm1_col).value)
               for r in range(2, ws.max_row + 1) if ws.cell(r, adm1_col).value == "Yap"]
    print(f"Yap in GIS: {yap_gis}")
else:
    print("No adm1_name column found")

# 3. Analysis Excel - Coverage sheet
print("\n=== ANALYSIS EXCEL - COVERAGE ===")
wb2 = openpyxl.load_workbook("data/events/sinlaku-fsm/needs-assessment/IDA_Analysis_Sinlaku_29042026-17h48CEST.xlsx")
if "Coverage" in wb2.sheetnames:
    ws2 = wb2["Coverage"]
    # Find Yap entries in the coverage sheet
    yap_cov = []
    for r in range(1, ws2.max_row + 1):
        for c in range(1, min(ws2.max_column + 1, 5)):
            v = ws2.cell(r, c).value
            if v and "Lamotrek" in str(v):
                yap_cov.append(("Lamotrek", r))
            if v and "Satawal" in str(v):
                yap_cov.append(("Satawal", r))
    print(f"Yap municipalities in Coverage: {yap_cov}")
    print(f"Total coverage rows: {ws2.max_row}")

# 4. Severity Derivation sheet
print("\n=== SEVERITY DERIVATION SHEET ===")
if "Severity Derivation" in wb2.sheetnames:
    ws3 = wb2["Severity Derivation"]
    yap_sev = []
    for r in range(1, ws3.max_row + 1):
        for c in range(1, min(ws3.max_column + 1, 5)):
            v = ws3.cell(r, c).value
            if v and ("Lamotrek" in str(v) or "Satawal" in str(v)):
                yap_sev.append((ws3.cell(r, 1).value, ws3.cell(r, 2).value, r))
                break
    print(f"Yap in Severity sheet: {yap_sev}")

# 5. Source severity CSV
print("\n=== SOURCE SEVERITY CSV (chuuk_severity.csv) ===")
src = pd.read_csv("data/events/sinlaku-fsm/severity/chuuk_severity.csv", encoding="utf-8-sig")
print(f"Total: {len(src)} rows")
print(src["adm1_name"].value_counts().to_dict())
yap_src = src[src["adm1_name"] == "Yap"]
print(f"Yap: {yap_src['adm2_name'].tolist()}")
