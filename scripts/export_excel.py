"""Clean CSVs and export Excel files with metadata sheets.

Outputs:
  - data/severity/chuuk_severity.csv   (cleaned, no comment headers, ASCII-safe)
  - data/severity/chuuk_severity.xlsx  (Metadata + Severity Data sheets)
  - data/severity/sinlaku_track.csv    (cleaned, no comment headers, ASCII-safe)
  - data/severity/sinlaku_track.xlsx   (Metadata + Track Data sheets)
"""

import csv
from datetime import datetime, timezone, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent.parent / "data" / "events" / "sinlaku-fsm"
# Fallback to old path if new structure doesn't exist yet
if not BASE.exists():
    BASE = Path(__file__).resolve().parent.parent / "data" / "severity"

_CEST = timezone(timedelta(hours=2))
_TS = datetime.now(_CEST).strftime("%d%m%Y-%Hh%MCEST")

# ── Special character sanitization ──

def sanitize(text):
    """Replace non-ASCII punctuation with safe ASCII equivalents."""
    if not isinstance(text, str):
        return text
    replacements = {
        "\u2013": "-",     # en-dash
        "\u2014": "--",    # em-dash
        "\u2018": "'",     # left single curly quote
        "\u2019": "'",     # right single curly quote
        "\u201c": '"',     # left double curly quote
        "\u201d": '"',     # right double curly quote
        "\u00a0": " ",     # non-breaking space
        "\u2026": "...",   # horizontal ellipsis
        "\u00d7": "x",     # multiplication sign
        "\u00b0": "deg",   # degree sign (if any)
        "\u2265": ">=",    # greater-than-or-equal
        "\u2264": "<=",    # less-than-or-equal
        "\u2248": "~",     # approximately equal
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


# ── CSV I/O ──

def read_csv_skip_comments(filepath):
    """Read CSV, separating # comment lines from data rows."""
    comments = []
    data_lines = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                comments.append(line.rstrip())
            else:
                data_lines.append(line)
    reader = csv.DictReader(data_lines)
    headers = list(reader.fieldnames)
    rows = [dict(r) for r in reader]
    return headers, rows, comments


def write_clean_csv(filepath, headers, rows):
    """Write clean CSV: no comment lines, ASCII-safe values."""
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for row in rows:
            clean = {k: sanitize(v) for k, v in row.items()}
            writer.writerow(clean)


def parse_metadata(comments):
    """Parse # comment lines into display strings."""
    meta = []
    for line in comments:
        clean = line.lstrip("#").strip()
        if clean:
            meta.append(sanitize(clean))
    return meta


# ── Excel styling ──

HEADER_FONT = Font(name="Calibri", bold=True, size=11, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
TITLE_FONT = Font(name="Calibri", bold=True, size=14, color="2F5496")
META_FONT = Font(name="Calibri", size=11)
DATA_FONT = Font(name="Calibri", size=10)
THIN_BORDER = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)

PHASE_FILLS = {
    "5": PatternFill(start_color="E65100", end_color="E65100", fill_type="solid"),
    "4": PatternFill(start_color="FF8A65", end_color="FF8A65", fill_type="solid"),
    "3": PatternFill(start_color="FFB74D", end_color="FFB74D", fill_type="solid"),
}
PHASE_FONTS = {
    "5": Font(name="Calibri", size=10, bold=True, color="FFFFFF"),
    "4": Font(name="Calibri", size=10, bold=True, color="000000"),
    "3": Font(name="Calibri", size=10, bold=True, color="000000"),
}

SS_FILLS = {
    "TD": PatternFill(start_color="5B9BD5", end_color="5B9BD5", fill_type="solid"),
    "TS": PatternFill(start_color="00B050", end_color="00B050", fill_type="solid"),
    "C1": PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid"),
    "C2": PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid"),
    "C3": PatternFill(start_color="FF6600", end_color="FF6600", fill_type="solid"),
    "C4": PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid"),
    "C5": PatternFill(start_color="CC00CC", end_color="CC00CC", fill_type="solid"),
    "EX": PatternFill(start_color="808080", end_color="808080", fill_type="solid"),
}
SS_FONTS = {
    "TD": Font(name="Calibri", size=10, color="FFFFFF"),
    "TS": Font(name="Calibri", size=10, color="FFFFFF"),
    "C1": Font(name="Calibri", size=10, color="000000"),
    "C2": Font(name="Calibri", size=10, color="000000"),
    "C3": Font(name="Calibri", size=10, color="FFFFFF"),
    "C4": Font(name="Calibri", size=10, color="FFFFFF"),
    "C5": Font(name="Calibri", size=10, color="FFFFFF"),
    "EX": Font(name="Calibri", size=10, color="FFFFFF"),
}


# ── Excel sheet builders ──

def create_metadata_sheet(wb, meta_lines, title):
    ws = wb.create_sheet("Metadata", 0)
    ws.column_dimensions["A"].width = 100
    ws.cell(row=1, column=1, value=title).font = TITLE_FONT
    for i, line in enumerate(meta_lines, start=3):
        cell = ws.cell(row=i, column=1, value=line)
        cell.font = META_FONT
        cell.alignment = Alignment(wrap_text=True)
    return ws


def create_data_sheet(wb, headers, rows, sheet_name="Data"):
    ws = wb.create_sheet(sheet_name)
    # Header row
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=sanitize(h))
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.border = THIN_BORDER
    # Data rows
    for row_idx, row in enumerate(rows, 2):
        for col_idx, h in enumerate(headers, 1):
            val = sanitize(row.get(h, ""))
            # Numeric conversion
            try:
                if "." in val:
                    val = float(val)
                else:
                    val = int(val)
            except (ValueError, TypeError):
                pass
            # Boolean conversion
            if isinstance(val, str) and val.lower() in ("true", "false"):
                val = val.lower() == "true"
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = DATA_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    # Auto-width
    for col_idx, h in enumerate(headers, 1):
        max_len = len(h)
        for row_idx in range(2, min(len(rows) + 2, 12)):  # sample first 10
            cell_val = str(ws.cell(row=row_idx, column=col_idx).value or "")
            max_len = max(max_len, min(len(cell_val), 50))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 3, 55)
    # Freeze top row + auto-filter
    ws.freeze_panes = "A2"
    last_col = get_column_letter(len(headers))
    ws.auto_filter.ref = f"A1:{last_col}{len(rows) + 1}"
    return ws


