"""Extract authoritative IDA data from the IDA Analysis Excel workbook."""
import openpyxl

wb = openpyxl.load_workbook(
    'data/events/sinlaku-fsm/needs-assessment/IDA_Analysis_Chuuk_State_27042026-10h09CET.xlsx',
    data_only=True
)

# Housing Analysis sheet
print("=== HOUSING ANALYSIS ===")
ws = wb['Housing Analysis']
for r in range(1, ws.max_row + 1):
    row = [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
    print(row)

# Displacement sheet
print("\n=== DISPLACEMENT ===")
ws = wb['Displacement']
for r in range(1, ws.max_row + 1):
    row = [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
    print(row)

# Dashboard sheet
print("\n=== DASHBOARD ===")
ws = wb['Dashboard']
for r in range(1, ws.max_row + 1):
    row = [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
    # Skip empty rows
    if any(v is not None for v in row):
        print(row)

# Health & Wellbeing sheet
print("\n=== HEALTH & WELLBEING ===")
ws = wb['Health & Wellbeing']
for r in range(1, ws.max_row + 1):
    row = [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
    if any(v is not None for v in row):
        print(row)

# All Data sheet - just first row and totals
print("\n=== IDA ALL DATA (selected cols) ===")
ws = wb['IDA All Data - Sinlaku']
for r in range(1, ws.max_row + 1):
    # Col mapping: A=Row, C=Municipality, G=HH, H=Pop, K=Sick, L=Injured, M=Missing, N=Dead
    # O=OK, P=Minor, Q=Major, R=Destroyed, S=Disp HH
    muni = ws.cell(r, 3).value
    hh = ws.cell(r, 7).value
    pop = ws.cell(r, 8).value
    sick = ws.cell(r, 11).value
    inj = ws.cell(r, 12).value
    miss = ws.cell(r, 13).value
    dead = ws.cell(r, 14).value
    ok = ws.cell(r, 15).value
    minor = ws.cell(r, 16).value
    major = ws.cell(r, 17).value
    dest = ws.cell(r, 18).value
    disp_hh = ws.cell(r, 19).value
    if muni is not None or r == 1:
        print(f"Row {r}: {muni:<15} HH={hh} Pop={pop} OK={ok} Min={minor} Maj={major} Dest={dest} DispHH={disp_hh} Dead={dead} Sick={sick}")

# Sinlaku Detail sheet
print("\n=== SINLAKU DETAIL (selected cols) ===")
ws = wb['Sinlaku Detail']
for r in range(3, ws.max_row + 1):
    muni = ws.cell(r, 1).value
    pcode = ws.cell(r, 4).value
    phase = ws.cell(r, 5).value
    region = ws.cell(r, 6).value
    sub = ws.cell(r, 7).value
    hh = ws.cell(r, 9).value
    pop = ws.cell(r, 10).value
    sick = ws.cell(r, 11).value
    dead = ws.cell(r, 14).value
    ok = ws.cell(r, 15).value
    minor = ws.cell(r, 16).value
    major = ws.cell(r, 17).value
    dest = ws.cell(r, 18).value
    disp_hh = ws.cell(r, 19).value
    if muni is not None:
        print(f"{muni:<15} {pcode or '':7} Ph={phase} {region or '':12} {sub or '':22} HH={hh} Pop={pop} OK={ok} Min={minor} Maj={major} Dest={dest} DispHH={disp_hh} Dead={dead} Sick={sick}")
