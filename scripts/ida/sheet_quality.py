"""Sheet 5: Data Quality — automated quality flags and flagged record details."""

from collections import Counter

from openpyxl.utils import get_column_letter

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    RED_FILL, YEL_FILL, BLU_FILL, GRY_FILL, THIN, si,
    hdr_row, auto_w, add_table,
)


def write(wb, sinlaku):
    ws = wb.create_sheet("Data Quality")
    ws.sheet_properties.tabColor = "FF0000"
    ws.cell(1, 1,
            "Data Quality Report -- Sinlaku Records").font = TITLE_FONT
    flagged = [(i + 1, x) for i, x in enumerate(sinlaku) if x["flags"]]
    fc = Counter()
    for _, x in flagged:
        for f in x["flags"].split("; "):
            # Normalise parameterised flags like LIKELY_DUPLICATE(score=0.80)
            base = f.split("(")[0] if "(" in f else f
            fc[base] += 1

    ri = 3
    pct_txt = (f"{len(flagged)/len(sinlaku)*100:.0f}%"
               if sinlaku else "0%")
    ws.cell(ri, 1,
            f"Sinlaku records: {len(sinlaku)} | "
            f"Flagged: {len(flagged)} ({pct_txt})").font = SUB_FONT
    ri += 2
    descs = {
        "DUPLICATE": "Same municipality+village+date appears >1 time",
        "LIKELY_DUPLICATE": "Multi-signal scoring detected probable duplicate "
                            "(GPS proximity + date + field match)",
        "PCODE_MISMATCH": "Municipality name not in COD-AB P-code list",
        "PCODE_FUZZY": "Municipality matched via partial/fuzzy name",
        "NO_DATE": "Assessment date is empty",
        "LOW_SAMPLE_SIZE": "Only one Sinlaku assessment for municipality",
        "HIGH_POP_RATIO": "Population/HH ratio >15 (potential data error)",
        "DEAD_GT_POP": "Deaths exceed reported population",
        "DISP_GT_POP": "Displaced exceeds reported population",
        "DISP_HH_GT_HH": "Displaced households exceed total households",
        "HOUSES_GT_3xHH": "Total houses > 3x households",
        "FEMALE_GT_POP": "Female count exceeds reported population",
        "MALE_GT_POP": "Male count exceeds reported population",
        "GENDER_SUM_MISMATCH": "Female+Male != Population (diff > 2)",
        "MISSING_CORE_TOTALS": "Population or households value missing",
        "GPS_MISSING": "No GPS coordinates recorded",
        "GPS_BOGUS": "GPS coordinates outside FSM bounding box",
    }
    hdr_row(ws, ["Flag", "Count", "Severity", "Description"], ri)
    ri += 1
    severity_map = {
        "DUPLICATE": "Warning", "LIKELY_DUPLICATE": "Warning",
        "PCODE_MISMATCH": "Error",
        "PCODE_FUZZY": "Info", "NO_DATE": "Error",
        "LOW_SAMPLE_SIZE": "Warning", "HIGH_POP_RATIO": "Warning",
        "DEAD_GT_POP": "Error", "DISP_GT_POP": "Warning",
        "DISP_HH_GT_HH": "Warning", "HOUSES_GT_3xHH": "Warning",
        "FEMALE_GT_POP": "Error", "MALE_GT_POP": "Error",
        "GENDER_SUM_MISMATCH": "Info", "MISSING_CORE_TOTALS": "Warning",
        "GPS_MISSING": "Info", "GPS_BOGUS": "Error",
    }
    sev_fills = {"Error": RED_FILL, "Warning": YEL_FILL, "Info": BLU_FILL}
    for f, cnt in sorted(fc.items(), key=lambda x: -x[1]):
        sev = severity_map.get(f, "Info")
        ws.cell(ri, 1, f).font = D_FONT
        ws.cell(ri, 1).fill = sev_fills.get(sev, GRY_FILL)
        ws.cell(ri, 2, cnt).font = D_FONT
        ws.cell(ri, 3, sev).font = D_FONT
        ws.cell(ri, 4, descs.get(f, "")).font = D_FONT
        ri += 1

    ri += 2
    ws.cell(ri, 1, "FLAGGED RECORDS DETAIL").font = SUB_FONT
    ri += 1
    d_h = ["Row", "P-code", "Municipality", "Region", "Sub-group",
           "Village", "Date", "Phase",
           "Pop", "HH", "Dead", "Flags"]
    hdr_row(ws, d_h, ri)
    det_start = ri
    ri += 1
    for rn, x in flagged:
        for ci, v in enumerate([
            rn, x["pcode"], x["municipality"], x["region"],
            x.get("sub_group", ""),
            x["village"], x["date_parsed"], x["phase"],
            si(x["pop"]), si(x["hh"]), si(x["dead"]), x["flags"],
        ], 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
        if "DUPLICATE" in x["flags"] or "PCODE_MISMATCH" in x["flags"]:
            ws.cell(ri, 10).fill = RED_FILL
        else:
            ws.cell(ri, 10).fill = YEL_FILL
        ri += 1
    if flagged:
        tbl_ref = f"A{det_start}:{get_column_letter(len(d_h))}{ri - 1}"
        add_table(ws, tbl_ref, "DataQuality")
    auto_w(ws, len(d_h))
