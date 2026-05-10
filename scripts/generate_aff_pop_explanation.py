"""Generate explanation document: NDMO vs IDA Affected Population — TC Maila.

Produces a Word document explaining the relationship between NDMO's 150K figure
and the IDA ward-level severity estimates.

Usage:
    python scripts/generate_aff_pop_explanation.py

Output:
    output/maila-slb/aff-pop/Affected_Population_IDA_vs_NDMO_Explanation.docx
"""

import sys
from pathlib import Path
from datetime import date

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from docx import Document
from docx.shared import Pt, Cm, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from affected_pop_maila.core import compute_all_scenarios, SCENARIO_ORDER
from affected_pop_maila.coverage_gap import compute_coverage_gap, compute_combined_estimate
from affected_pop_maila.population_baseline import get_province_pop, WARD_PROVINCE

BASE = Path(__file__).resolve().parent.parent
OUT_DIR = BASE / "output" / "maila-slb" / "aff-pop"


def set_cell(cell, text, bold=False, size=9, align="left"):
    """Set cell text with formatting."""
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(str(text))
    run.font.size = Pt(size)
    run.bold = bold
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def add_table(doc, headers, rows_data, col_widths=None):
    """Add a formatted table to the document."""
    table = doc.add_table(rows=1 + len(rows_data), cols=len(headers))
    table.style = "Light Shading Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Header row
    for i, h in enumerate(headers):
        set_cell(table.rows[0].cells[i], h, bold=True, size=9, align="center")

    # Data rows
    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            align = "right" if c_idx > 0 and isinstance(val, (int, float)) else "left"
            text = f"{val:,.0f}" if isinstance(val, (int, float)) and val > 100 else str(val)
            set_cell(table.rows[r_idx + 1].cells[c_idx], text, size=9, align=align)

    return table


