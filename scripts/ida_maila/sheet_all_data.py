"""Sheet 2: All Data — full record dump with autofilter table."""

from openpyxl.utils import get_column_letter

from .core import (
    D_FONT, RED_FILL, THIN, WRAP, si, sf,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES,
    hdr_row, auto_w, add_table,
)

ALL_HEADERS = [
    "Row",
    "ADM0 Name", "ADM0 P-code", "ADM1 Name", "ADM1 P-code",
    "Constituency", "Ward", "Village",
    "Assessment Type", "Assessment Date", "Assessor", "Organisation",
    "Total Pop", "Total HH", "Total Houses",
    "Injured F", "Injured M", "Injured Total",
    "Missing F", "Missing M", "Missing Total",
    "Deceased F", "Deceased M", "Deceased Total",
    "Houses Minor", "Houses Moderate", "Houses Significant", "Houses Destroyed",
    "Kitchen Partial", "Kitchen Destroyed",
    "Evac Centre?", "School Functioning?", "Health Functioning?",
    "Road Condition", "Church Condition", "Wharf Condition",
    "Water Infra Condition", "Bridge Condition",
    "Food Garden Damage", "Livestock Affected?", "Cash Crops Affected?",
    "Latitude", "Longitude", "UUID",
]


def write(wb, recs):
    ws = wb.create_sheet("IDA All Data")
    ws.sheet_properties.tabColor = "4472C4"
    hdr_row(ws, ALL_HEADERS)

    for idx, rec in enumerate(
            sorted(recs, key=lambda x: x.get("date_parsed") or ""), 1):
        rn = idx + 1
        vals = [
            idx,
            rec.get("adm0_name", ADM0_NAME),
            rec.get("adm0_pcode", ADM0_PCODE),
            rec.get("adm1_name", ""),
            rec.get("adm1_pcode", ""),
            rec["constituency_clean"],
            rec["ward_clean"], rec["village_clean"],
            rec.get("assess_type") or "",
            rec.get("date_parsed"),
            rec.get("assessor") or "",
            rec.get("org") or "",
            si(rec.get("total_pop")),
            si(rec.get("total_hh")),
            si(rec.get("total_houses")),
            si(rec.get("injured_f")), si(rec.get("injured_m")),
            rec["injured_total"],
            si(rec.get("missing_f")), si(rec.get("missing_m")),
            rec["missing_total"],
            si(rec.get("dead_f")), si(rec.get("dead_m")),
            rec["dead_total"],
            rec["h_minor"], rec["h_moderate"],
            rec["h_significant"], rec["h_destroyed"],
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
            rec.get("lat"), rec.get("lon"),
            rec.get("uuid") or "",
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=rn, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN

    ws.freeze_panes = "A2"
    if recs:
        tbl_ref = f"A1:{get_column_letter(len(ALL_HEADERS))}{len(recs) + 1}"
        add_table(ws, tbl_ref, "IDA_MailaData")
    auto_w(ws, len(ALL_HEADERS))
