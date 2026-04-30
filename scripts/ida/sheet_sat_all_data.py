"""Sheet 15: Sat Imagery All Data — full Copernicus EMS builtup damage points."""

from openpyxl.utils import get_column_letter

from .core import (
    D_FONT, THIN, hdr_row, auto_w, add_table,
)


def write(wb, sat_rows):
    """Write the satellite imagery all-data sheet.

    Parameters
    ----------
    wb : Workbook
    sat_rows : list of dicts from spatial_join_adm2(load_builtup_csv())
    """
    ws = wb.create_sheet("Sat Imagery All Data")
    ws.sheet_properties.tabColor = "ED7D31"

    headers = [
        "Row", "Municipality (ADM2)", "P-code (ADM2)",
        "Object Type", "Object Category", "Damage Grade",
        "Detection Method", "Latitude", "Longitude",
        "ADM1 Name", "ADM1 P-code",
    ]
    hdr_row(ws, headers)

    for idx, rec in enumerate(sat_rows, 1):
        rn = idx + 1
        vals = [
            idx,
            rec.get("ADM2_NAME", ""),
            rec.get("ADM2_PCODE", ""),
            rec.get("object_type", ""),
            rec.get("object_category", ""),
            rec.get("damage_grade", ""),
            rec.get("detection_method", ""),
            rec.get("latitude", ""),
            rec.get("longitude", ""),
            rec.get("ADM1NAME", ""),
            rec.get("ADM1_PCODE", ""),
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=rn, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN

    ws.freeze_panes = "A2"
    if sat_rows:
        tbl_ref = f"A1:{get_column_letter(len(headers))}{len(sat_rows) + 1}"
        add_table(ws, tbl_ref, "SatImageryData")
    auto_w(ws, len(headers))