def generate():
    print("Loading data...")
    rows, results = compute_all_scenarios()
    gap = compute_coverage_gap()
    combined = compute_combined_estimate(results)
    summary = gap["coverage_summary"]

    # Province ward counts
    ward_counts = {}
    for w, p in WARD_PROVINCE.items():
        ward_counts.setdefault(p, 0)
        ward_counts[p] += 1

    doc = Document()

    # ── Title ──
    title = doc.add_heading(
        "TC Maila — Affected Population Estimate: Methodology Explanation", level=1
    )
    subtitle = doc.add_paragraph()
    subtitle.add_run("NDMO vs IDA Approach — Clarification Note").bold = True
    subtitle.add_run(f"\nDate: {date.today().strftime('%d %B %Y')}")
    subtitle.add_run("\nPrepared for: OCHA Pacific / NDMO Solomon Islands")

    # ── Section 1: Summary ──
    doc.add_heading("1. Summary", level=2)
    doc.add_paragraph(
        "This note clarifies the relationship between two affected population figures "
        "circulating for TC Maila in Solomon Islands:"
    )
    doc.add_paragraph(
        "NDMO's ~150,000 figure — the estimated total population of the two "
        "State of Disaster provinces (Western and Choiseul).",
        style="List Bullet"
    )
    doc.add_paragraph(
        "IDA-derived estimates (23,794–33,014) — severity-weighted affected population "
        "from the 15 wards where NDMO field teams conducted Initial Damage Assessments.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "These figures are complementary, not contradictory. The 150K represents "
        "geographic exposure (total population in disaster-declared areas). The IDA "
        "provides the severity evidence needed to understand how badly people are "
        "affected and where to prioritise. The report's Coverage Gap Analysis bridges "
        "both by combining IDA evidence with the 150K reference for unassessed areas."
    )

    # ── Section 2: NDMO 150K ──
    doc.add_heading("2. NDMO's 150,000 Figure", level=2)
    doc.add_paragraph(
        "The NDMO affected population figure of approximately 150,000 represents the "
        "estimated total population of the two provinces declared under a State of Disaster: "
        "Western Province and Choiseul Province."
    )

    west_pop = get_province_pop("Western", 2026)
    choi_pop = get_province_pop("Choiseul", 2026)
    add_table(doc,
        ["Province", "2019 Census", "2026 Projection", "Status"],
        [
            ["Western", 94106, west_pop, "State of Disaster"],
            ["Choiseul", 30775, choi_pop, "State of Disaster"],
            ["Total", 124881, west_pop + choi_pop, ""],
        ]
    )

    doc.add_paragraph()
    doc.add_paragraph(
        f"The combined 2026 projection of {west_pop + choi_pop:,} closely matches "
        f"NDMO's 150,000 figure (difference of ~{150000 - (west_pop + choi_pop):,}, "
        "likely due to different growth assumptions or rounding)."
    )
    doc.add_paragraph(
        "This is a geographic exposure estimate: it counts everyone living in the "
        "declared disaster area, regardless of individual impact level. It is appropriate "
        "for government declarations, initial resource mobilisation, and high-level "
        "planning envelopes."
    )

    # ── Section 3: IDA Coverage ──
    doc.add_heading("3. What the IDA Covers", level=2)
    doc.add_paragraph(
        "The NDMO IDA field assessment reached 15 wards across 3 provinces. It "
        "provides ward-level, 6-pillar severity classification (Housing, Services, "
        "Food, Health, Infrastructure, Mortality) — scored 1–5 per the JIAF framework."
    )

    ida_table_data = []
    for prov in ["Choiseul", "Western", "Rennell-Bell"]:
        prov_wards = sum(1 for r in rows if r.get("province", r.get("adm1_name", "")) == prov)
        prov_pop = sum(int(r["population_assessed"]) for r in rows
                       if r.get("province", r.get("adm1_name", "")) == prov)
        total_wards = ward_counts.get(prov, 0)
        prov_total_pop = get_province_pop(prov, 2026)
        coverage = round(prov_pop / prov_total_pop * 100, 1) if prov_total_pop else 0
        ida_table_data.append([
            prov, total_wards, prov_wards, prov_total_pop, prov_pop,
            f"{coverage}%"
        ])

    total_assessed = sum(int(r["population_assessed"]) for r in rows)
    total_all_wards = sum(ward_counts.get(p, 0) for p in ["Choiseul", "Western", "Rennell-Bell"])
    total_prov_pop = sum(get_province_pop(p, 2026) for p in ["Choiseul", "Western", "Rennell-Bell"])
    ida_table_data.append([
        "Total", total_all_wards, 15, total_prov_pop, total_assessed,
        f"{round(total_assessed / total_prov_pop * 100, 1)}%"
    ])

    add_table(doc,
        ["Province", "Total Wards", "Wards Assessed", "Province Pop 2026",
         "Pop Assessed", "Coverage"],
        ida_table_data
    )

    doc.add_paragraph()
    doc.add_heading("Ward-Level Detail", level=3)

    ward_data = []
    for r in sorted(rows, key=lambda x: (-int(x["severity_phase"]),
                                          x.get("province", ""))):
        ward_data.append([
            r.get("ward", r.get("adm3_name", "")),
            r.get("province", r.get("adm1_name", "")),
            f"Phase {r['severity_phase']}",
            int(r["population_assessed"]),
        ])

    add_table(doc,
        ["Ward", "Province", "Severity", "Pop Assessed"],
        ward_data
    )

    # ── Section 4: Scenario Results ──
    doc.add_heading("4. IDA Scenario Estimates (Assessed Areas Only)", level=2)
    doc.add_paragraph(
        "The following scenarios apply severity-weighted fractions to the 33,687 "
        "assessed population. A minimum threshold ensures the affected count is never "
        "less than the directly observed housing damage."
    )

    scenario_data = []
    for name in SCENARIO_ORDER:
        r = results[name]
        pct = round(r["affected_total"] / r["total_pop"] * 100, 1)
        scenario_data.append([name, r["affected_total"], f"{pct}%"])

    add_table(doc,
        ["Scenario", "Affected Population", "% of Assessed"],
        scenario_data
    )

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.add_run("Recommended reporting figure: ").bold = True
    ub = results["Severity – Upper Bound"]
    p.add_run(
        f"Severity – Upper Bound = {ub['affected_total']:,} "
        f"({round(ub['affected_total'] / ub['total_pop'] * 100, 1)}% of assessed population)."
    )

    # ── Section 5: Combined Estimates ──
    doc.add_heading("5. Combined Estimates (IDA + SDR Gap = 150K Reference)", level=2)
    doc.add_paragraph(
        "The Coverage Gap Analysis bridges IDA evidence to the NDMO 150K figure. "
        "For provinces not covered by IDA (Isabel, Guadalcanal, Central), the gap "
        "between IDA-derived affected and the 150K total is distributed proportionally "
        "by province population."
    )

    combined_data = []
    for name in SCENARIO_ORDER:
        c = combined[name]
        combined_data.append([
            name, c["ida_affected"], c["sdr_gap_affected"], c["combined_total"]
        ])

    add_table(doc,
        ["Scenario", "IDA Affected", "SDR Gap Estimate", "Combined Total"],
        combined_data
    )

    doc.add_paragraph()
    doc.add_paragraph(
        "The combined estimate always totals approximately 150,000 — matching the "
        "NDMO reference. What changes between scenarios is the split: more people "
        "attributed to evidence-based IDA severity (assessed areas) vs proportional "
        "estimation (gap areas)."
    )

    # Province breakdown
    doc.add_heading("Province Breakdown (Upper Bound Scenario)", level=3)
    ub_combined = combined["Severity – Upper Bound"]
    prov_data = []
    for prov, d in ub_combined["province_breakdown"].items():
        prov_data.append([prov, d["affected"], d["source"], d["method"]])

    add_table(doc,
        ["Province", "Affected", "Data Source", "Method"],
        prov_data
    )

    # ── Section 6: Key Distinction ──
    doc.add_heading("6. Key Distinction", level=2)

    add_table(doc,
        ["", "NDMO 150K", "IDA Analysis"],
        [
            ["Question answered",
             "How many people live in disaster-affected areas?",
             "How many people are experiencing humanitarian impact, and at what severity?"],
            ["Basis", "Province population totals",
             "Field-assessed severity per ward (6-pillar JIAF framework)"],
            ["Precision", "Province-level (2 provinces)",
             "Ward-level (15 wards, severity-scored)"],
            ["Use case",
             "Planning envelope, resource mobilisation, government declarations",
             "Targeting, prioritisation, sectoral response planning"],
            ["Limitation",
             "Assumes everyone in the province is equally affected",
             "Covers only 22% of province populations so far"],
        ]
    )

    # ── Section 7: Future — Full IDA Coverage ──
    doc.add_heading("7. Path Forward: Full Ward Coverage", level=2)
    doc.add_paragraph(
        "The current approach uses IDA evidence for assessed wards and fills the "
        "gap with proportional estimates from SDR reporting. This is a practical "
        "interim approach while IDA coverage remains partial."
    )

    doc.add_heading("When all wards are assessed:", level=3)
    doc.add_paragraph(
        "Once NDMO IDA teams complete assessments across all wards in the affected "
        "provinces, the system can transition to a fully evidence-based model:",
        style="List Bullet"
    )
    doc.add_paragraph(
        "Every ward will have a severity phase (1–5) based on direct field observation.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "The scenario engine will apply severity fractions to actual assessed populations "
        "across all wards — no proportional gap-filling needed.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "The affected population estimate will be entirely bottom-up, evidence-based, "
        "and ward-level precise.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "The housing damage threshold (minimum floor) will apply everywhere, ensuring "
        "people with directly observed damage are always counted.",
        style="List Bullet"
    )

    doc.add_paragraph()
    doc.add_paragraph(
        "At that point, the IDA-derived figures would replace the NDMO 150K as the "
        "primary affected population estimate, because they would cover the same "
        "geographic scope but with ward-level severity precision rather than a uniform "
        "province-wide assumption."
    )

    doc.add_heading("Current status and recommendation:", level=3)

    add_table(doc,
        ["Coverage Stage", "Approach", "Status"],
        [
            ["Partial (current: 15/50 wards)",
             "IDA severity for assessed wards + SDR proportional for gap",
             "Active — produces combined 150K estimate"],
            ["Full (target: all wards assessed)",
             "IDA severity for all wards — no gap-filling needed",
             "Pending NDMO field completion"],
        ]
    )

    doc.add_paragraph()
    doc.add_paragraph(
        "Recommendation: Continue using the combined IDA + SDR approach for current "
        "reporting. As additional IDA ward assessments become available, re-run the "
        "pipeline to progressively replace proportional estimates with evidence-based "
        "figures. Once all wards in the State of Disaster provinces are assessed, the "
        "SDR gap component drops to zero and the IDA estimate stands alone."
    )

    # ── Section 8: Running the Pipeline ──
    doc.add_heading("8. How to Update", level=2)
    doc.add_paragraph(
        "When new IDA ward assessments are completed and uploaded to KoBo:"
    )
    doc.add_paragraph("1. Download latest data:", style="List Number")
    p = doc.add_paragraph(style="No Spacing")
    p.add_run("    python scripts/download_kobo.py").font.size = Pt(9)
    doc.add_paragraph("2. Re-run severity analysis:", style="List Number")
    p = doc.add_paragraph(style="No Spacing")
    p.add_run("    python scripts/analyze_ida_maila.py").font.size = Pt(9)
    doc.add_paragraph("3. Re-run affected population scenarios:", style="List Number")
    p = doc.add_paragraph(style="No Spacing")
    p.add_run("    python scripts/affected_pop_analysis_maila.py").font.size = Pt(9)
    doc.add_paragraph(
        "The Coverage Gap Analysis will automatically recalculate — as more wards "
        "enter the IDA data, the 'SDR gap estimate' column shrinks and the "
        "'IDA affected' column grows, while combined totals remain anchored to 150K "
        "until full coverage is achieved."
    )

    # ── Footer ──
    doc.add_paragraph()
    doc.add_paragraph("—" * 40)
    footer = doc.add_paragraph()
    footer.add_run("Prepared by: ").bold = True
    footer.add_run("A&A Cell, OCHA Pacific")
    footer.add_run(f"\nDate: {date.today().strftime('%d %B %Y')}")
    footer.add_run("\nData sources: NDMO IDA (KoBo), OCHA PHT SitReps, "
                   "2019 Solomon Islands Census (SINSO), COD-AB (HDX)")

    # ── Save ──
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "Affected_Population_IDA_vs_NDMO_Explanation.docx"
    doc.save(str(out_path))
    print(f"\nSaved: {out_path}")
    return out_path


if __name__ == "__main__":
    generate()
