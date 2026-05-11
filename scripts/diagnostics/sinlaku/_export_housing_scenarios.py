"""Generate housing baseline scenario comparison — Excel + Word outputs.

Compares severity scoring using three denominators:
  1. IDA (current) — self-reported h_ok + damaged totals
  2. OSM — OpenStreetMap building footprints per municipality
  3. Census HH — FSM 2023 Census population / avg household size (4.5)

Output:
  output/sinlaku-fsm/Housing_Baseline_Scenarios.xlsx
  output/sinlaku-fsm/Housing_Baseline_Scenarios.docx
"""
import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ida.core import load_ida, si, load_pcodes, match_pc
from ida.corrections import apply_corrections

BASE = Path(__file__).resolve().parent.parent

_CEST = timezone(timedelta(hours=2))
_TS = datetime.now(_CEST).strftime("%d%m%Y-%Hh%MCEST")

OUT_DIR = BASE / "output" / "sinlaku-fsm"
OUT_XLSX = OUT_DIR / "Housing_Baseline_Scenarios.xlsx"
OUT_DOCX = OUT_DIR / "Housing_Baseline_Scenarios.docx"

AVG_HH_SIZE = 4.5

# Severity thresholds (Housing pillar: pct_destroyed_plus_major)
def phase(pct):
    if pct >= 90: return 5
    if pct >= 60: return 4
    if pct >= 30: return 3
    if pct > 0: return 2
    return 1

PHASE_LABELS = {
    5: "Phase 5 – Extreme",
    4: "Phase 4 – High",
    3: "Phase 3 – Moderate",
    2: "Phase 2 – Low",
    1: "Phase 1 – Minimal",
}


