"""Sheet: Data Quality — automated quality flags, dedup results, and confidence.

Mirrors the Sinlaku Data Quality sheet pattern:
  1. Summary statistics (total records, flagged count, duplicate count)
  2. Flag frequency table with severity classification
  3. Flagged records detail table
  4. Deduplication results summary
  5. Confidence level summary per ward
"""

from collections import Counter

from openpyxl.utils import get_column_letter

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    RED_FILL, YEL_FILL, BLU_FILL, GRY_FILL, GRN_FILL, THIN,
    si, hdr_row, auto_w, add_table, add_logo, add_pie,
)


# Flag descriptions and severity levels adapted for Solomon Islands context
_DESCS = {
    "DUPLICATE": "Same ward+village+date appears >1 time",
    "LIKELY_DUPLICATE": "Multi-signal scoring detected probable duplicate "
                        "(GPS proximity + date + field match)",
    "NO_DATE": "Assessment date is empty",
    "LOW_SAMPLE_SIZE": "Only one assessment for this ward",
    "HIGH_POP_RATIO": "Population/HH ratio >15 (potential data error)",
    "DEAD_GT_POP": "Deaths exceed reported population",
    "DISP_GT_POP": "Displaced exceeds reported population",
    "HOUSES_GT_3xHH": "Total houses > 3× households",
    "FEMALE_GT_POP": "Female count exceeds reported population",
    "MALE_GT_POP": "Male count exceeds reported population",
    "GENDER_SUM_MISMATCH": "Female+Male != Population (diff > 2)",
    "MISSING_CORE_TOTALS": "Population or households value missing",
    "GPS_MISSING": "No GPS coordinates recorded",
    "GPS_BOGUS": "GPS coordinates outside Solomon Islands bounding box",
}

_SEVERITY_MAP = {
    "DUPLICATE": "Warning",
    "LIKELY_DUPLICATE": "Warning",
    "NO_DATE": "Error",
    "LOW_SAMPLE_SIZE": "Warning",
    "HIGH_POP_RATIO": "Warning",
    "DEAD_GT_POP": "Error",
    "DISP_GT_POP": "Warning",
    "HOUSES_GT_3xHH": "Warning",
    "FEMALE_GT_POP": "Error",
    "MALE_GT_POP": "Error",
    "GENDER_SUM_MISMATCH": "Info",
    "MISSING_CORE_TOTALS": "Warning",
    "GPS_MISSING": "Info",
    "GPS_BOGUS": "Error",
}

_SEV_FILLS = {"Error": RED_FILL, "Warning": YEL_FILL, "Info": BLU_FILL}


