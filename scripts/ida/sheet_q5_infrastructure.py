"""Q5: Infrastructure — school, government, health, power, community, church damage."""

from collections import defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL, ORG_FILL,
    si, geo, hdr_row, auto_w, add_pie, add_bar,
)

# Infrastructure types mapped to CSV column prefixes
INFRA_TYPES = [
    ("Schools", "school"),
    ("Government Buildings", "govt"),
    ("Health/Dispensaries", "health"),
    ("Electrical Power", "power"),
    ("Community Halls", "community"),
    ("Churches", "church"),
]


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q5 Infrastructure")
    ws.sheet_properties.tabColor = "ED7D31"

    ws.cell(1, 1,
            "Section 5: Infrastructure Damage — Sinlaku").font = TITLE_FONT

    # ═══ 5A: Infrastructure Damage Summary ═══
    ws.cell(3, 1, "5A: Infrastructure Damage Summary by Type").font = SUB_FONT
    sum_h = ["Infrastructure Type", "No Damage", "Minor", "Major", "Destroyed",
             "Total", "% Damaged"]
    hdr_row(ws, sum_h, row=4)
    ri = 5
    sum_start = ri
    for label, prefix in INFRA_TYPES:
        ok = sum(si(x.get(f"{prefix}_ok")) or 0 for x in sinlaku)
        minor = sum(si(x.get(f"{prefix}_minor")) or 0 for x in sinlaku)
        major = sum(si(x.get(f"{prefix}_major")) or 0 for x in sinlaku)
        dest = sum(si(x.get(f"{prefix}_destroyed")) or 0 for x in sinlaku)
        total = ok + minor + major + dest
        pct = round((minor + major + dest) / total * 100, 1) if total else 0
        vals = [label, ok, minor, major, dest, total, pct]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if pct > 50:
            ws.cell(ri, 7).fill = RED_FILL
        elif pct > 25:
            ws.cell(ri, 7).fill = ORG_FILL
        ri += 1

    # "Other" infrastructure
    other_ok = sum(si(x.get("infra_other_ok")) or 0 for x in sinlaku)
    other_min = sum(si(x.get("infra_other_minor")) or 0 for x in sinlaku)
    other_maj = sum(si(x.get("infra_other_major")) or 0 for x in sinlaku)
    other_dst = sum(si(x.get("infra_other_destroyed")) or 0 for x in sinlaku)
    other_total = other_ok + other_min + other_maj + other_dst
    other_pct = round((other_min + other_maj + other_dst) / other_total * 100, 1) if other_total else 0
    vals = ["Other", other_ok, other_min, other_maj, other_dst,
            other_total, other_pct]
    for ci, v in enumerate(vals, 1):
        ws.cell(ri, ci, v).font = D_FONT
    ri += 1
    sum_end = ri - 1

    # Summary stacked bar
    if sum_end >= sum_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Infrastructure Damage by Type"
        bar.y_axis.title = "Buildings/Facilities"
        bar.style = 10
        for ci in [2, 3, 4, 5]:
            bar.add_data(Reference(ws, min_col=ci, min_row=4,
                                   max_row=sum_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=1, min_row=sum_start,
                                     max_row=sum_end))
        bar.width = 22
        bar.height = 14
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"I4")

    # ═══ 5B: Infrastructure by Municipality ═══
    ri += 2
    ws.cell(ri, 1, "5B: Total Infrastructure Damage by Municipality").font = SUB_FONT
    ri += 1
    mh = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
          "Total Buildings", "No Damage", "Minor", "Major", "Destroyed",
          "% Damaged"]
    hdr_row(ws, mh, row=ri)
    ri += 1
    muni_infra = defaultdict(lambda: {"ok": 0, "minor": 0, "major": 0, "dest": 0})
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        for _, prefix in INFRA_TYPES:
            muni_infra[m]["ok"] += si(x.get(f"{prefix}_ok")) or 0
            muni_infra[m]["minor"] += si(x.get(f"{prefix}_minor")) or 0
            muni_infra[m]["major"] += si(x.get(f"{prefix}_major")) or 0
            muni_infra[m]["dest"] += si(x.get(f"{prefix}_destroyed")) or 0
        # Other
        muni_infra[m]["ok"] += si(x.get("infra_other_ok")) or 0
        muni_infra[m]["minor"] += si(x.get("infra_other_minor")) or 0
        muni_infra[m]["major"] += si(x.get("infra_other_major")) or 0
        muni_infra[m]["dest"] += si(x.get("infra_other_destroyed")) or 0

    muni_start = ri
    for m, d in sorted(muni_infra.items()):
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
    muni_end = ri - 1

    # Municipality bar chart
    if muni_end >= muni_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Infrastructure Damage by Municipality"
        bar.y_axis.title = "Buildings"
        bar.style = 10
        for ci in [7, 8, 9, 10]:
            bar.add_data(Reference(ws, min_col=ci,
                                   min_row=muni_start - 1,
                                   max_row=muni_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=2, min_row=muni_start,
                                     max_row=muni_end))
        bar.width = 24
        bar.height = 14
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"M{muni_start - 1}")

    # ═══ 5C: By Region ═══
    ri += 2
    ws.cell(ri, 1, "5C: Infrastructure Damage by Region").font = SUB_FONT
    ri += 1
    rh = ["Region", "Total", "No Damage", "Minor", "Major", "Destroyed",
          "% Damaged"]
    hdr_row(ws, rh, row=ri)
    ri += 1
    reg_infra = defaultdict(lambda: {"ok": 0, "minor": 0, "major": 0, "dest": 0})
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        for _, prefix in INFRA_TYPES:
            reg_infra[rg]["ok"] += si(x.get(f"{prefix}_ok")) or 0
            reg_infra[rg]["minor"] += si(x.get(f"{prefix}_minor")) or 0
            reg_infra[rg]["major"] += si(x.get(f"{prefix}_major")) or 0
            reg_infra[rg]["dest"] += si(x.get(f"{prefix}_destroyed")) or 0

    for rg, d in sorted(reg_infra.items()):
        total = d["ok"] + d["minor"] + d["major"] + d["dest"]
        pct = round((d["minor"] + d["major"] + d["dest"]) / total * 100, 1) if total else 0
        vals = [rg, total, d["ok"], d["minor"], d["major"], d["dest"], pct]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 5D: By Inner/Outer ═══
    ri += 2
    ws.cell(ri, 1, "5D: Infrastructure Damage by Inner/Outer").font = SUB_FONT
    ri += 1
    hdr_row(ws, ["Inner/Outer"] + rh[1:], row=ri)
    ri += 1
    io_infra = defaultdict(lambda: {"ok": 0, "minor": 0, "major": 0, "dest": 0})
    for x in sinlaku:
        mo = x.get("main_outer", "") or "Unknown"
        for _, prefix in INFRA_TYPES:
            io_infra[mo]["ok"] += si(x.get(f"{prefix}_ok")) or 0
            io_infra[mo]["minor"] += si(x.get(f"{prefix}_minor")) or 0
            io_infra[mo]["major"] += si(x.get(f"{prefix}_major")) or 0
            io_infra[mo]["dest"] += si(x.get(f"{prefix}_destroyed")) or 0

    for lbl, d in sorted(io_infra.items()):
        total = d["ok"] + d["minor"] + d["major"] + d["dest"]
        pct = round((d["minor"] + d["major"] + d["dest"]) / total * 100, 1) if total else 0
        vals = [lbl, total, d["ok"], d["minor"], d["major"], d["dest"], pct]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 5E: Detailed per-type per-municipality ═══
    ri += 2
    ws.cell(ri, 1,
            "5E: Infrastructure Type × Municipality Detail").font = SUB_FONT
    ri += 1
    det_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Infra Type", "No Damage", "Minor", "Major", "Destroyed"]
    hdr_row(ws, det_h, row=ri)
    ri += 1
    for x in sorted(sinlaku, key=lambda x: (
            x.get("region", ""), x.get("official") or x["municipality"])):
        m = x.get("official") or x["municipality"]
        pc, rg, sg, mo = geo(m, pcm)
        for label, prefix in INFRA_TYPES:
            ok = si(x.get(f"{prefix}_ok")) or 0
            minor = si(x.get(f"{prefix}_minor")) or 0
            major = si(x.get(f"{prefix}_major")) or 0
            dest = si(x.get(f"{prefix}_destroyed")) or 0
            if ok + minor + major + dest == 0:
                continue  # skip blank rows
            vals = [pc, m, rg, sg, mo, label, ok, minor, major, dest]
            for ci, v in enumerate(vals, 1):
                ws.cell(ri, ci, v).font = D_FONT
            if dest > 0:
                ws.cell(ri, 10).fill = RED_FILL
            if major > 0:
                ws.cell(ri, 9).fill = ORG_FILL
            ri += 1

    auto_w(ws, 11)
