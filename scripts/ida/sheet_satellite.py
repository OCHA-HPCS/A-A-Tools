"""Sheet 14: Satellite Comparison — IDA vs Copernicus EMS damage triangulation."""

from openpyxl.chart import Reference
from openpyxl.styles import Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    GRY_FILL, RED_FILL, GRN_FILL, ORG_FILL,
    hdr_row, auto_w, add_bar,
)

_LOW_CONF_FONT = Font(name="Calibri", size=10, italic=True, color="999999")
_IND_CONF_FONT = Font(name="Calibri", size=10, color="666666")
_DIV_FONT = Font(name="Calibri", size=10, bold=True, color="C80000")


def _font_for_conf(conf):
    if conf == "low":
        return _LOW_CONF_FONT
    if conf == "indicative":
        return _IND_CONF_FONT
    return D_FONT


def write(wb, comparison_rows, sat_summary, env_data=None, transport_data=None,
          wfp_agg=None):
    """Write the Satellite Comparison sheet.

    Parameters
    ----------
    wb : Workbook
    comparison_rows : list of dicts from satellite.build_comparison()
    sat_summary : dict from satellite.load_summary()
    env_data : dict from satellite.load_observed_areas()
    transport_data : dict from satellite.load_transport_damage()
    wfp_agg : dict from satellite.aggregate_wfp_by_municipality()
    """
    ws = wb.create_sheet("Satellite Comparison")

    # Title
    ws.cell(1, 1,
            "Satellite Damage Comparison — IDA vs Copernicus vs WFP"
            ).font = TITLE_FONT
    ws.cell(2, 1, "IDA self-reported vs satellite-detected damage "
            "by municipality (all sources)").font = SUB_FONT

    # Summary KPIs — Copernicus
    ws.cell(4, 1, "COPERNICUS EMS (EMSR872)").font = SUB_FONT
    bp = sat_summary.get("layers", {}).get("builtup_points", {})
    ws.cell(5, 1, "Total Structures Assessed:").font = D_BOLD
    ws.cell(5, 2, bp.get("count", 0)).font = D_FONT
    ws.cell(6, 1, "Destroyed:").font = D_BOLD
    ws.cell(6, 2, bp.get("damage_breakdown", {}).get("Destroyed", 0)).font = D_FONT
    ws.cell(7, 1, "Damaged:").font = D_BOLD
    ws.cell(7, 2, bp.get("damage_breakdown", {}).get("Damaged", 0)).font = D_FONT
    ws.cell(8, 1, "Possibly Damaged:").font = D_BOLD
    ws.cell(8, 2, bp.get("damage_breakdown", {}).get("Possibly damaged", 0)).font = D_FONT

    # Summary KPIs — WFP
    ws.cell(10, 1, "WFP / VANTOR AI (30cm zero-shot)").font = SUB_FONT
    wfp = wfp_agg or {}
    wfp_total = sum(a["total"] for a in wfp.values())
    wfp_likely = sum(a["likely_damaged"] for a in wfp.values())
    wfp_poss = sum(a["possibly_damaged"] for a in wfp.values())
    wfp_undmg = sum(a["likely_undamaged"] for a in wfp.values())
    ws.cell(11, 1, "Total Buildings Assessed:").font = D_BOLD
    ws.cell(11, 2, wfp_total).font = D_FONT
    ws.cell(12, 1, "Likely Damaged (score>=0.70):").font = D_BOLD
    ws.cell(12, 2, wfp_likely).font = D_FONT
    ws.cell(13, 1, "Possibly Damaged (0.50-0.70):").font = D_BOLD
    ws.cell(13, 2, wfp_poss).font = D_FONT
    ws.cell(14, 1, "Likely Undamaged (<0.50):").font = D_BOLD
    ws.cell(14, 2, wfp_undmg).font = D_FONT

    # Environmental damage KPIs
    env = env_data or {}
    transport = transport_data or {}
    ws.cell(16, 1, "ENVIRONMENTAL & INFRASTRUCTURE DAMAGE").font = SUB_FONT
    ws.cell(17, 1, "Landslides detected:").font = D_BOLD
    ws.cell(17, 2, env.get("landslide_count", 0)).font = D_FONT
    ws.cell(17, 3, f"Area: {env.get('landslide_area_ha', 0)} ha").font = D_FONT
    ws.cell(18, 1, "Tree cover loss polygons:").font = D_BOLD
    ws.cell(18, 2, env.get("tree_loss_count", 0)).font = D_FONT
    ws.cell(18, 3, f"Area: {env.get('tree_loss_area_ha', 0)} ha").font = D_FONT
    ws.cell(19, 1, "Transport damage segments:").font = D_BOLD
    ws.cell(19, 2, transport.get("count", 0)).font = D_FONT
    ws.cell(19, 3,
            f"Length: {transport.get('total_length_m', 0) / 1000:.1f} km"
            ).font = D_FONT

    # Comparison table
    rt = 21
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Main/Outer",
        "IDA Records", "IDA Pop",
        "IDA OK", "IDA Minor", "IDA Major", "IDA Destroyed",
        "Cop Total", "Cop Destroyed", "Cop Damaged", "Cop Possibly",
        "WFP Total", "WFP Likely Dmg", "WFP Possibly Dmg",
        "WFP Undamaged", "WFP Avg Score",
        "Divergence", "Confidence",
    ]
    ncols = len(headers)
    hdr_row(ws, headers, rt)

    for i, row in enumerate(comparison_rows, 1):
        r = rt + i
        conf = row.get("confidence", "")
        fnt = _font_for_conf(conf)
        div = row.get("divergence_flag", "")
        m = row["municipality"]

        ws.cell(r, 1, row["pcode"]).font = fnt
        ws.cell(r, 2, m).font = fnt
        ws.cell(r, 3, row.get("region", "")).font = fnt
        ws.cell(r, 4, row.get("sub_group", "")).font = fnt
        ws.cell(r, 5, row.get("main_outer", "")).font = fnt
        ws.cell(r, 6, row["ida_records"]).font = fnt
        ws.cell(r, 7, row["ida_pop"]).font = fnt
        ws.cell(r, 8, row.get("ida_h_ok", 0)).font = fnt
        ws.cell(r, 9, row.get("ida_h_minor", 0)).font = fnt
        ws.cell(r, 10, row.get("ida_h_major", 0)).font = fnt
        ws.cell(r, 11, row["ida_destroyed"]).font = fnt
        ws.cell(r, 12, row["sat_total"]).font = fnt
        ws.cell(r, 13, row["sat_destroyed"]).font = fnt
        ws.cell(r, 14, row["sat_damaged"]).font = fnt
        ws.cell(r, 15, row["sat_possibly_damaged"]).font = fnt
        # WFP columns
        w = wfp.get(m, {})
        ws.cell(r, 16, w.get("total", 0)).font = fnt
        ws.cell(r, 17, w.get("likely_damaged", 0)).font = fnt
        ws.cell(r, 18, w.get("possibly_damaged", 0)).font = fnt
        ws.cell(r, 19, w.get("likely_undamaged", 0)).font = fnt
        ws.cell(r, 20,
                round(w["avg_damage_score"], 3) if w.get("avg_damage_score") else ""
                ).font = fnt
        ws.cell(r, 21, div).font = _DIV_FONT if div else fnt
        ws.cell(r, 22, conf.title() if conf else "").font = fnt

        # Highlight divergent rows
        if div:
            for ci in range(1, ncols + 1):
                ws.cell(r, ci).fill = ORG_FILL
        elif conf == "low":
            for ci in range(1, ncols + 1):
                ws.cell(r, ci).fill = GRY_FILL

    # Bar chart: IDA destroyed vs Satellite destroyed
    n_rows = len(comparison_rows)
    if n_rows > 0:
        add_bar(ws, f"A{rt + n_rows + 3}",
                "Houses Destroyed: IDA vs Satellite",
                Reference(ws, min_col=2, min_row=rt + 1,
                          max_row=rt + n_rows),
                Reference(ws, min_col=11, min_row=rt,
                          max_row=rt + n_rows),
                ytitle="Destroyed (IDA)", w=22, h=14)

    # Column widths
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 18
    for col in "CDEFGHIJKLMNOPQRSTUV":
        ws.column_dimensions[col].width = 16

    # Methodology note
    nr = rt + n_rows + 20
    ws.cell(nr, 1, "Methodology Notes").font = SUB_FONT
    notes = [
        "Copernicus EMS (EMSR872): post-event damage assessment via "
        "photo-interpretation of high-resolution imagery. "
        "Classification: Destroyed, Damaged, Possibly Damaged. "
        "Activation covers wind damage, landslides and flash floods.",
        "WFP / Vantor AI: 30cm resolution zero-shot AI damage "
        "classification. Damage Score 0-1; Likely Damaged >=0.70, "
        "Possibly Damaged 0.50-0.70, Likely Undamaged <0.50. "
        "WFP data closely maps to OpenStreetMap building footprints, "
        "providing confidence in location accuracy.",
        "IDA data is self-reported from field assessments via KoBo Toolbox. "
        "IDA has highest priority as field-verified ground truth.",
        "Spatial join: all satellite points matched to ADM2 municipality "
        "boundaries via point-in-polygon (geopandas sjoin).",
        "IDA housing categories: OK / Minor / Major / Destroyed. "
        "Copernicus: Destroyed / Damaged / Possibly Damaged. "
        "WFP: continuous damage score (0-1) classified into 3 grades. "
        "Direct comparison between scales is approximate.",
        "DIVERGENT flag: triggered when IDA and Copernicus 'destroyed' "
        "counts differ by more than 3x for the same municipality.",
        "Environmental damage: Landslide polygons, tree cover loss, "
        "and transport damage from Copernicus observed-area layer.",
        "Copernicus covers more islands in less detail with defined "
        "damage grades. WFP covers fewer islands in more detail with "
        "a continuous damage score.",
        "Satellite coverage is limited to areas with clear imagery. "
        "Cloud cover, canopy, and timing gaps may cause under-detection.",
        "Region, Sub-group, and Main/Outer columns are from the "
        "COD-AB administrative boundary classification for Chuuk State.",
    ]
    for j, note in enumerate(notes, 1):
        ws.cell(nr + j, 1, f"{j}. {note}").font = D_FONT
