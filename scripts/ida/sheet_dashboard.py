"""Sheet 1: Dashboard — Sinlaku KPIs, municipality pie, houses-destroyed bar."""

from collections import Counter

from openpyxl.chart import Reference
from openpyxl.styles import Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL, RED_FILL,
    GRY_FILL, add_pie, add_bar, geo,
)

# Lighter font for low-confidence rows
_LOW_CONF_FONT = Font(name="Calibri", size=10, italic=True, color="999999")
_IND_CONF_FONT = Font(name="Calibri", size=10, color="666666")

# Confidence badge fills
_CONF_FILLS = {
    "high": None,        # default styling
    "indicative": None,  # slightly lighter font
    "low": GRY_FILL,     # greyed out
}


def _conf_for(m, sev_results):
    """Look up confidence for a municipality name."""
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


def write(wb, sinlaku, pcm, muni_agg, totals, sev_results=None,
          sat_summary=None, sat_agg=None, wfp_agg=None):
    ws = wb.create_sheet("Dashboard", 0)
    ws.sheet_properties.tabColor = "2F5496"
    ws.cell(1, 1, "Typhoon Sinlaku IDA Analysis Dashboard").font = TITLE_FONT
    from datetime import datetime
    from .sheet_metadata import _download_ts_label
    # Data collection date range from actual records
    _dates = sorted(r.get("date", "")[:10] for r in sinlaku if r.get("date"))
    _coll_range = f"{_dates[0]} to {_dates[-1]}" if _dates else "unknown"
    ws.cell(2, 1,
            f"Source: IOM KoBo Toolbox | Downloaded: {_download_ts_label()[:10]} | "
            f"Collection: {_coll_range} | "
            f"Analysis: {datetime.now():%Y-%m-%d %H:%M}").font = D_FONT
    ws.cell(3, 1,
            "Scope: FSM (Chuuk & Yap outer islands) -- Sinlaku records only"
            ).font = Font(
        name="Calibri", size=10, italic=True, color="808080")

    r = 5
    ws.cell(r, 1, "KEY METRICS").font = SUB_FONT
    r += 1
    _states = set(x.get("state_clean", "") for x in sinlaku)
    _munis = set(x["pcode"] for x in sinlaku if x["pcode"])
    metrics = [
        ("Sinlaku IDA records", len(sinlaku)),
        ("Municipalities assessed", len(_munis)),
        ("States assessed", ", ".join(sorted(s for s in _states if s))),
        ("Records with quality flags",
         sum(1 for x in sinlaku if x["flags"])),
    ]
    for lbl, val in metrics:
        ws.cell(r, 1, lbl).font = D_FONT
        ws.cell(r, 2, val).font = D_BOLD
        r += 1

    r += 1
    ws.cell(r, 1, "SINLAKU IMPACT SUMMARY").font = SUB_FONT
    r += 1
    impact_metrics = [
        ("Population assessed", totals["pop"]),
        ("Households assessed", totals["hh"]),
        ("Deaths reported", totals["dead"]),
        ("Injured reported", totals["inj"]),
        ("Missing reported", totals["miss"]),
        ("Sick reported", totals["sick"]),
        ("Displaced population", totals["disp"]),
        ("Houses undamaged", totals["h_ok"]),
        ("Houses minor damage", totals["h_min"]),
        ("Houses major damage", totals["h_maj"]),
        ("Houses destroyed", totals["h_dst"]),
        ("Total damaged/destroyed",
         totals["h_min"] + totals["h_maj"] + totals["h_dst"]),
    ]
    for lbl, val in impact_metrics:
        ws.cell(r, 1, lbl).font = D_FONT
        ws.cell(r, 2, val).font = D_BOLD
        if val and ("Dead" in lbl or "destroyed" in lbl.lower()):
            ws.cell(r, 2).fill = RED_FILL
        r += 1

    # Satellite imagery source section
    if sat_summary:
        r += 1
        ws.cell(r, 1, "SATELLITE IMAGERY").font = SUB_FONT
        r += 1
        bp = sat_summary.get("layers", {}).get("builtup_points", {})
        sat_metrics = [
            ("Source", sat_summary.get("source", "Copernicus EMS")),
            ("Product", sat_summary.get("product", "Post-event damage assessment")),
            ("Event", sat_summary.get("event", "")),
            ("Structures assessed", bp.get("count", 0)),
            ("Municipalities matched", len(sat_agg) if sat_agg else 0),
            ("Destroyed (satellite)",
             bp.get("damage_breakdown", {}).get("Destroyed", 0)),
            ("Damaged (satellite)",
             bp.get("damage_breakdown", {}).get("Damaged", 0)),
            ("Possibly Damaged (satellite)",
             bp.get("damage_breakdown", {}).get("Possibly damaged", 0)),
        ]
        for lbl, val in sat_metrics:
            ws.cell(r, 1, lbl).font = D_FONT
            ws.cell(r, 2, val).font = D_BOLD
            r += 1

    # WFP / Vantor satellite section
    if wfp_agg:
        r += 1
        ws.cell(r, 1, "WFP / VANTOR SATELLITE IMAGERY").font = SUB_FONT
        r += 1
        wfp_total = sum(a["total"] for a in wfp_agg.values())
        wfp_likely = sum(a["likely_damaged"] for a in wfp_agg.values())
        wfp_poss = sum(a["possibly_damaged"] for a in wfp_agg.values())
        wfp_undmg = sum(a["likely_undamaged"] for a in wfp_agg.values())
        wfp_metrics = [
            ("Source", "WFP / Vantor 30cm AI zero-shot"),
            ("Buildings assessed", wfp_total),
            ("Municipalities matched", len(wfp_agg)),
            ("Likely Damaged (score>=0.70)", wfp_likely),
            ("Possibly Damaged (0.50-0.70)", wfp_poss),
            ("Likely Undamaged (<0.50)", wfp_undmg),
        ]
        for lbl, val in wfp_metrics:
            ws.cell(r, 1, lbl).font = D_FONT
            ws.cell(r, 2, val).font = D_BOLD
            r += 1

    # Municipality records table
    rm = 5
    for ci, h in enumerate(["P-code", "Municipality", "Region",
                              "Sub-group", "Main/Outer", "IDA Records",
                              "Sat Imagery", "Sat Source",
                              "Confidence"], 4):
        ws.cell(rm, ci, h).font = HDR_FONT
        ws.cell(rm, ci).fill = HDR_FILL
    muni_rec_cnt = Counter(
        x.get("official") or x["municipality"] for x in sinlaku)
    for i, (m, cnt) in enumerate(sorted(muni_rec_cnt.items()), 1):
        pc, rg, sg, mo = geo(m, pcm)
        conf = _conf_for(m, sev_results)
        fnt = _font_for_conf(conf)
        has_sat = sat_agg.get(m) if sat_agg else None
        has_wfp = wfp_agg.get(m) if wfp_agg else None
        ws.cell(rm + i, 4, pc).font = fnt
        ws.cell(rm + i, 5, m).font = fnt
        ws.cell(rm + i, 6, rg).font = fnt
        ws.cell(rm + i, 7, sg).font = fnt
        ws.cell(rm + i, 8, mo).font = fnt
        ws.cell(rm + i, 9, cnt).font = fnt
        # Satellite imagery summary
        sat_parts = []
        if has_sat:
            sat_parts.append(f"Cop ({has_sat['total']} pts)")
        if has_wfp:
            sat_parts.append(f"WFP ({has_wfp['total']} pts)")
        ws.cell(rm + i, 10,
               " + ".join(sat_parts) if sat_parts else "No").font = fnt
        # Source names
        src_parts = []
        if has_sat:
            src_parts.append("Copernicus EMS")
        if has_wfp:
            src_parts.append("WFP/Vantor AI")
        ws.cell(rm + i, 11,
               "; ".join(src_parts) if src_parts else "").font = fnt
        ws.cell(rm + i, 12, conf.title()).font = fnt
        if conf == "low":
            for ci in range(4, 13):
                ws.cell(rm + i, ci).fill = GRY_FILL
    add_pie(ws, f"N{rm - 1}", "Sinlaku IDA Records by Municipality",
            Reference(ws, min_col=5, min_row=rm + 1,
                      max_row=rm + len(muni_rec_cnt)),
            Reference(ws, min_col=9, min_row=rm,
                      max_row=rm + len(muni_rec_cnt)),
            w=15, h=12)

    # Municipality detail table + bar
    rt = rm + len(muni_rec_cnt) + 3
    detail_hdrs = ["P-code", "Municipality", "Region", "Sub-group",
                   "Records", "Pop", "Dead", "Injured", "Destroyed",
                   "Confidence"]
    for ci, h in enumerate(detail_hdrs, 4):
        ws.cell(rt, ci, h).font = HDR_FONT
        ws.cell(rt, ci).fill = HDR_FILL
    for i, (m, a) in enumerate(sorted(muni_agg.items()), 1):
        pc, rg, sg, mo = geo(m, pcm)
        conf = _conf_for(m, sev_results)
        fnt = _font_for_conf(conf)
        ws.cell(rt + i, 4, pc).font = fnt
        ws.cell(rt + i, 5, m).font = fnt
        ws.cell(rt + i, 6, rg).font = fnt
        ws.cell(rt + i, 7, sg).font = fnt
        ws.cell(rt + i, 8, a["n"]).font = fnt
        ws.cell(rt + i, 9, a["pop"]).font = fnt
        ws.cell(rt + i, 10, a["dead"]).font = fnt
        ws.cell(rt + i, 11, a["inj"]).font = fnt
        ws.cell(rt + i, 12, a["h_dst"]).font = fnt
        ws.cell(rt + i, 13, conf.title()).font = fnt
        if conf == "low":
            for ci in range(4, 14):
                ws.cell(rt + i, ci).fill = GRY_FILL
    if muni_agg:
        add_bar(ws, f"O{rt}", "Sinlaku -- Houses Destroyed by Municipality",
                Reference(ws, min_col=5, min_row=rt + 1,
                          max_row=rt + len(muni_agg)),
                Reference(ws, min_col=12, min_row=rt,
                          max_row=rt + len(muni_agg)),
                ytitle="Houses Destroyed", w=22, h=14)

    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 18
    for col in "FGHIJKLMNO":
        ws.column_dimensions[col].width = 16
