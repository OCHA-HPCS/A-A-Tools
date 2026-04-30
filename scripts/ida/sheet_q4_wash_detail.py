"""Q4: WASH Detail — water source types and damage levels by geo breakdown."""

from collections import defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL, ORG_FILL,
    si, geo, hdr_row, auto_w, add_pie, add_bar,
)

# Water source types with their damage column keys
WATER_SOURCES = [
    ("Shallow Well", "sw"),
    ("Deep Well", "dw"),
    ("River Water", "rw"),
    ("Piped Water", "pw"),
    ("Water Tank", "tk"),
    ("Other", "ow"),
]

DAMAGE_LEVELS = ["ok", "minor", "major", "destroyed"]
DAMAGE_LABELS = ["Undamaged", "Minor Damage", "Major Damage", "Destroyed"]


def _bool(v):
    return 1 if str(v).strip() in ("1", "True", "Yes") else 0


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q4 WASH Detail")
    ws.sheet_properties.tabColor = "5B9BD5"

    ws.cell(1, 1,
            "Section 4: Water, Sanitation & Hygiene — Detailed Analysis"
            ).font = TITLE_FONT

    # ═══ 4A: Water Source Types by Municipality ═══
    ws.cell(3, 1, "4A: Water Source Types by Municipality").font = SUB_FONT
    src_h = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "Shallow Well", "Deep Well", "River", "Piped", "Water Tank", "Other",
    ]
    hdr_row(ws, src_h, row=4)
    ri = 5
    muni_src = defaultdict(lambda: {
        "sw": 0, "dw": 0, "rw": 0, "pw": 0, "tk": 0, "ow": 0, "n": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni_src[m]["n"] += 1
        muni_src[m]["sw"] += _bool(x.get("ws_shallow"))
        muni_src[m]["dw"] += _bool(x.get("ws_deep"))
        muni_src[m]["rw"] += _bool(x.get("ws_river"))
        muni_src[m]["pw"] += _bool(x.get("ws_piped"))
        muni_src[m]["tk"] += _bool(x.get("ws_tank"))
        muni_src[m]["ow"] += _bool(x.get("ws_other"))

    src_start = ri
    for m, d in sorted(muni_src.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo,
                d["sw"], d["dw"], d["rw"], d["pw"], d["tk"], d["ow"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1
    src_end = ri - 1

    # Water source type stacked bar
    if src_end >= src_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Water Source Types by Municipality"
        bar.y_axis.title = "Assessments reporting source"
        bar.style = 10
        for ci in range(6, 12):
            bar.add_data(Reference(ws, min_col=ci, min_row=4,
                                   max_row=src_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=2, min_row=src_start,
                                     max_row=src_end))
        bar.width = 24
        bar.height = 14
        ws.add_chart(bar, f"M4")

    # ═══ 4B: Water Source Damage by Type ═══
    ri += 2
    ws.cell(ri, 1, "4B: Water Source Damage by Type").font = SUB_FONT
    ri += 1
    # Summary table: each source type x damage level
    dmg_h = ["Water Source", "Undamaged", "Minor", "Major", "Destroyed", "Total",
             "% Damaged"]
    hdr_row(ws, dmg_h, row=ri)
    ri += 1
    dmg_start = ri
    for label, prefix in WATER_SOURCES:
        ok = sum(si(x.get(f"{prefix}_ok")) or 0 for x in sinlaku)
        minor = sum(si(x.get(f"{prefix}_minor")) or 0 for x in sinlaku)
        major = sum(si(x.get(f"{prefix}_major")) or 0 for x in sinlaku)
        dest = sum(si(x.get(f"{prefix}_destroyed")) or 0 for x in sinlaku)
        total = ok + minor + major + dest
        pct_dmg = round((minor + major + dest) / total * 100, 1) if total else 0
        vals = [label, ok, minor, major, dest, total, pct_dmg]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if pct_dmg > 50:
            ws.cell(ri, 7).fill = RED_FILL
        elif pct_dmg > 25:
            ws.cell(ri, 7).fill = YEL_FILL
        ri += 1
    dmg_end = ri - 1

    # Damage bar chart
    if dmg_end >= dmg_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Water Source Damage by Type"
        bar.y_axis.title = "Sources"
        bar.style = 10
        for ci in [2, 3, 4, 5]:
            bar.add_data(Reference(ws, min_col=ci,
                                   min_row=dmg_start - 1,
                                   max_row=dmg_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=1, min_row=dmg_start,
                                     max_row=dmg_end))
        bar.width = 20
        bar.height = 12
        ws.add_chart(bar, f"I{dmg_start - 1}")

    # ═══ 4C: Water Source Damage by Municipality ═══
    ri += 2
    ws.cell(ri, 1,
            "4C: Total Water Source Damage by Municipality").font = SUB_FONT
    ri += 1
    mdmg_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
              "Total Sources", "Undamaged", "Minor", "Major", "Destroyed",
              "% Damaged"]
    hdr_row(ws, mdmg_h, row=ri)
    ri += 1
    muni_dmg = defaultdict(lambda: {"ok": 0, "minor": 0, "major": 0, "dest": 0})
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        for _, prefix in WATER_SOURCES:
            muni_dmg[m]["ok"] += si(x.get(f"{prefix}_ok")) or 0
            muni_dmg[m]["minor"] += si(x.get(f"{prefix}_minor")) or 0
            muni_dmg[m]["major"] += si(x.get(f"{prefix}_major")) or 0
            muni_dmg[m]["dest"] += si(x.get(f"{prefix}_destroyed")) or 0

    mdmg_start = ri
    for m, d in sorted(muni_dmg.items()):
        pc, rg, sg, mo = geo(m, pcm)
        total = d["ok"] + d["minor"] + d["major"] + d["dest"]
        pct = round((d["minor"] + d["major"] + d["dest"]) / total * 100, 1) if total else 0
        vals = [pc, m, rg, sg, mo,
                total, d["ok"], d["minor"], d["major"], d["dest"], pct]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if pct > 50:
            ws.cell(ri, 11).fill = RED_FILL
        elif pct > 25:
            ws.cell(ri, 11).fill = YEL_FILL
        ri += 1

    # ═══ 4D: Water Safety & Duration ═══
    ri += 2
    ws.cell(ri, 1, "4D: Water Safety, Availability & Duration").font = SUB_FONT
    ri += 1
    ws_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
            "Water Safe?", "Enough?", "Duration (Drink)",
            "Water Cook?", "Enough? (Cook)", "Duration (Cook)",
            "Soap?", "Public Sources Damaged"]
    hdr_row(ws, ws_h, row=ri)
    ri += 1
    for x in sorted(sinlaku, key=lambda x: (
            x.get("region", ""), x.get("official") or x["municipality"])):
        m = x.get("official") or x["municipality"]
        pc, rg, sg, mo = geo(m, pcm)
        vals = [
            pc, m, rg, sg, mo,
            x.get("water_safe", ""), x.get("water_drink_enough", ""),
            x.get("water_drink_duration", ""),
            x.get("water_cook", ""), x.get("water_cook_enough", ""),
            x.get("water_cook_duration", ""),
            x.get("soap", ""), x.get("public_water_damaged", ""),
        ]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        # Conditional formatting
        if x.get("water_safe") == "No":
            ws.cell(ri, 6).fill = RED_FILL
        elif x.get("water_safe") == "Yes":
            ws.cell(ri, 6).fill = GRN_FILL
        dur = x.get("water_drink_duration", "").lower()
        if "less than" in dur:
            ws.cell(ri, 8).fill = RED_FILL
        elif "one week" in dur:
            ws.cell(ri, 8).fill = ORG_FILL
        ri += 1

    # ═══ 4E: Water Treatment Practices ═══
    ri += 2
    ws.cell(ri, 1, "4E: Water Treatment Practices by Municipality").font = SUB_FONT
    ri += 1
    wt_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
            "Assessments", "No Treatment", "Boiling", "Filtration",
            "Chlorination", "Other"]
    hdr_row(ws, wt_h, row=ri)
    ri += 1
    muni_wt = defaultdict(lambda: {
        "n": 0, "none": 0, "boil": 0, "filt": 0, "chlor": 0, "other": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni_wt[m]["n"] += 1
        muni_wt[m]["none"] += _bool(x.get("wt_no_treatment"))
        muni_wt[m]["boil"] += _bool(x.get("wt_boiling"))
        muni_wt[m]["filt"] += _bool(x.get("wt_filtration"))
        muni_wt[m]["chlor"] += _bool(x.get("wt_chlorination"))
        muni_wt[m]["other"] += _bool(x.get("wt_other"))

    wt_start = ri
    for m, d in sorted(muni_wt.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo, d["n"],
                d["none"], d["boil"], d["filt"], d["chlor"], d["other"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if d["none"] == d["n"]:  # All report no treatment
            ws.cell(ri, 7).fill = RED_FILL
        ri += 1
    wt_end = ri - 1

    # Water treatment pie
    if wt_end >= wt_start:
        totals = {
            "No Treatment": sum(d["none"] for d in muni_wt.values()),
            "Boiling": sum(d["boil"] for d in muni_wt.values()),
            "Filtration": sum(d["filt"] for d in muni_wt.values()),
            "Chlorination": sum(d["chlor"] for d in muni_wt.values()),
            "Other": sum(d["other"] for d in muni_wt.values()),
        }
        ri += 2
        ws.cell(ri, 1, "Treatment").font = HDR_FONT
        ws.cell(ri, 1).fill = HDR_FILL
        ws.cell(ri, 2, "Count").font = HDR_FONT
        ws.cell(ri, 2).fill = HDR_FILL
        pie_start = ri
        for i, (lbl, val) in enumerate(totals.items(), 1):
            ws.cell(ri + i, 1, lbl).font = D_FONT
            ws.cell(ri + i, 2, val).font = D_FONT
        add_pie(ws, f"D{pie_start}", "Water Treatment Practices",
                Reference(ws, min_col=1, min_row=pie_start + 1,
                          max_row=pie_start + len(totals)),
                Reference(ws, min_col=2, min_row=pie_start,
                          max_row=pie_start + len(totals)),
                w=14, h=10)

    auto_w(ws, 13)