# ═══════════════════════════════════════
#  SEVERITY
# ═══════════════════════════════════════

def export_severity():
    sev_path = BASE / "severity" / "chuuk_severity.csv"
    if not sev_path.exists():
        sev_path = BASE / "chuuk_severity.csv"
    headers, rows, comments = read_csv_skip_comments(sev_path)

    # Clean CSV (no comments, ASCII-safe)
    write_clean_csv(sev_path, headers, rows)
    print(f"Cleaned severity CSV: {len(rows)} rows, {len(headers)} cols")

    # Hardcoded metadata (comment headers were removed from CSV)
    sev_meta = parse_metadata(comments) or [
        "Chuuk State (FSM) - Intersectoral Severity Analysis by Municipality",
        "Event: Typhoon Sinlaku (04W) | GLIDE: TC-2026-000050-FSM",
        "Analysis date: 2026-04-22 | Severity framework: JIAF Intersectoral Severity (Phases 1-5)",
        "Population: COD-PS FSM (HDX) 2010 Census x 1.009 (2024 est); 2023 Census (stats.gov.fm) included for comparison",
        "  2023 Census totals: FSM 75,817 | Chuuk 33,885 | Yap 10,739 | Pohnpei 26,102 | Kosrae 5,092",
        "Boundaries: OCHA COD-AB FSM ADM2 (HDX, accessed Apr 2026)",
        "Affected: ~34,000 people | Fatalities: 4 confirmed | Displaced: ~100 in shelters",
        "Distribution: 9 x Phase 5 | 12 x Phase 4 | 19 x Phase 3 | 40 municipalities total",
        "Key sources:",
        "  CDEOC SitRep No. 2 (9-10 Apr 2026)",
        "  CDEOC SitRep No. 3 (12 Apr 2026)",
        "  CDEOC SitRep No. 4 (15 Apr 2026)",
        "  IFRC Field Report #1 via ReliefWeb (16 Apr 2026)",
        "  IFRC Field Report #2 via ReliefWeb (19 Apr 2026)",
        "  ABC Pacific Beat interview (16 Apr 2026)",
        "  Sinlaku Situation Analysis VF (21 Apr 2026)",
        "  Wikipedia: Typhoon Sinlaku (2026)",
    ]

    # Excel
    wb = Workbook()
    wb.remove(wb.active)
    create_metadata_sheet(wb, sev_meta,
                          "Chuuk Severity Analysis - Metadata")
    ws = create_data_sheet(wb, headers, rows, "Severity Data")

    # Color-code severity phase + label columns
    phase_col = headers.index("severity_phase") + 1
    label_col = headers.index("severity_label") + 1
    for row_idx, row in enumerate(rows, 2):
        phase = str(row.get("severity_phase", ""))
        if phase in PHASE_FILLS:
            for c in (phase_col, label_col):
                ws.cell(row=row_idx, column=c).fill = PHASE_FILLS[phase]
                ws.cell(row=row_idx, column=c).font = PHASE_FONTS[phase]

    out = BASE / "severity" / f"severity_Chuuk_State_{_TS}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Created: {out}")