def write(wb, recs, sev_results, dedup_pairs):
    """Write the Data Quality sheet.

    Parameters
    ----------
    wb : Workbook
    recs : list[dict]   — all records (with flags already applied)
    sev_results : dict   — {ward: {derived, weighted, confidence, ...}}
    dedup_pairs : list   — output from detect_duplicates()
    """
    ws = wb.create_sheet("Data Quality")
    ws.sheet_properties.tabColor = "FF0000"

    logo_rows = add_logo(ws)
    ri = logo_rows + 2  # row 9

    ws.cell(ri, 1,
            "Data Quality Report — TC Maila IDA").font = TITLE_FONT
    ri += 2

    # ── 1. Summary statistics ──
    flagged = [(i + 1, r) for i, r in enumerate(recs) if r.get("flags")]
    n_dup = sum(1 for r in recs if r.get("is_duplicate"))
    pct_flagged = (f"{len(flagged)/len(recs)*100:.0f}%"
                   if recs else "0%")

    ws.cell(ri, 1,
            f"Total records: {len(recs)} | "
            f"Flagged: {len(flagged)} ({pct_flagged}) | "
            f"Likely duplicates: {n_dup}").font = SUB_FONT
    ri += 2

    # ── 2. Flag frequency table ──
    fc = Counter()
    for _, r in flagged:
        for f in r["flags"].split("; "):
            base = f.split("(")[0] if "(" in f else f
            fc[base] += 1

    ws.cell(ri, 1, "QUALITY FLAG SUMMARY").font = SUB_FONT
    ri += 1
    hdr_row(ws, ["Flag", "Count", "Severity", "Description"], ri)
    tbl_start = ri
    ri += 1
    for f, cnt in sorted(fc.items(), key=lambda x: -x[1]):
        sev = _SEVERITY_MAP.get(f, "Info")
        ws.cell(ri, 1, f).font = D_FONT
        ws.cell(ri, 1).fill = _SEV_FILLS.get(sev, GRY_FILL)
        ws.cell(ri, 2, cnt).font = D_FONT
        ws.cell(ri, 3, sev).font = D_FONT
        ws.cell(ri, 4, _DESCS.get(f, "")).font = D_FONT
        for ci in range(1, 5):
            ws.cell(ri, ci).border = THIN
        ri += 1
    if fc:
        tbl_ref = f"A{tbl_start}:D{ri - 1}"
        add_table(ws, tbl_ref, "QualityFlags")

    # ── 3. Flagged records detail ──
    ri += 2
    ws.cell(ri, 1, "FLAGGED RECORDS DETAIL").font = SUB_FONT
    ri += 1
    d_h = ["Row", "Ward", "Constituency", "Village", "Date",
           "Pop", "HH", "Dead", "Injured",
           "Dedup Score", "Flags"]
    hdr_row(ws, d_h, ri)
    det_start = ri
    ri += 1
    for rn, r in flagged:
        vals = [
            r["_row"],
            r["ward_clean"],
            r["constituency_clean"],
            r["village_clean"],
            str(r.get("date_parsed", "") or ""),
            si(r.get("total_pop")),
            si(r.get("total_hh")),
            r.get("dead_total", 0),
            r.get("injured_total", 0),
            round(r.get("dedup_score", 0), 2),
            r["flags"],
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
        # Color-code the flags cell
        flags_str = r["flags"]
        if ("DUPLICATE" in flags_str or "DEAD_GT_POP" in flags_str
                or "NO_DATE" in flags_str or "GPS_BOGUS" in flags_str):
            ws.cell(ri, len(d_h)).fill = RED_FILL
        elif "LIKELY_DUPLICATE" in flags_str:
            ws.cell(ri, len(d_h)).fill = YEL_FILL
        ri += 1
    if flagged:
        tbl_ref = f"A{det_start}:{get_column_letter(len(d_h))}{ri - 1}"
        add_table(ws, tbl_ref, "FlaggedRecords")

    # ── 4. Deduplication summary ──
    ri += 2
    ws.cell(ri, 1, "DEDUPLICATION RESULTS").font = SUB_FONT
    ri += 1
    ws.cell(ri, 1, f"Duplicate pairs detected: {len(dedup_pairs)}").font = D_FONT
    ri += 1
    ws.cell(ri, 1,
            f"Records flagged as likely duplicates: {n_dup}").font = D_FONT
    ri += 2

    if dedup_pairs:
        hdr_row(ws, ["Kept (Row)", "Dropped (Row)", "Score", "Reasons"], ri)
        dp_start = ri
        ri += 1
        for idx_kept, idx_dropped, score, reasons in dedup_pairs:
            ws.cell(ri, 1, recs[idx_kept]["_row"]).font = D_FONT
            ws.cell(ri, 2, recs[idx_dropped]["_row"]).font = D_FONT
            ws.cell(ri, 3, round(score, 2)).font = D_FONT
            ws.cell(ri, 4, "; ".join(reasons)).font = D_FONT
            for ci in range(1, 5):
                ws.cell(ri, ci).border = THIN
            ri += 1
        tbl_ref = f"A{dp_start}:D{ri - 1}"
        add_table(ws, tbl_ref, "DedupPairs")

    # ── 5. Confidence level per ward ──
    ri += 2
    ws.cell(ri, 1, "CONFIDENCE LEVELS BY WARD").font = SUB_FONT
    ri += 1
    hdr_row(ws, ["Ward", "Records", "Population", "Phase",
                  "Confidence", "Weighted Score"], ri)
    conf_start = ri
    ri += 1
    conf_fills = {"high": GRN_FILL, "indicative": YEL_FILL, "low": RED_FILL}
    for w in sorted(sev_results):
        sr = sev_results[w]
        ws.cell(ri, 1, w).font = D_FONT
        ws.cell(ri, 2, sr.get("n", "")).font = D_FONT
        ws.cell(ri, 3, sr.get("pop", "")).font = D_FONT
        ws.cell(ri, 4, sr["derived"]).font = D_BOLD
        ws.cell(ri, 5, sr["confidence"]).font = D_FONT
        ws.cell(ri, 5).fill = conf_fills.get(sr["confidence"], GRY_FILL)
        ws.cell(ri, 6, round(sr["weighted"], 2)).font = D_FONT
        for ci in range(1, 7):
            ws.cell(ri, ci).border = THIN
        ri += 1
    if sev_results:
        tbl_ref = f"A{conf_start}:F{ri - 1}"
        add_table(ws, tbl_ref, "ConfidenceLevels")

    auto_w(ws, max(len(d_h), 6))
