"""Export OCHA ROAP El Niño analysis report as branded Word document.

Assembles all analysis outputs into a professional DOCX report:
- ENSO state and forecast
- Country vulnerability rankings
- Priority country profiles with extracted evidence
- Sector-level findings
- Recommendations

Uses OCHA branding: Blue #009EDB, Roboto/Arial, A4 format.

Usage:
    python scripts/elnino/export_roap_report.py                    # Full report
    python scripts/elnino/export_roap_report.py --region roap      # ROAP-21 only
    python scripts/elnino/export_roap_report.py --draft            # Quick draft (no maps)

Outputs:
    output/elnino/asia-pacific/reports/OCHA_ROAP_ElNino_Analysis_2026.docx
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Mm, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import OUTPUT_DIR, REGIONS, ROAP_COUNTRIES

OUTPUT_DATA_DIR = OUTPUT_DIR / "asia-pacific" / "data"
REPORTS_DIR = OUTPUT_DIR / "asia-pacific" / "reports"

# OCHA branding
OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
OCHA_DARK = RGBColor(0x1A, 0x1A, 0x2E)
OCHA_GREY = RGBColor(0x4A, 0x4A, 0x4A)
OCHA_LIGHT_BLUE = RGBColor(0xE8, 0xF4, 0xFD)

# Priority colors
PRIORITY_COLORS = {
    "very_high": RGBColor(0xCC, 0x00, 0x00),
    "high": RGBColor(0xFF, 0x66, 0x00),
    "moderate": RGBColor(0xFF, 0xCC, 0x00),
    "low": RGBColor(0x33, 0x99, 0x33),
    "very_low": RGBColor(0x66, 0xCC, 0x66),
}


def load_analysis_data() -> dict:
    """Load all analysis outputs."""
    data = {}

    # ENSO analysis
    enso_path = OUTPUT_DATA_DIR / "enso_analysis.json"
    if enso_path.exists():
        with open(enso_path, "r", encoding="utf-8") as f:
            data["enso"] = json.load(f)

    # Country scores
    scores_path = OUTPUT_DATA_DIR / "country_scores.json"
    if scores_path.exists():
        with open(scores_path, "r", encoding="utf-8") as f:
            data["scores"] = json.load(f)

    # Fact store
    facts_path = OUTPUT_DATA_DIR / "fact_store.json"
    if facts_path.exists():
        with open(facts_path, "r", encoding="utf-8") as f:
            data["facts"] = json.load(f)

    # Graph-RAG (enhanced retrieval)
    try:
        from elnino.graph_rag import GraphRAG, GRAPH_RAG_PATH
        if GRAPH_RAG_PATH.exists():
            data["graph_rag"] = GraphRAG.load()
        elif facts_path.exists():
            rag = GraphRAG()
            rag.build()
            rag.save()
            data["graph_rag"] = rag
    except Exception:
        pass  # Graceful fallback — report works without graph

    return data


def set_cell_shading(cell, color_hex: str):
    """Set background color for a table cell."""
    shading = cell._element.get_or_add_tcPr()
    shading_elm = shading.makeelement(qn("w:shd"), {
        qn("w:val"): "clear",
        qn("w:color"): "auto",
        qn("w:fill"): color_hex,
    })
    shading.append(shading_elm)


def create_styled_document() -> Document:
    """Create a new Document with OCHA styling."""
    doc = Document()

    # Page setup — A4
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    # Modify styles
    style = doc.styles["Heading 1"]
    style.font.color.rgb = OCHA_BLUE
    style.font.size = Pt(20)
    style.font.bold = True
    style.font.name = "Arial"

    style = doc.styles["Heading 2"]
    style.font.color.rgb = OCHA_DARK
    style.font.size = Pt(14)
    style.font.bold = True
    style.font.name = "Arial"

    style = doc.styles["Heading 3"]
    style.font.color.rgb = OCHA_GREY
    style.font.size = Pt(12)
    style.font.bold = True
    style.font.name = "Arial"

    style = doc.styles["Normal"]
    style.font.size = Pt(10)
    style.font.name = "Arial"

    return doc


def add_title_page(doc: Document, data: dict):
    """Add report title page."""
    # Add empty paragraphs for spacing
    for _ in range(4):
        doc.add_paragraph()

    # Title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("El Niño / La Niña\nHumanitarian Impact Analysis")
    run.font.size = Pt(28)
    run.font.color.rgb = OCHA_BLUE
    run.font.bold = True

    # Subtitle
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Asia and the Pacific Region")
    run.font.size = Pt(16)
    run.font.color.rgb = OCHA_GREY

    # Date
    doc.add_paragraph()
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = date_para.add_run(datetime.now().strftime("%B %Y"))
    run.font.size = Pt(14)
    run.font.color.rgb = OCHA_GREY

    # ENSO state badge
    enso = data.get("enso", {}).get("current_state", {})
    if enso:
        doc.add_paragraph()
        state_para = doc.add_paragraph()
        state_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        state_text = enso.get("state", "unknown").replace("_", " ").title()
        oni = enso.get("current_oni", 0)
        run = state_para.add_run(f"Current ENSO State: {state_text} (ONI: {oni:+.2f}°C)")
        run.font.size = Pt(12)
        run.font.italic = True

    # Organization
    for _ in range(6):
        doc.add_paragraph()
    org = doc.add_paragraph()
    org.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = org.add_run("OCHA Regional Office for Asia and the Pacific (ROAP)")
    run.font.size = Pt(11)
    run.font.color.rgb = OCHA_GREY

    doc.add_page_break()


def add_executive_summary(doc: Document, data: dict):
    """Add executive summary section."""
    doc.add_heading("Executive Summary", level=1)

    enso = data.get("enso", {})
    scores = data.get("scores", {})
    summary = enso.get("summary", {})

    # ENSO state
    doc.add_heading("Current ENSO Conditions", level=2)
    doc.add_paragraph(summary.get("description", "ENSO data not available."))
    doc.add_paragraph(f"Trend: {summary.get('trend', 'N/A')}")

    # Priority overview
    if scores:
        ranked = scores.get("ranked", [])
        doc.add_heading("Priority Countries", level=2)

        very_high = [c for c in ranked if c.get("priority") == "very_high"]
        high = [c for c in ranked if c.get("priority") == "high"]

        if very_high:
            p = doc.add_paragraph()
            run = p.add_run("Very High Priority: ")
            run.bold = True
            run.font.color.rgb = PRIORITY_COLORS["very_high"]
            p.add_run(", ".join(c["name"] for c in very_high))

        if high:
            p = doc.add_paragraph()
            run = p.add_run("High Priority: ")
            run.bold = True
            run.font.color.rgb = PRIORITY_COLORS["high"]
            p.add_run(", ".join(c["name"] for c in high))

    # Key implications
    implications = summary.get("implications", [])
    if implications:
        doc.add_heading("Key Humanitarian Implications", level=2)
        for imp in implications:
            doc.add_paragraph(imp, style="List Bullet")

    doc.add_page_break()


def add_enso_analysis(doc: Document, data: dict):
    """Add ENSO analysis section with timeline data."""
    doc.add_heading("ENSO Climate Analysis", level=1)

    enso = data.get("enso", {})
    state = enso.get("current_state", {})

    doc.add_heading("Current State", level=2)
    doc.add_paragraph(
        f"As of {state.get('current_season', 'N/A')} {state.get('current_year', '')}, "
        f"the Oceanic Niño Index (ONI) stands at {state.get('current_oni', 0):+.2f}°C, "
        f"indicating {state.get('state', 'unknown').replace('_', ' ')} conditions with a "
        f"{state.get('trend', 'stable')} trend ({state.get('trend_value', 0):+.3f}°C/season)."
    )

    # Recent ONI values table
    last_5 = state.get("last_5_seasons", [])
    if last_5:
        doc.add_heading("Recent ONI Values", level=3)
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr = table.rows[0].cells
        hdr[0].text = "Season"
        hdr[1].text = "Year"
        hdr[2].text = "ONI Anomaly (°C)"
        for cell in hdr:
            cell.paragraphs[0].runs[0].font.bold = True

        for s in last_5:
            row = table.add_row().cells
            row[0].text = s["season"]
            row[1].text = str(s["year"])
            row[2].text = f"{s['anomaly']:+.2f}"

    # SOI cross-reference
    soi = enso.get("soi", {})
    if soi.get("available"):
        doc.add_heading("Southern Oscillation Index (SOI)", level=3)
        doc.add_paragraph(
            f"The SOI currently indicates {soi.get('state', 'neutral').replace('_', ' ')} "
            f"conditions with a recent average of {soi.get('recent_average', 'N/A')}."
        )

    # Historical context
    historical = enso.get("historical_events", [])
    recent = [e for e in historical if e.get("start_year", 0) >= 2010]
    if recent:
        doc.add_heading("Recent ENSO Events", level=3)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        hdr[0].text = "Event"
        hdr[1].text = "Year"
        hdr[2].text = "Peak ONI"
        hdr[3].text = "Strength"
        for cell in hdr:
            cell.paragraphs[0].runs[0].font.bold = True

        for e in recent:
            row = table.add_row().cells
            row[0].text = e["type"].replace("_", " ").title()
            row[1].text = str(e["start_year"])
            row[2].text = f"{e['peak_anomaly']:+.2f}"
            row[3].text = e["strength"].replace("_", " ").title()

    doc.add_page_break()


def add_vulnerability_scoring(doc: Document, data: dict):
    """Add country vulnerability scoring section."""
    doc.add_heading("Country Vulnerability Assessment", level=1)

    scores = data.get("scores", {})
    if not scores:
        doc.add_paragraph("Scoring data not available.")
        return

    methodology = scores.get("metadata", {}).get("methodology", {})
    weights = methodology.get("weights", {})

    # Methodology
    doc.add_heading("Methodology", level=2)
    doc.add_paragraph(
        "Countries are scored on a 0-10 composite vulnerability scale combining four dimensions:"
    )
    for dim, weight in weights.items():
        label = dim.replace("_", " ").title()
        doc.add_paragraph(f"{label}: {int(weight*100)}%", style="List Bullet")

    # Full ranking table
    doc.add_heading("Vulnerability Ranking — ROAP Countries", level=2)
    ranked = scores.get("ranked", [])

    # Filter to ROAP countries
    roap_ranked = [c for c in ranked if c.get("iso3") in ROAP_COUNTRIES]

    if roap_ranked:
        table = doc.add_table(rows=1, cols=7)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr = table.rows[0].cells
        headers = ["Rank", "Country", "Score", "Priority", "INFORM", "Exposure", "Agri Dep."]
        for i, h in enumerate(headers):
            hdr[i].text = h
            hdr[i].paragraphs[0].runs[0].font.bold = True
            set_cell_shading(hdr[i], "009EDB")
            hdr[i].paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

        for c in roap_ranked:
            row = table.add_row().cells
            row[0].text = str(c.get("rank", ""))
            row[1].text = c.get("name", "")
            row[2].text = f"{c.get('composite_score', 0):.2f}"
            row[3].text = c.get("priority", "").replace("_", " ").title()
            comp = c.get("components", {})
            row[4].text = f"{comp.get('inform_risk', 0):.1f}"
            row[5].text = f"{comp.get('elnino_exposure', 0):.1f}"
            row[6].text = f"{comp.get('agricultural_dependence', 0):.1f}"

            # Color-code priority
            priority = c.get("priority", "")
            if priority in PRIORITY_COLORS:
                row[3].paragraphs[0].runs[0].font.color.rgb = PRIORITY_COLORS[priority]

    doc.add_page_break()


def add_priority_country_profiles(doc: Document, data: dict):
    """Add detailed profiles for priority countries.
    
    Uses Graph-RAG Personalized PageRank when available to surface
    the most relevant facts (ranked by graph proximity + confidence).
    Falls back to dict lookup if graph unavailable.
    """
    doc.add_heading("Priority Country Profiles", level=1)

    scores = data.get("scores", {})
    facts_store = data.get("facts", {})
    graph_rag = data.get("graph_rag")
    ranked = scores.get("ranked", [])

    # Focus on very_high and high priority countries
    priority_countries = [
        c for c in ranked
        if c.get("priority") in ("very_high", "high") and c.get("iso3") in ROAP_COUNTRIES
    ]

    for country in priority_countries:
        iso3 = country["iso3"]
        doc.add_heading(f"{country['name']} ({iso3})", level=2)

        # Score summary
        comp = country.get("components", {})
        p = doc.add_paragraph()
        run = p.add_run(f"Priority: {country.get('priority', '').replace('_', ' ').title()}")
        run.bold = True
        if country.get("priority") in PRIORITY_COLORS:
            run.font.color.rgb = PRIORITY_COLORS[country["priority"]]
        p.add_run(f" | Composite Score: {country.get('composite_score', 0):.2f}/10")

        # Component scores
        doc.add_paragraph(
            f"INFORM Risk: {comp.get('inform_risk', 0):.1f} | "
            f"El Niño Exposure: {comp.get('elnino_exposure', 0):.1f} | "
            f"Agricultural Dependence: {comp.get('agricultural_dependence', 0):.1f} | "
            f"Historical Impact: {comp.get('historical_impact', 0):.1f}"
        )

        # Evidence — use Graph-RAG PPR-ranked retrieval if available
        if graph_rag:
            result = graph_rag.query_local(iso3, top_k=10)
            country_facts = result.get("facts", [])
            country_findings = result.get("findings", [])
            community_ctx = result.get("community_context", {})

            # Add community context if available
            if community_ctx.get("summary"):
                p = doc.add_paragraph()
                run = p.add_run("Graph Context: ")
                run.italic = True
                p.add_run(community_ctx["summary"])
        else:
            # Fallback to direct dict lookup
            country_data = facts_store.get("by_country", {}).get(iso3, {})
            country_facts = country_data.get("facts", [])
            country_findings = country_data.get("findings", [])

        if country_facts:
            doc.add_heading("Key Data Points", level=3)
            for fact in country_facts[:8]:
                value = fact.get("value", "")
                unit = fact.get("unit", "")
                context = fact.get("context", "")
                indicator = fact.get("indicator", "").replace("_", " ")
                doc.add_paragraph(
                    f"{indicator}: {value} {unit} — {context}",
                    style="List Bullet",
                )

        if country_findings:
            doc.add_heading("Assessment Findings", level=3)
            for finding in country_findings[:5]:
                severity = finding.get("severity", "")
                text = finding.get("finding", "")
                doc.add_paragraph(f"[{severity.upper()}] {text}", style="List Bullet")

        # Cross-references from graph (related sectors/countries)
        if graph_rag:
            related_sectors = result.get("related_sectors", [])
            if related_sectors:
                sectors_str = ", ".join(
                    s[0].replace("sector:", "").replace("_", " ")
                    for s in related_sectors[:4]
                )
                doc.add_paragraph(f"Related sectors (by graph proximity): {sectors_str}",
                                  style="List Bullet")

        doc.add_paragraph()  # spacing

    doc.add_page_break()


def add_sector_analysis(doc: Document, data: dict):
    """Add cross-cutting sector analysis.
    
    Uses Graph-RAG global (community-level) queries when available
    to provide cross-cutting insights spanning multiple countries.
    """
    doc.add_heading("Sector Analysis", level=1)

    facts_store = data.get("facts", {})
    graph_rag = data.get("graph_rag")
    sectors = facts_store.get("by_sector", {})

    priority_sectors = ["food_security", "agriculture", "water", "health", "livelihoods"]

    for sector in priority_sectors:
        # Use Graph-RAG global query for community-level insights
        if graph_rag:
            result = graph_rag.query_global(sector, top_k=3)
            sector_facts = result.get("facts", [])
            sector_findings = result.get("findings", [])
            communities = result.get("communities", [])
        else:
            sector_data = sectors.get(sector, {})
            sector_facts = sector_data.get("facts", [])
            sector_findings = sector_data.get("findings", [])
            communities = []

        if not sector_facts and not sector_findings:
            continue

        doc.add_heading(sector.replace("_", " ").title(), level=2)

        # Community-level summary from graph
        if communities:
            for comm in communities[:2]:
                if comm.get("summary"):
                    doc.add_paragraph(comm["summary"])

        # Count by country
        country_counts = {}
        for f in sector_facts:
            c = f.get("country", "UNKNOWN")
            country_counts[c] = country_counts.get(c, 0) + 1

        if country_counts:
            affected_countries = sorted(country_counts.items(), key=lambda x: x[1], reverse=True)
            doc.add_paragraph(
                f"Data available for {len(country_counts)} countries. "
                f"Most data: {', '.join(f'{c} ({n})' for c, n in affected_countries[:5])}."
            )

        # Key findings
        critical = [f for f in sector_findings if f.get("severity") in ("critical", "high")]
        if critical:
            for finding in critical[:5]:
                doc.add_paragraph(
                    f"[{finding.get('country', '?')}] {finding.get('finding', '')}",
                    style="List Bullet",
                )

    doc.add_page_break()


def add_recommendations(doc: Document, data: dict):
    """Add recommendations section."""
    doc.add_heading("Recommendations", level=1)

    enso = data.get("enso", {})
    state = enso.get("current_state", {}).get("state", "neutral")
    scores = data.get("scores", {})
    ranked = scores.get("ranked", [])

    very_high = [c["name"] for c in ranked if c.get("priority") == "very_high" and c.get("iso3") in ROAP_COUNTRIES]
    high = [c["name"] for c in ranked if c.get("priority") == "high" and c.get("iso3") in ROAP_COUNTRIES]

    doc.add_heading("Immediate Actions", level=2)
    recommendations = [
        "Activate early warning systems and pre-position relief supplies in very high priority countries.",
        f"Prioritize preparedness planning for: {', '.join(very_high)}." if very_high else None,
        "Scale up food security monitoring in agricultural-dependent economies.",
        "Pre-negotiate water trucking and desalination capacity in drought-prone areas.",
        "Coordinate with national disaster management authorities on contingency plans.",
    ]
    for r in recommendations:
        if r:
            doc.add_paragraph(r, style="List Bullet")

    doc.add_heading("Medium-Term Actions", level=2)
    medium_term = [
        "Develop sector-specific response plans for food security, WASH, and agriculture.",
        f"Strengthen monitoring in high-priority countries: {', '.join(high[:5])}." if high else None,
        "Update IPC/food security assessments with El Niño-adjusted projections.",
        "Engage regional mechanisms (ASEAN, Pacific Islands Forum) for coordinated response.",
        "Secure anticipatory action funding from CERF and country-based pooled funds.",
    ]
    for r in medium_term:
        if r:
            doc.add_paragraph(r, style="List Bullet")

    doc.add_heading("Monitoring", level=2)
    doc.add_paragraph(
        "Continue tracking ONI, SOI, and IRI forecast updates monthly. "
        "Reassess country priorities if ENSO state changes significantly."
    )


def add_methodology_annex(doc: Document, data: dict):
    """Add methodology annex."""
    doc.add_page_break()
    doc.add_heading("Annex: Methodology", level=1)

    doc.add_heading("Data Sources", level=2)
    sources = [
        "NOAA Climate Prediction Center — Oceanic Niño Index (ONI)",
        "Bureau of Meteorology Australia — Southern Oscillation Index (SOI)",
        "IRI/Columbia University — ENSO Forecast Probabilities",
        "INFORM Risk Index 2024 — EU Joint Research Centre",
        "World Bank Development Indicators — GDP per capita, Agriculture % GDP",
        "OCHA ReliefWeb — Humanitarian reports and situation updates",
        "HDX — Common Operational Datasets (boundaries, population)",
    ]
    for s in sources:
        doc.add_paragraph(s, style="List Bullet")

    doc.add_heading("Scoring Framework", level=2)
    doc.add_paragraph(
        "The composite vulnerability score combines four normalized (0-10) components "
        "with the following weights:"
    )
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    hdr[0].text = "Component"
    hdr[1].text = "Weight"
    hdr[2].text = "Description"
    for cell in hdr:
        cell.paragraphs[0].runs[0].font.bold = True

    components = [
        ("INFORM Risk", "30%", "Multi-hazard risk index covering hazard exposure, vulnerability, and coping capacity"),
        ("El Niño Exposure", "35%", "Country-specific drought/flood risk modulated by geographic position"),
        ("Agricultural Dependence", "20%", "Agriculture share of GDP as proxy for climate sensitivity"),
        ("Historical Impact", "15%", "Documented impacts from previous El Niño events"),
    ]
    for comp, weight, desc in components:
        row = table.add_row().cells
        row[0].text = comp
        row[1].text = weight
        row[2].text = desc

    doc.add_heading("Limitations", level=2)
    doc.add_paragraph(
        "This analysis relies on publicly available data and may not capture "
        "subnational variations, recent policy changes, or evolving conflict dynamics. "
        "Country-level scores should be complemented by in-country assessments."
    )


def generate_report(region: str = "roap", draft: bool = False) -> Path:
    """Generate the full DOCX report."""
    data = load_analysis_data()

    doc = create_styled_document()

    # Build report sections
    add_title_page(doc, data)
    add_executive_summary(doc, data)
    add_enso_analysis(doc, data)
    add_vulnerability_scoring(doc, data)
    add_priority_country_profiles(doc, data)
    add_sector_analysis(doc, data)
    add_recommendations(doc, data)
    add_methodology_annex(doc, data)

    # Save
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d")
    filename = f"OCHA_ROAP_ElNino_Analysis_{timestamp}.docx"
    output_path = REPORTS_DIR / filename
    doc.save(str(output_path))

    return output_path


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Export OCHA ROAP El Niño Analysis Report")
    parser.add_argument("--region", default="roap", help="Region scope")
    parser.add_argument("--draft", action="store_true", help="Quick draft without maps")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print("GENERATING OCHA ROAP EL NIÑO ANALYSIS REPORT")
    print(f"{'='*60}")
    print(f"  Region: {args.region}")
    print(f"  Draft mode: {args.draft}")

    output_path = generate_report(region=args.region, draft=args.draft)

    print(f"\n  Report saved: {output_path}")
    print(f"  Size: {output_path.stat().st_size / 1024:.1f} KB")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
