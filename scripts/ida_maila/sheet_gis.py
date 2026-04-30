"""GIS Export — standalone PowerBI-ready Excel file for TC Maila.

Produces: data/events/maila-slb/need-assessment/IDA_GIS_Export.xlsx

- Single sheet 'GIS_Export' with an Excel Table
- One row per village/community assessment
- GPS coordinates for mapping
- All key indicators for PowerBI / ArcGIS / QGIS
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from .core import (
    D_FONT, THIN, si, sf, OUT_PATH,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES,
    hdr_row, auto_w, add_table,
)

HEADERS = [
    "adm0_name",
    "adm0_pcode",
    "adm1_name",
    "adm1_pcode",
    "constituency",
    "ward",
    "village",
    "assessment_type",
    "assessment_date",
    "total_population",
    "total_households",
    "total_houses",
    "injured_female",
    "injured_male",
    "injured_total",
    "missing_female",
    "missing_male",
    "missing_total",
    "deceased_female",
    "deceased_male",
    "deceased_total",
    "houses_minor",
    "houses_moderate",
    "houses_significant",
    "houses_destroyed",
    "houses_total_damaged",
    "pct_houses_damaged",
    "kitchen_partial",
    "kitchen_destroyed",
    "evac_centre",
    "school_functioning",
    "health_functioning",
    "road_condition",
    "church_condition",
    "wharf_condition",
    "water_infra_condition",
    "bridge_condition",
    "food_garden_damage",
    "livestock_affected",
    "cash_crops_affected",
    "fisheries_affected",
    "svc_health",
    "svc_education",
    "svc_water",
    "svc_food",
    "svc_market",
    "svc_cooking",
    "svc_transport",
    "svc_fuel",
    "svc_comms",
    "svc_sanitation",
    "latitude",
    "longitude",
    # Pipeline metadata
    "data_downloaded",
    "analysis_date",
]


def write(recs, out_path=None):
    """Write a standalone GIS Export Excel file.

    Returns the path to the file written.
    """
    if out_path is None:
        from .core import GIS_PATH
        out_path = GIS_PATH

    wb = Workbook()
    ws = wb.active
    ws.title = "GIS_Export"
    ws.sheet_properties.tabColor = "00B050"
    hdr_row(ws, HEADERS)

    # Pipeline metadata timestamps
    from .core import download_ts_label, _NOW_CEST
    _download_ts = download_ts_label()
    _analysis_ts = _NOW_CEST.strftime("%Y-%m-%d %H:%M")

    row_idx = 2
    for rec in sorted(recs, key=lambda x: (
            x["ward_clean"], x["village_clean"])):
        total_houses = si(rec.get("total_houses")) or 0
        h_damaged = rec["h_total_damaged"]
        pct = round(h_damaged / total_houses * 100, 1) if total_houses else ""

        vals = [
            rec.get("adm0_name", ADM0_NAME),
            rec.get("adm0_pcode", ADM0_PCODE),
            rec.get("adm1_name", ""),
            rec.get("adm1_pcode", ""),
            rec["constituency_clean"],
            rec["ward_clean"],
            rec["village_clean"],
            rec.get("assess_type") or "",
            rec.get("date_parsed"),
            si(rec.get("total_pop")),
            si(rec.get("total_hh")),
            si(rec.get("total_houses")),
            si(rec.get("injured_f")),
            si(rec.get("injured_m")),
            rec["injured_total"],
            si(rec.get("missing_f")),
            si(rec.get("missing_m")),
            rec["missing_total"],
            si(rec.get("dead_f")),
            si(rec.get("dead_m")),
            rec["dead_total"],
            rec["h_minor"],
            rec["h_moderate"],
            rec["h_significant"],
            rec["h_destroyed"],
            h_damaged,
            pct,
            si(rec.get("kitchen_partial")),
            si(rec.get("kitchen_destroyed")),
            rec.get("evac_centre_exists") or "",
            rec.get("school_functioning") or "",
            rec.get("health_functioning") or "",
            rec.get("road_condition") or "",
            rec.get("church_condition") or "",
            rec.get("wharf_condition") or "",
            rec.get("water_infra_condition") or "",
            rec.get("bridge_condition") or "",
            rec.get("food_garden_damage") or "",
            rec.get("livestock_affected") or "",
            rec.get("cash_crops_affected") or "",
            rec.get("fisheries_affected") or "",
            rec.get("svc_health") or "",
            rec.get("svc_education") or "",
            rec.get("svc_water") or "",
            rec.get("svc_food") or "",
            rec.get("svc_market") or "",
            rec.get("svc_cooking") or "",
            rec.get("svc_transport") or "",
            rec.get("svc_fuel") or "",
            rec.get("svc_comms") or "",
            rec.get("svc_sanitation") or "",
            rec.get("lat"),
            rec.get("lon"),
            # Pipeline metadata
            _download_ts,
            _analysis_ts,
        ]

        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=row_idx, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN
        row_idx += 1

    ws.freeze_panes = "A2"
    if row_idx > 2:
        tbl_ref = f"A1:{get_column_letter(len(HEADERS))}{row_idx - 1}"
        add_table(ws, tbl_ref, "GIS_Export")
    auto_w(ws, len(HEADERS))

    wb.save(out_path)
    return out_path
