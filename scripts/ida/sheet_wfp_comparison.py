"""Sheet: Satellite Tri-Comparison — IDA vs Copernicus vs WFP by municipality."""

from openpyxl.styles import Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    GRY_FILL, ORG_FILL, BLU_FILL,
    hdr_row, auto_w,
)


def write(wb, tri_rows, sat_summary, wfp_rows, env_data, transport_data):
    """Write the three-way satellite comparison sheet.

    Parameters
    ----------
    wb : Workbook
    tri_rows : list of dicts from build_tri_comparison()
    sat_summary : dict from load_summary()
    wfp_rows : raw WFP rows (for total counts)
    env_data : dict from load_observed_areas()
    transport_data : dict from load_transport_damage()
    """
    ws = wb.create_sheet("Satellite Tri-Comparison")

    # Title
    ws.cell(1, 1, "Multi-Source Satellite Damage Comparison").font = TITLE_FONT
    ws.cell(2, 1,
            "IDA field assessment vs Copernicus EMS vs WFP/Vantor AI "
            "— by municipality").font = SUB_FONT

    # ── Source summaries ──
    r = 4
    ws.cell(r, 1, "DATA SOURCES").font = SUB_FONT

    r += 1
    ws.cell(r, 1, "1. Copernicus EMS (EMSR872)").font = D_BOLD
    bp = sat_summary.get("layers", {}).get("builtup_points", {})
    ws.cell(r, 3, f"Buildings: {bp.get('count', 0)}").font = D_FONT
    ws.cell(r, 5,
            f"Destroyed: {bp.get('damage_breakdown', {}).get('Destroyed', 0)}, "
            f"Damaged: {bp.get('damage_breakdown', {}).get('Damaged', 0)}, "
            f"Possibly: {bp.get('damage_breakdown', {}).get('Possibly damaged', 0)}"
            ).font = D_FONT

    r += 1
    ws.cell(r, 1, "2. WFP / Vantor (30cm AI)").font = D_BOLD
    wfp_total = len(wfp_rows) if wfp_rows else 0
    wfp_damaged = sum(1 for x in (wfp_rows or [])
                      if float(x.get("damage_score", 0)) >= 0.70)
    ws.cell(r, 3, f"Buildings: {wfp_total}").font = D_FONT
    ws.cell(r, 5,
            f"Likely Damaged (score>=0.70): {wfp_damaged}, "
            f"Flagged damaged: "
            f"{sum(1 for x in (wfp_rows or []) if x.get('damage') == 'True')}"
            ).font = D_FONT

    r += 1
    ws.cell(r, 1, "3. IDA Field Assessment").font = D_BOLD
    ida_recs = sum(x["ida_records"] for x in tri_rows)
    ida_pop = sum(x["ida_pop"] for x in tri_rows)
    ws.cell(r, 3, f"Records: {ida_recs}").font = D_FONT
    ws.cell(r, 5, f"Population assessed: {ida_pop}").font = D_FONT

    # ── Environmental damage summary ──
    r += 2
    ws.cell(r, 1, "ENVIRONMENTAL & INFRASTRUCTURE DAMAGE").font = SUB_FONT
    r += 1
    ws.cell(r, 1, "Landslides detected:").font = D_BOLD
    ws.cell(r, 2, env_data.get("landslide_count", 0)).font = D_FONT
    ws.cell(r, 3, f"Total area: {env_data.get('landslide_area_ha', 0)} ha").font = D_FONT
    r += 1
    ws.cell(r, 1, "Tree cover loss:").font = D_BOLD
    ws.cell(r, 2, env_data.get("tree_loss_count", 0)).font = D_FONT
    ws.cell(r, 3, f"Total area: {env_data.get('tree_loss_area_ha', 0)} ha").font = D_FONT
    r += 1
    ws.cell(r, 1, "Transport damage:").font = D_BOLD
    ws.cell(r, 2, f"{transport_data.get('count', 0)} segments").font = D_FONT
    ws.cell(r, 3,
            f"Total length: {transport_data.get('total_length_m', 0) / 1000:.1f} km"
            ).font = D_FONT

    # ── Comparison table ──
    r += 2
    table_start = r
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Main/Outer",
        # IDA
        "IDA Recs", "IDA Pop",
        "IDA OK", "IDA Minor", "IDA Major", "IDA Destroyed",
        # Copernicus
        "Cop Total", "Cop Destroyed", "Cop Damaged", "Cop Possibly",
        # WFP
        "WFP Total", "WFP Likely Dmg", "WFP Possibly Dmg",
        "WFP Undamaged", "WFP Avg Score",
        # Meta
        "Confidence",
    ]
    ncols = len(headers)
    hdr_row(ws, headers, table_start)

    for i, row in enumerate(tri_rows, 1):
        rn = table_start + i
        conf = row.get("confidence", "")
        fnt = D_FONT

        ws.cell(rn, 1, row["pcode"]).font = fnt
        ws.cell(rn, 2, row["municipality"]).font = fnt
        ws.cell(rn, 3, row.get("region", "")).font = fnt
        ws.cell(rn, 4, row.get("sub_group", "")).font = fnt
        ws.cell(rn, 5, row.get("main_outer", "")).font = fnt
        ws.cell(rn, 6, row["ida_records"]).font = fnt
        ws.cell(rn, 7, row["ida_pop"]).font = fnt
        ws.cell(rn, 8, row.get("ida_h_ok", 0)).font = fnt
        ws.cell(rn, 9, row.get("ida_h_minor", 0)).font = fnt
        ws.cell(rn, 10, row.get("ida_h_major", 0)).font = fnt
        ws.cell(rn, 11, row["ida_destroyed"]).font = fnt
        ws.cell(rn, 12, row["cop_total"]).font = fnt
        ws.cell(rn, 13, row["cop_destroyed"]).font = fnt
        ws.cell(rn, 14, row["cop_damaged"]).font = fnt
        ws.cell(rn, 15, row["cop_possibly"]).font = fnt
        ws.cell(rn, 16, row["wfp_total"]).font = fnt
        ws.cell(rn, 17, row["wfp_likely_damaged"]).font = fnt
        ws.cell(rn, 18, row["wfp_possibly_damaged"]).font = fnt
        ws.cell(rn, 19, row["wfp_undamaged"]).font = fnt
        ws.cell(rn, 20, row["wfp_avg_score"]).font = fnt
        ws.cell(rn, 21, conf.title() if conf else "").font = fnt

        # Highlight rows with all three sources
        if row["ida_records"] > 0 and row["cop_total"] > 0 and row["wfp_total"] > 0:
            for ci in range(1, ncols + 1):
                ws.cell(rn, ci).fill = BLU_FILL
        elif conf == "low":
            for ci in range(1, ncols + 1):
                ws.cell(rn, ci).fill = GRY_FILL

    # Column widths
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 18
    for col_letter in "CDE":
        ws.column_dimensions[col_letter].width = 14
    for ci in range(6, ncols + 1):
        from openpyxl.utils import get_column_letter
        ws.column_dimensions[get_column_letter(ci)].width = 14

    # Methodology
    n_rows = len(tri_rows)
    nr = table_start + n_rows + 3
    ws.cell(nr, 1, "Methodology Notes").font = SUB_FONT
    notes = [
        "Copernicus EMS (EMSR872): Post-event damage assessment via "
        "photo-interpretation of high-resolution satellite imagery. "
        "Activation requested by DG ECHO for wind damage, landslides "
        "and flash floods in Chuuk State.",
        "WFP / Vantor: AI-based zero-shot damage classification from "
        "30cm Vantor satellite imagery. Damage score 0-1 per building; "
        "thresholds: >=0.70 = Likely Damaged, 0.50-0.69 = Possibly "
        "Damaged, <0.50 = Likely Undamaged.",
        "IDA: Self-reported field assessment via KoBo Toolbox (IOM).",
        "Environmental damage (landslides, tree cover loss, transport) "
        "from Copernicus EMS observed area and transport damage layers. "
        "These are area/line features not directly comparable to "
        "building-level damage but indicate broader hazard impact.",
        "Blue-highlighted rows have data from all three sources, "
        "providing the strongest triangulation evidence.",
        "Spatial join: satellite points matched to ADM2 boundaries. "
        "Unmatched coastal/reef points excluded from municipality totals.",
    ]
    for j, note in enumerate(notes, 1):
        ws.cell(nr + j, 1, f"{j}. {note}").font = D_FONT