# ═══════════════════════════════════════
#  TRACK
# ═══════════════════════════════════════

def export_track():
    trk_path = BASE / "track" / "sinlaku_track.csv"
    if not trk_path.exists():
        trk_path = BASE / "sinlaku_track.csv"
    headers, rows, comments = read_csv_skip_comments(trk_path)

    # Clean CSV
    write_clean_csv(trk_path, headers, rows)
    print(f"Cleaned track CSV: {len(rows)} rows, {len(headers)} cols")

    # Hardcoded metadata (comment headers were removed from CSV)
    trk_meta = parse_metadata(comments) or [
        "Typhoon Sinlaku (04W) - JTWC Best Track (GDACS)",
        "Basin: Western Pacific (WP) | Season: 2026",
        "GDACS Event ID: 1001270 | Episode: 16 | Source: JTWC",
        "Peak: Cat 5 Super Typhoon - 155 kt / 287 km/h (12 Apr 2026 18Z at 11.6N, 149.5E)",
        "Landfall: Tinian/Saipan - Cat 4 ~125 kt (14 Apr 2026 06-18Z)",
        "GLIDE: TC-2026-000050-FSM",
        "Wind: 1-minute sustained (JTWC convention); speeds in km/h from GDACS",
        "Coordinates: WGS84 (EPSG:4326)",
        "Primary source: GDACS GeoJSON track + JTWC all_inpData.txt",
        "  URL: https://www.gdacs.org/Cyclones/report.aspx?eventid=1001270&episodeid=16",
        "  Track: https://www.gdacs.org/contentdata/resources/TC/1001270/geojson_1001270_16.geojson",
        "  Raw: https://www.gdacs.org/contentdata/resources/TC/1001270/JTWC/16/all_inpData.txt",
        "Secondary: ReliefWeb ECHO Daily Flash reports (10-19 Apr 2026)",
        "  FSM CDEOC Situation Reports No. 2-4; IFRC Field Reports #1-#2",
        "Prepared: 2026-04-22 | Data verified against GDACS/JTWC authoritative source",
    ]

    # Excel
    wb = Workbook()
    wb.remove(wb.active)
    create_metadata_sheet(wb, trk_meta,
                          "Sinlaku Storm Track - Metadata")
    ws = create_data_sheet(wb, headers, rows, "Track Data")

    # Color-code category column
    cat_col = headers.index("category") + 1
    for row_idx, row in enumerate(rows, 2):
        cat = row.get("category", "")
        if cat in SS_FILLS:
            ws.cell(row=row_idx, column=cat_col).fill = SS_FILLS[cat]
            ws.cell(row=row_idx, column=cat_col).font = SS_FONTS[cat]

    # Bold peak row, bold+italic landfall row
    for row_idx, row in enumerate(rows, 2):
        is_peak = str(row.get("is_peak", "")).lower() == "true"
        is_landfall = str(row.get("is_landfall", "")).lower() == "true"
        if is_peak or is_landfall:
            for col_idx in range(1, len(headers) + 1):
                ws.cell(row=row_idx, column=col_idx).font = Font(
                    name="Calibri", size=10, bold=True,
                    italic=is_landfall,
                )

    out = BASE / "track" / f"sinlaku_track_Chuuk_State_{_TS}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Created: {out}")


if __name__ == "__main__":
    import sys

    targets = sys.argv[1:] if len(sys.argv) > 1 else ["severity", "track"]

    for t in targets:
        try:
            if t == "severity":
                export_severity()
            elif t == "track":
                export_track()
        except PermissionError as e:
            print(f"SKIPPED {t}: {e}")

    print("Done.")
