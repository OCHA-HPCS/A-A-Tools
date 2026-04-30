"""Sheet 11: Cross Tabulations — pivot-style breakdowns by region and municipality."""

from collections import defaultdict

from openpyxl.chart import Reference
from openpyxl.styles import Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, GRY_FILL, si, geo,
    hdr_row, auto_w, add_bar,
)

_LOW_CONF_FONT = Font(name="Calibri", size=10, italic=True, color="999999")
_IND_CONF_FONT = Font(name="Calibri", size=10, color="666666")


def _conf_for(m, sev_results):
    if not sev_results:
        return "indicative"
    sr = sev_results.get(m)
    return sr["confidence"] if sr else "indicative"


def _font_for_conf(conf):
    if conf == "low":
        return _LOW_CONF_FONT
    if conf == "indicative":
        return _IND_CONF_FONT
    return D_FONT


def write(wb, sinlaku, pcm, muni_agg, sev_results=None):
    ws = wb.create_sheet("Cross Tabulations")
    ws.sheet_properties.tabColor = "A5A5A5"
    ws.cell(1, 1, "Cross Tabulations -- Sinlaku").font = TITLE_FONT
    ri = 3
    # Pivot 1: Sinlaku by Region
    ws.cell(ri, 1, "SINLAKU: DAMAGE BY REGION").font = SUB_FONT
    ri += 1
    reg_agg = defaultdict(
        lambda: {"n": 0, "pop": 0, "dead": 0, "h_dst": 0, "disp": 0})
    for x in sinlaku:
        rg = x.get("region") or x.get("state_clean", "") or "Unknown"
        reg_agg[rg]["n"] += 1
        reg_agg[rg]["pop"] += si(x["pop"]) or 0
        reg_agg[rg]["dead"] += si(x["dead"]) or 0
        reg_agg[rg]["h_dst"] += si(x["h_destroyed"]) or 0
        reg_agg[rg]["disp"] += si(x["disp_pop"]) or 0
    p3_h = ["Region", "Records", "Pop Assessed", "Dead",
            "Houses Destroyed", "Displaced"]
    hdr_row(ws, p3_h, ri)
    p3_start = ri + 1
    ri += 1
    for rg, d in sorted(reg_agg.items()):
        for ci, v in enumerate(
            [rg, d["n"], d["pop"], d["dead"], d["h_dst"], d["disp"]], 1
        ):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1
    if reg_agg:
        add_bar(ws, f"H{p3_start - 1}", "Sinlaku Damage by Region",
                Reference(ws, min_col=1, min_row=p3_start,
                          max_row=ri - 1),
                Reference(ws, min_col=5, min_row=p3_start - 1,
                          max_row=ri - 1),
                ytitle="Houses Destroyed")

    # Pivot 3: Sinlaku by Municipality (summary)
    ri += 2
    ws.cell(ri, 1, "SINLAKU: SUMMARY BY MUNICIPALITY").font = SUB_FONT
    ri += 1
    p4_h = ["P-code", "Municipality", "Region", "Sub-group",
            "Records", "Pop", "HH", "Dead",
            "Destroyed", "Displaced", "Water Safe=No", "Confidence"]
    hdr_row(ws, p4_h, ri)
    ri += 1
    muni_ws = defaultdict(int)
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        if x["water_safe"] == "No":
            muni_ws[m] += 1
    for m, a in sorted(muni_agg.items()):
        pc, rg, sg, mo = geo(m, pcm)
        conf = _conf_for(m, sev_results)
        fnt = _font_for_conf(conf)
        ws.cell(ri, 1, pc).font = fnt
        ws.cell(ri, 2, m).font = fnt
        ws.cell(ri, 3, rg).font = fnt
        ws.cell(ri, 4, sg).font = fnt
        ws.cell(ri, 5, a["n"]).font = fnt
        ws.cell(ri, 6, a["pop"]).font = fnt
        ws.cell(ri, 7, a["hh"]).font = fnt
        ws.cell(ri, 8, a["dead"]).font = fnt
        ws.cell(ri, 9, a["h_dst"]).font = fnt
        ws.cell(ri, 10, a["disp"]).font = fnt
        ws.cell(ri, 11, muni_ws.get(m, 0)).font = fnt
        ws.cell(ri, 12, conf.title()).font = fnt
        if conf == "low":
            for ci in range(1, 13):
                ws.cell(ri, ci).fill = GRY_FILL
        ri += 1
    auto_w(ws, max(len(p3_h), len(p4_h)))