def load_data():
    """Load all data sources and build comparison table."""
    import geopandas as gpd

    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()

    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]
        r["pcode"] = info["pcode"] if info else ""
        r["region"] = info.get("region", "") if info else ""
        r["sub_group"] = info.get("sub_group", "") if info else ""

    # IDA aggregation
    ida_h = defaultdict(lambda: {
        "h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0, "n": 0,
        "pcode": "", "region": "", "sub_group": ""
    })
    for r in sinlaku:
        m = r.get("official", r["municipality"])
        ida_h[m]["h_ok"] += si(r["h_ok"]) or 0
        ida_h[m]["h_min"] += si(r["h_minor"]) or 0
        ida_h[m]["h_maj"] += si(r["h_major"]) or 0
        ida_h[m]["h_dst"] += si(r["h_destroyed"]) or 0
        ida_h[m]["n"] += 1
        if not ida_h[m]["pcode"]:
            ida_h[m]["pcode"] = r.get("pcode", "")
            ida_h[m]["region"] = r.get("region", "")
            ida_h[m]["sub_group"] = r.get("sub_group", "")

    # OSM buildings (all FSM states)
    gdf = gpd.read_file(str(
        BASE / "data/baseline/buildings/fsm_bldg_bld_py_s0_openstreetmap_pp_buildings.shp"))
    osm_counts = gdf.groupby("ADM2_EN").size().to_dict()

    # Census 2023 population (all FSM states)
    pop_data = {}
    with open(BASE / "data/boundaries/fsm/fsm_population_adm2.csv", "r",
              encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pop_data[row["adm2_Name"].strip()] = int(row.get("T_TL_2023") or 0)

    # Build comparison rows
    rows = []
    for m in sorted(ida_h.keys()):
        h = ida_h[m]
        ida_total = h["h_ok"] + h["h_min"] + h["h_maj"] + h["h_dst"]
        ida_dmg_all = h["h_min"] + h["h_maj"] + h["h_dst"]
        ida_dmg_sev = h["h_dst"] + h["h_maj"]  # destroyed+major for severity
        if ida_total == 0:
            continue

        osm = osm_counts.get(m, 0)
        pop = pop_data.get(m, 0)
        hh_est = round(pop / AVG_HH_SIZE) if pop else 0

        # Percentages — destroyed+major (severity indicator)
        ida_pct = ida_dmg_sev / ida_total * 100
        osm_pct = ida_dmg_sev / osm * 100 if osm else None
        hh_pct = ida_dmg_sev / hh_est * 100 if hh_est else None

        # Phases
        ida_ph = phase(ida_pct)
        osm_ph = phase(osm_pct) if osm_pct is not None else None
        hh_ph = phase(hh_pct) if hh_pct is not None else None

        # Reliability flag
        if osm:
            ratio = ida_total / osm
            if ratio > 1.3:
                reliability = "Over-reported"
            elif ratio < 0.3:
                reliability = "Under-coverage"
            elif ratio < 0.7:
                reliability = "Partial coverage"
            else:
                reliability = "Plausible"
        else:
            reliability = "No OSM data"

        # Tiered baseline (recommended): use best available denominator
        # - Plausible (0.7–1.3×): use IDA total (validated by OSM)
        # - Over-reported (>1.3×): use OSM as denominator
        # - Under-coverage/Partial (<0.7×): use OSM as denominator (IDA incomplete)
        # - No OSM data: use Census HH estimate
        if reliability == "Plausible":
            tiered_denom = ida_total
            tiered_source = "IDA (OSM-validated)"
        elif osm:
            tiered_denom = osm
            tiered_source = "OSM (IDA unreliable)"
        elif hh_est:
            tiered_denom = hh_est
            tiered_source = "Census HH"
        else:
            tiered_denom = ida_total
            tiered_source = "IDA (no alternative)"

        tiered_pct = ida_dmg_sev / tiered_denom * 100 if tiered_denom else 0
        tiered_ph = phase(tiered_pct)

        rows.append({
            "pcode": h["pcode"],
            "municipality": m,
            "region": h["region"],
            "sub_group": h["sub_group"],
            "ida_records": h["n"],
            "h_ok": h["h_ok"],
            "h_minor": h["h_min"],
            "h_major": h["h_maj"],
            "h_destroyed": h["h_dst"],
            "ida_total": ida_total,
            "ida_damaged": ida_dmg_all,
            "ida_dmg_sev": ida_dmg_sev,
            "osm_buildings": osm,
            "pop_2023": pop,
            "hh_estimate": hh_est,
            "ida_pct": round(ida_pct, 1),
            "osm_pct": round(osm_pct, 1) if osm_pct is not None else None,
            "hh_pct": round(hh_pct, 1) if hh_pct is not None else None,
            "tiered_pct": round(tiered_pct, 1),
            "tiered_phase": tiered_ph,
            "tiered_source": tiered_source,
            "ida_phase": ida_ph,
            "osm_phase": osm_ph,
            "hh_phase": hh_ph,
            "phase_differs": (ida_ph != osm_ph if osm_ph else False) or
                            (ida_ph != hh_ph if hh_ph else False),
            "reliability": reliability,
            "ida_osm_ratio": round(ida_total / osm, 2) if osm else None,
        })

    return rows


def write_excel(rows):
    """Write scenario comparison Excel workbook."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()

    # ── Sheet 1: Scenario Comparison ──
    ws = wb.active
    ws.title = "Scenario Comparison"
    ws.sheet_properties.tabColor = "2F5496"

    title_font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    hdr_font = Font(name="Calibri", bold=True, size=10, color="FFFFFF")
    hdr_fill = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
    d_font = Font(name="Calibri", size=10)
    red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    yel_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    grn_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    orn_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")

    ph_fills = {
        5: PatternFill(start_color="E65100", end_color="E65100", fill_type="solid"),
        4: PatternFill(start_color="FF8A65", end_color="FF8A65", fill_type="solid"),
        3: PatternFill(start_color="FFB74D", end_color="FFB74D", fill_type="solid"),
        2: PatternFill(start_color="FFF9C4", end_color="FFF9C4", fill_type="solid"),
        1: PatternFill(start_color="C8E6C9", end_color="C8E6C9", fill_type="solid"),
    }

    ws.cell(1, 1, "Housing Baseline Scenario Comparison — Typhoon Sinlaku (FSM)").font = title_font
    ws.cell(2, 1, f"Generated: {_TS} | Indicator: pct_destroyed_plus_major | "
            "Thresholds: Ph5≥90%, Ph4≥60%, Ph3≥30%, Ph2>0%").font = Font(
                name="Calibri", size=9, italic=True)

    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "IDA Records",
        "Houses OK", "Minor", "Major", "Destroyed",
        "IDA Total", "OSM Buildings", "Census HH Est.",
        "IDA % Dmg", "OSM % Dmg", "HH % Dmg", "Tiered % Dmg",
        "CURRENT SEVERITY (IDA)", "OSM Scenario", "HH Scenario",
        "RECOMMENDED (Tiered)", "Tiered Source",
        "Reliability", "IDA/OSM Ratio",
    ]
    for ci, h in enumerate(headers, 1):
        c = ws.cell(4, ci, h)
        c.font = hdr_font
        c.fill = hdr_fill
        c.alignment = Alignment(horizontal="center", wrap_text=True)

    for ri, row in enumerate(rows, 5):
        ws.cell(ri, 1, row["pcode"]).font = d_font
        ws.cell(ri, 2, row["municipality"]).font = d_font
        ws.cell(ri, 3, row["region"]).font = d_font
        ws.cell(ri, 4, row["sub_group"]).font = d_font
        ws.cell(ri, 5, row["ida_records"]).font = d_font
        ws.cell(ri, 6, row["h_ok"]).font = d_font
        ws.cell(ri, 7, row["h_minor"]).font = d_font
        ws.cell(ri, 8, row["h_major"]).font = d_font
        ws.cell(ri, 9, row["h_destroyed"]).font = d_font
        ws.cell(ri, 10, row["ida_total"]).font = d_font
        ws.cell(ri, 11, row["osm_buildings"] or "N/A").font = d_font
        ws.cell(ri, 12, row["hh_estimate"] or "N/A").font = d_font

        # Percentages
        ws.cell(ri, 13, row["ida_pct"]).font = d_font
        ws.cell(ri, 14, row["osm_pct"] if row["osm_pct"] is not None else "N/A").font = d_font
        ws.cell(ri, 15, row["hh_pct"] if row["hh_pct"] is not None else "N/A").font = d_font
        ws.cell(ri, 16, row["tiered_pct"]).font = d_font

        # CURRENT IDA Phase — prominent
        ida_ph = row["ida_phase"]
        c = ws.cell(ri, 17, f"Phase {ida_ph}")
        c.font = Font(name="Calibri", size=11, bold=True)
        c.fill = ph_fills.get(ida_ph, grn_fill)
        c.alignment = Alignment(horizontal="center")

        # OSM Scenario — show as delta from IDA
        osm_ph = row["osm_phase"]
        if osm_ph is not None:
            diff_osm = osm_ph - ida_ph
            if diff_osm == 0:
                label = "No change"
                c = ws.cell(ri, 18, label)
                c.font = d_font
            else:
                label = f"Ph{osm_ph} ({'+' if diff_osm > 0 else ''}{diff_osm})"
                c = ws.cell(ri, 18, label)
                c.font = Font(name="Calibri", size=10, bold=True)
                if diff_osm > 0:
                    c.fill = red_fill
                else:
                    c.fill = grn_fill
        else:
            ws.cell(ri, 18, "N/A").font = d_font

        # HH Scenario — show as delta from IDA
        hh_ph = row["hh_phase"]
        if hh_ph is not None:
            diff_hh = hh_ph - ida_ph
            if diff_hh == 0:
                label = "No change"
                c = ws.cell(ri, 19, label)
                c.font = d_font
            else:
                label = f"Ph{hh_ph} ({'+' if diff_hh > 0 else ''}{diff_hh})"
                c = ws.cell(ri, 19, label)
                c.font = Font(name="Calibri", size=10, bold=True)
                if diff_hh > 0:
                    c.fill = red_fill
                else:
                    c.fill = grn_fill
        else:
            ws.cell(ri, 19, "N/A").font = d_font

        # RECOMMENDED (Tiered) — prominent with delta
        tiered_ph = row["tiered_phase"]
        diff_tiered = tiered_ph - ida_ph
        if diff_tiered == 0:
            label = f"Phase {tiered_ph} (No change)"
        else:
            label = f"Phase {tiered_ph} ({'+' if diff_tiered > 0 else ''}{diff_tiered})"
        c = ws.cell(ri, 20, label)
        c.font = Font(name="Calibri", size=11, bold=True)
        c.fill = ph_fills.get(tiered_ph, grn_fill)
        c.alignment = Alignment(horizontal="center")

        # Tiered Source
        ws.cell(ri, 21, row["tiered_source"]).font = d_font

        # Reliability
        c = ws.cell(ri, 22, row["reliability"])
        c.font = d_font
        if row["reliability"] == "Over-reported":
            c.fill = red_fill
        elif row["reliability"] == "Under-coverage":
            c.fill = yel_fill
        elif row["reliability"] == "Plausible":
            c.fill = grn_fill

        # Ratio
        ws.cell(ri, 23, row["ida_osm_ratio"] if row["ida_osm_ratio"] else "N/A").font = d_font

    # Auto-width
    for ci in range(1, len(headers) + 1):
        mx = max(len(str(ws.cell(r, ci).value or "")) for r in range(4, len(rows) + 5))
        mx = max(mx, len(headers[ci - 1]))
        ws.column_dimensions[get_column_letter(ci)].width = min(mx + 3, 22)

    # ── Sheet 2: Summary Statistics ──
    ws2 = wb.create_sheet("Summary")
    ws2.cell(1, 1, "Scenario Summary Statistics").font = title_font

    n_total = len(rows)
    n_differs = sum(1 for r in rows if r["phase_differs"])
    n_over = sum(1 for r in rows if r["reliability"] == "Over-reported")
    n_under = sum(1 for r in rows if r["reliability"] == "Under-coverage")
    n_plausible = sum(1 for r in rows if r["reliability"] == "Plausible")
    n_no_osm = sum(1 for r in rows if r["reliability"] == "No OSM data")

    stats = [
        ("Total municipalities with IDA data", n_total),
        ("Municipalities where phase DIFFERS across scenarios", n_differs),
        ("", ""),
        ("Reliability Assessment:", ""),
        ("  Plausible (IDA/OSM ratio 0.7–1.3)", n_plausible),
        ("  Over-reported (ratio > 1.3, h_ok likely unreliable)", n_over),
        ("  Under-coverage (ratio < 0.3, partial assessment)", n_under),
        ("  No OSM baseline available (outer islands)", n_no_osm),
        ("", ""),
        ("Methodology:", ""),
        ("  IDA denominator: h_ok + h_minor + h_major + h_destroyed", ""),
        ("  OSM denominator: OSM building footprint count per ADM2", ""),
        ("  Census HH denominator: Population 2023 Census / 4.5", ""),
        ("  Severity indicator: (h_destroyed + h_major) / denominator × 100", ""),
        ("  Phase thresholds: ≥90%=Ph5, ≥60%=Ph4, ≥30%=Ph3, >0%=Ph2", ""),
        ("", ""),
        ("Recommendation:", ""),
        ("  Use OSM building count where available (ratio 0.7–1.3)", ""),
        ("  Fall back to Census HH for outer islands without OSM", ""),
        ("  Flag municipalities with ratio > 1.3 as 'h_ok unreliable'", ""),
    ]
    for ri, (label, val) in enumerate(stats, 3):
        ws2.cell(ri, 1, label).font = d_font
        if val != "":
            ws2.cell(ri, 2, val).font = d_font

    # ── Sheet 3: Phase Change Detail ──
    ws3 = wb.create_sheet("Phase Changes")
    ws3.cell(1, 1, "Municipalities with Severity Phase Change by Scenario").font = title_font

    h3 = ["Municipality", "IDA Phase", "OSM Phase", "HH Phase",
           "IDA→OSM Change", "IDA→HH Change", "Reliability"]
    for ci, h in enumerate(h3, 1):
        c = ws3.cell(3, ci, h)
        c.font = hdr_font
        c.fill = hdr_fill

    ri = 4
    for row in rows:
        if not row["phase_differs"]:
            continue
        ws3.cell(ri, 1, row["municipality"]).font = d_font
        ws3.cell(ri, 2, f"Phase {row['ida_phase']}").font = d_font
        ws3.cell(ri, 3, f"Phase {row['osm_phase']}" if row["osm_phase"] else "N/A").font = d_font
        ws3.cell(ri, 4, f"Phase {row['hh_phase']}" if row["hh_phase"] else "N/A").font = d_font

        # Change direction
        if row["osm_phase"] is not None:
            diff_osm = row["osm_phase"] - row["ida_phase"]
            ws3.cell(ri, 5, f"{'+' if diff_osm > 0 else ''}{diff_osm}").font = d_font
            if diff_osm > 0:
                ws3.cell(ri, 5).fill = red_fill
            elif diff_osm < 0:
                ws3.cell(ri, 5).fill = grn_fill
        else:
            ws3.cell(ri, 5, "N/A").font = d_font

        if row["hh_phase"] is not None:
            diff_hh = row["hh_phase"] - row["ida_phase"]
            ws3.cell(ri, 6, f"{'+' if diff_hh > 0 else ''}{diff_hh}").font = d_font
            if diff_hh > 0:
                ws3.cell(ri, 6).fill = red_fill
            elif diff_hh < 0:
                ws3.cell(ri, 6).fill = grn_fill
        else:
            ws3.cell(ri, 6, "N/A").font = d_font

        ws3.cell(ri, 7, row["reliability"]).font = d_font
        ri += 1

    for ci in range(1, 8):
        ws3.column_dimensions[get_column_letter(ci)].width = 18

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"  Excel: {OUT_XLSX}")


def write_docx(rows):
    """Write scenario comparison Word document."""
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml.ns import qn

    doc = Document()

    # Page setup
    section = doc.sections[0]
    section.page_width = Cm(29.7)  # A4 landscape
    section.page_height = Cm(21.0)
    section.left_margin = Cm(1.5)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(1.5)
    section.bottom_margin = Cm(1.5)

    # Title
    title = doc.add_heading("Housing Baseline Scenario Comparison", level=1)
    title.runs[0].font.color.rgb = RGBColor(0x2F, 0x54, 0x96)

    doc.add_paragraph(
        f"Typhoon Sinlaku — Chuuk & Yap States, FSM | Generated: {_TS}"
    ).runs[0].font.size = Pt(9)

    # Context paragraph
    doc.add_heading("Background", level=2)
    doc.add_paragraph(
        "IOM has flagged that 'Houses OK' data from IDA field assessments is unreliable. "
        "Enumerators did not consistently report undamaged houses, making percentage-based "
        "damage calculations questionable when using IDA self-reported totals as the denominator. "
        "This document compares severity phase outcomes using three alternative denominators."
    )

    # Methodology
    doc.add_heading("Methodology", level=2)
    doc.add_paragraph(
        "Severity Indicator: pct_destroyed_plus_major = "
        "(houses_destroyed + houses_major) / total_housing_stock × 100"
    )
    doc.add_paragraph("Phase thresholds (Housing pillar, 25% overall weight):")
    for ph, threshold in [(5, "≥90%"), (4, "≥60%"), (3, "≥30%"), (2, ">0%"), (1, "0%")]:
        doc.add_paragraph(f"  {PHASE_LABELS[ph]}: {threshold}", style="List Bullet")

    doc.add_heading("Denominator Sources", level=3)
    items = [
        ("Scenario A — IDA (current)", "Self-reported: h_ok + h_minor + h_major + h_destroyed. "
         "Limitation: h_ok is inconsistently reported by enumerators."),
        ("Scenario B — OSM Buildings", "OpenStreetMap building footprints spatially joined to ADM2 "
         "boundaries. 29,155 buildings across FSM. Includes all building types (residential + "
         "non-residential). Available for main islands only."),
        ("Scenario C — Census 2023 HH", "FSM 2023 Census population divided by average household "
         "size (4.5 persons). Provides estimated number of households as proxy for housing units. "
         "Available for all municipalities."),
        ("RECOMMENDED — Tiered Baseline", "Adopts a tiered approach: uses IDA total where "
         "OSM validates it (IDA/OSM ratio 0.7–1.3×), switches to OSM where IDA is unreliable "
         "(ratio >1.3× or <0.7×), and falls back to Census HH for outer islands without OSM data."),
    ]
    for title_text, desc in items:
        p = doc.add_paragraph()
        run = p.add_run(title_text + ": ")
        run.bold = True
        run.font.size = Pt(10)
        run2 = p.add_run(desc)
        run2.font.size = Pt(10)

    # Main comparison table
    doc.add_heading("Scenario Comparison by Municipality", level=2)

    headers = ["Municipality", "Destroyed", "Major", "IDA Total", "OSM Bldg",
               "HH Est.", "IDA %", "OSM %", "HH %",
               "CURRENT (IDA)", "OSM Scenario", "HH Scenario",
               "RECOMMENDED (Tiered)", "Tiered Source", "Reliability"]

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Header row
    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        for paragraph in hdr_cells[i].paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                run.bold = True
                run.font.size = Pt(8)

    # Data rows
    for row in rows:
        cells = table.add_row().cells
        cells[0].text = row["municipality"]
        cells[1].text = str(row["h_destroyed"])
        cells[2].text = str(row["h_major"])
        cells[3].text = str(row["ida_total"])
        cells[4].text = str(row["osm_buildings"]) if row["osm_buildings"] else "N/A"
        cells[5].text = str(row["hh_estimate"]) if row["hh_estimate"] else "N/A"
        cells[6].text = f"{row['ida_pct']:.1f}%"
        cells[7].text = f"{row['osm_pct']:.1f}%" if row["osm_pct"] is not None else "N/A"
        cells[8].text = f"{row['hh_pct']:.1f}%" if row["hh_pct"] is not None else "N/A"

        # CURRENT IDA Phase — prominent bold
        ida_ph = row["ida_phase"]
        cells[9].text = ""
        p = cells[9].paragraphs[0]
        run = p.add_run(f"Phase {ida_ph}")
        run.bold = True
        run.font.size = Pt(9)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # OSM Scenario — delta from IDA
        osm_ph = row["osm_phase"]
        if osm_ph is not None:
            diff_osm = osm_ph - ida_ph
            if diff_osm == 0:
                cells[10].text = "No change"
            else:
                cells[10].text = f"Ph{osm_ph} ({'+' if diff_osm > 0 else ''}{diff_osm})"
        else:
            cells[10].text = "N/A"

        # HH Scenario — delta from IDA
        hh_ph = row["hh_phase"]
        if hh_ph is not None:
            diff_hh = hh_ph - ida_ph
            if diff_hh == 0:
                cells[11].text = "No change"
            else:
                cells[11].text = f"Ph{hh_ph} ({'+' if diff_hh > 0 else ''}{diff_hh})"
        else:
            cells[11].text = "N/A"

        # RECOMMENDED (Tiered) — prominent bold with delta
        tiered_ph = row["tiered_phase"]
        diff_tiered = tiered_ph - ida_ph
        cells[12].text = ""
        p = cells[12].paragraphs[0]
        if diff_tiered == 0:
            run = p.add_run(f"Ph{tiered_ph} (No change)")
        else:
            run = p.add_run(f"Ph{tiered_ph} ({'+' if diff_tiered > 0 else ''}{diff_tiered})")
        run.bold = True
        run.font.size = Pt(9)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        cells[13].text = row["tiered_source"]
        cells[14].text = row["reliability"]

        for cell in cells:
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in paragraph.runs:
                    if not run.bold:
                        run.font.size = Pt(8)

    # Set column widths
    widths = [Cm(2.2), Cm(1.3), Cm(1.2), Cm(1.3), Cm(1.3), Cm(1.2),
              Cm(1.2), Cm(1.2), Cm(1.2), Cm(2.0), Cm(2.0), Cm(2.0),
              Cm(2.5), Cm(2.2), Cm(2.3)]
    for row_obj in table.rows:
        for idx, width in enumerate(widths):
            row_obj.cells[idx].width = width

    # Key findings
    doc.add_heading("Key Findings", level=2)

    n_differs = sum(1 for r in rows if r["phase_differs"])
    n_total = len(rows)
    n_over = sum(1 for r in rows if r["reliability"] == "Over-reported")

    findings = [
        f"{n_differs} of {n_total} municipalities ({n_differs/n_total*100:.0f}%) show "
        f"different severity phases depending on which denominator is used.",
        f"{n_over} municipalities have IDA totals exceeding OSM building counts "
        f"(ratio > 1.3×), indicating h_ok over-reporting.",
        "Where IDA total closely matches OSM (ratio 0.7–1.3×), the IDA denominator "
        "produces reliable severity scores.",
        "Outer islands without OSM coverage rely on Census HH estimate "
        "as the only available alternative denominator.",
    ]
    for f in findings:
        doc.add_paragraph(f, style="List Bullet")

    # Udot case study
    doc.add_heading("Case Study: Udot (CORR-001)*", level=2)
    doc.add_paragraph(
        "* Figures corrected per IOM request (CORR-001): original 655 destroyed "
        "revised to 130 destroyed + 525 undamaged, 0 minor/major."
    ).runs[0].font.italic = True
    udot = next((r for r in rows if r["municipality"] == "Udot"), None)
    if udot:
        doc.add_paragraph(
            f"After IOM correction: {udot['h_destroyed']} destroyed + {udot['h_major']} major "
            f"out of IDA total {udot['ida_total']}."
        )
        doc.add_paragraph(
            f"  • IDA denominator ({udot['ida_total']}): {udot['ida_pct']:.1f}% → "
            f"{PHASE_LABELS[udot['ida_phase']]}"
        )
        if udot["osm_pct"] is not None:
            doc.add_paragraph(
                f"  • OSM denominator ({udot['osm_buildings']}): {udot['osm_pct']:.1f}% → "
                f"{PHASE_LABELS[udot['osm_phase']]}"
            )
        if udot["hh_pct"] is not None:
            doc.add_paragraph(
                f"  • Census HH denominator ({udot['hh_estimate']}): {udot['hh_pct']:.1f}% → "
                f"{PHASE_LABELS[udot['hh_phase']]}"
            )
        doc.add_paragraph(
            f"IDA/OSM ratio = {udot['ida_osm_ratio']:.1f}× → IDA total ({udot['ida_total']}) "
            f"exceeds OSM ({udot['osm_buildings']}), suggesting corrected h_ok=525 still "
            "over-estimates undamaged count."
        )

    # Recommendations
    doc.add_heading("Recommendations", level=2)
    recs_text = [
        "Adopt a tiered baseline approach: use OSM buildings where IDA/OSM ratio is "
        "0.7–1.3× (plausible), flag as unreliable where ratio exceeds 1.3×.",
        "For outer islands without OSM data, use Census 2023 HH estimate as denominator.",
        "Consider requesting FSM Census 2023 housing unit counts (if available) for a "
        "more direct baseline than the pop/4.5 estimate.",
        "Continue applying IOM-validated corrections via post_kobo_corrections.json "
        "to override known data quality issues.",
        "Caveat all housing damage percentages in reporting with a note about baseline "
        "limitations.",
    ]
    for i, r in enumerate(recs_text, 1):
        doc.add_paragraph(f"{i}. {r}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"  Word:  {OUT_DOCX}")


def main():
    print("Loading data and computing scenarios...")
    rows = load_data()
    print(f"  {len(rows)} municipalities with IDA housing data")
    print()
    print("Writing outputs...")
    write_excel(rows)
    write_docx(rows)
    print("\nDone.")


if __name__ == "__main__":
    main()
