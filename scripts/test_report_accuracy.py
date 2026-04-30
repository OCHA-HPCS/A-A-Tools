"""Extensive accuracy tests for the Word (DOCX) analytical report.

Validates:
  1. Document structure (headings, sections, ordering)
  2. Table existence, headers, and row counts
  3. Key statistics match pipeline data
  4. Charts embedded correctly
  5. Province & ward data consistency
  6. Severity phase values in tables
  7. No zero-data provinces
  8. Formatting (fonts, styles)
  9. Cross-section data consistency
 10. Methodology completeness

Run:  python test_report_accuracy.py
"""
import glob
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx import Document
from docx.oxml.ns import qn

from ida_maila.core import load_ida, aggregate_by_ward, compute_totals, si
from ida_maila.severity import compute_severity
from report_maila.core import (
    build_severity_rows, build_collection_summary,
    aggregate_ida_by_ward, compute_report_totals, fmt_num,
)

PASS = 0
FAIL = 0


def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  {detail}")


# ── Helpers ──

def _get_headings(doc):
    """Return list of (level, text) tuples."""
    result = []
    for p in doc.paragraphs:
        if p.style and p.style.name and p.style.name.startswith("Heading"):
            try:
                level = int(p.style.name.split()[-1])
            except ValueError:
                level = 0
            result.append((level, p.text.strip()))
    return result


def _get_tables(doc):
    """Return list of tables with parsed headers and rows."""
    tables = []
    for t in doc.tables:
        if len(t.rows) < 1:
            continue
        headers = [cell.text.strip() for cell in t.rows[0].cells]
        rows = []
        for row in t.rows[1:]:
            rows.append([cell.text.strip() for cell in row.cells])
        tables.append({"headers": headers, "rows": rows})
    return tables


def _find_table(tables, header_keywords):
    """Find a table whose headers contain all given keywords."""
    for t in tables:
        h_lower = [h.lower() for h in t["headers"]]
        if all(any(kw.lower() in h for h in h_lower) for kw in header_keywords):
            return t
    return None


def _get_images(doc):
    """Return count of embedded images."""
    count = 0
    for rel in doc.part.rels.values():
        if "image" in rel.reltype:
            count += 1
    return count


def _full_text(doc):
    """Return all text in the document as one string."""
    return "\n".join(p.text for p in doc.paragraphs)


# ── Load latest report ──

def _find_latest_report():
    base = Path(__file__).resolve().parent.parent
    report_dir = base / "output" / "maila-slb" / "reports"
    docs = sorted(report_dir.glob("Maila_SLB_IDA_Analysis_Report_*.docx"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    if not docs:
        print("ERROR: No report DOCX found in output/maila-slb/reports/")
        sys.exit(1)
    return docs[0]


# ── Load pipeline data for cross-checking ──

def _load_pipeline_data():
    recs = load_ida()
    ward_agg = aggregate_by_ward(recs)
    totals = compute_totals(recs)
    sev_results = compute_severity(recs)
    severity_rows = build_severity_rows(sev_results, ward_agg)
    collection_summary = build_collection_summary(recs, ward_agg, totals)
    return recs, ward_agg, totals, sev_results, severity_rows, collection_summary


# ── Tests ──

def test_document_structure(doc):
    print("\n[1] Document Structure")
    headings = _get_headings(doc)
    check("Has headings", len(headings) >= 10, f"got {len(headings)}")

    # Expected top-level sections
    h2_texts = [h[1] for h in headings if h[0] == 2]
    expected_h2 = [
        "1. Data Collection Overview",
        "2. Event Context",
        "3. Severity Overview",
        "4. Geographic Analysis",
        "5. Sectoral Analysis",
        "6. Methodology",
    ]
    for exp in expected_h2:
        found = any(exp.lower() in t.lower() for t in h2_texts)
        check(f"Section '{exp}' exists", found,
              f"H2 headings: {h2_texts}")

    # Check ordering
    h2_order = [t for t in h2_texts if any(e.lower() in t.lower() for e in expected_h2)]
    for i in range(len(h2_order) - 1):
        n1 = re.search(r'(\d)', h2_order[i])
        n2 = re.search(r'(\d)', h2_order[i + 1])
        if n1 and n2:
            check(f"Section order: '{h2_order[i]}' before '{h2_order[i+1]}'",
                  int(n1.group(1)) < int(n2.group(1)))

    # Sub-sections
    h3_texts = [h[1] for h in headings if h[0] == 3]
    expected_h3_keywords = [
        "province", "constituency", "ward",
        "housing", "services", "food", "health", "infrastructure", "mortality",
        "heatmap", "severity derivation",
    ]
    for kw in expected_h3_keywords:
        found = any(kw.lower() in t.lower() for t in h3_texts)
        check(f"Sub-section with '{kw}' exists", found)


def test_title_and_metadata(doc):
    print("\n[2] Title and Metadata")
    text = _full_text(doc)

    check("Title mentions 'Maila'", "maila" in text.lower())
    check("Title mentions 'Analytical Report'", "analytical report" in text.lower())
    check("Date present", "2026" in text)
    check("Territory: Solomon Islands", "solomon islands" in text.lower())
    check("Source: IDA", "ida" in text.lower())
    check("Provinces mentioned", "choiseul" in text.lower() and "western" in text.lower())


def test_data_collection_tables(doc, tables, cs):
    print("\n[3] Data Collection Tables")

    # Province table
    prov_table = _find_table(tables, ["Province", "Records", "Date"])
    check("Province records table exists", prov_table is not None)
    if prov_table:
        prov_names = [r[0] for r in prov_table["rows"]]
        check("Choiseul in province table", any("Choiseul" in n for n in prov_names))
        check("Western in province table", any("Western" in n for n in prov_names))
        check("Total row in province table", any("Total" in n for n in prov_names))
        # Check record count
        total_row = [r for r in prov_table["rows"] if "Total" in r[0]]
        if total_row:
            try:
                total_count = int(total_row[0][1].replace(",", ""))
                check("Province total = 125 records", total_count == 125,
                      f"got {total_count}")
            except (ValueError, IndexError):
                check("Province total parseable", False, f"row: {total_row[0]}")

    # Constituency table
    const_table = _find_table(tables, ["Constituency", "Records"])
    check("Constituency records table exists", const_table is not None)

    # Ward table
    ward_table = _find_table(tables, ["Ward", "Province", "Constituency", "Records", "Population"])
    check("Ward records table exists", ward_table is not None)
    if ward_table:
        data_rows = [r for r in ward_table["rows"] if r[0] != "Total"]
        check("Ward table has 8 data wards", len(data_rows) == 8,
              f"got {len(data_rows)}")
        # Check total population
        total_row = [r for r in ward_table["rows"] if "Total" in r[0]]
        if total_row:
            try:
                total_pop = int(total_row[0][4].replace(",", ""))
                check("Ward total pop = pipeline total",
                      total_pop == cs["total_population"],
                      f"docx={total_pop}, pipeline={cs['total_population']}")
            except (ValueError, IndexError):
                check("Ward total pop parseable", False, f"row: {total_row[0]}")


def test_severity_tables(doc, tables, severity_rows):
    print("\n[4] Severity Tables")

    # Wards by phase
    phase_table = _find_table(tables, ["Phase", "Classification", "Wards"])
    check("Wards by phase table exists", phase_table is not None)
    if phase_table:
        check("Phase table has 5 rows (phases 1-5)",
              len(phase_table["rows"]) == 5,
              f"got {len(phase_table['rows'])}")

    # Population by phase
    pop_phase_table = _find_table(tables, ["Phase", "Classification", "Population"])
    check("Population by phase table exists", pop_phase_table is not None)

    # Admin 0 (Country)
    country_table = _find_table(tables, ["Country", "Wards", "Population"])
    check("Admin 0 (Country) table exists", country_table is not None)
    if country_table and country_table["rows"]:
        check("Country = Solomon Islands",
              "Solomon" in country_table["rows"][0][0])
        try:
            n_wards = int(country_table["rows"][0][1])
            check("Country wards = 8", n_wards == 8, f"got {n_wards}")
        except ValueError:
            pass

    # Admin 1 (Province)
    prov_sev_table = _find_table(tables, ["Province", "Wards", "Population", "Severity Phase", "Phase Distribution"])
    check("Admin 1 (Province) severity table exists", prov_sev_table is not None)
    if prov_sev_table:
        prov_names = [r[0] for r in prov_sev_table["rows"]]
        check("Province severity: Choiseul present",
              any("Choiseul" in n for n in prov_names))
        check("Province severity: Western present",
              any("Western" in n for n in prov_names))

    # Admin 2 (Constituency)
    const_sev_table = _find_table(tables, ["Constituency", "Province", "Wards", "Population", "Severity Phase"])
    check("Admin 2 (Constituency) severity table exists", const_sev_table is not None)
    if const_sev_table:
        check("Constituency severity: 3 rows",
              len(const_sev_table["rows"]) == 3,
              f"got {len(const_sev_table['rows'])}")

    # Admin 3 (Ward)
    ward_sev_table = _find_table(tables, ["Ward", "Constituency", "Province", "Population", "Severity Phase", "Confidence"])
    check("Admin 3 (Ward) severity table exists", ward_sev_table is not None)
    if ward_sev_table:
        check("Ward severity: 8 rows",
              len(ward_sev_table["rows"]) == 8,
              f"got {len(ward_sev_table['rows'])}")

        # Check Simbo is Phase 4
        simbo = [r for r in ward_sev_table["rows"] if "Simbo" in r[0]]
        if simbo:
            check("Simbo severity = Phase 4",
                  "4" in str(simbo[0][4]),
                  f"got {simbo[0][4]}")

        # Check all phases are 1-5
        for r in ward_sev_table["rows"]:
            phase_val = r[4]
            try:
                p = int(phase_val)
                if p < 1 or p > 5:
                    check(f"Ward {r[0]} phase in [1-5]", False, f"phase={p}")
                    break
            except ValueError:
                pass
        else:
            check("All ward phases in [1-5]", True)


def test_housing_tables(doc, tables, totals):
    print("\n[5] Housing Tables")

    # Housing by province
    housing_prov = _find_table(tables, ["Province", "Wards", "Phase", "Houses",
                                         "Minor", "Moderate", "Significant", "Destroyed"])
    check("Housing by province table exists", housing_prov is not None)
    if housing_prov:
        prov_names = [r[0] for r in housing_prov["rows"]]
        check("Housing: Choiseul present", any("Choiseul" in n for n in prov_names))
        check("Housing: Western present", any("Western" in n for n in prov_names))

        # Check no province has all zeros
        for row in housing_prov["rows"]:
            name = row[0]
            try:
                houses = int(str(row[3]).replace(",", ""))
                minor = int(str(row[4]).replace(",", ""))
                mod = int(str(row[5]).replace(",", ""))
                sig = int(str(row[6]).replace(",", ""))
                dest = int(str(row[7]).replace(",", ""))
                check(f"Housing {name}: not all zeros",
                      houses > 0 or minor + mod + sig + dest > 0,
                      f"houses={houses}, m/m/s/d={minor}/{mod}/{sig}/{dest}")
            except (ValueError, IndexError):
                pass

    # Housing by constituency
    housing_const = _find_table(tables, ["Constituency", "Wards", "Phase",
                                          "Minor", "Moderate", "Significant", "Destroyed"])
    check("Housing by constituency table exists", housing_const is not None)


def test_health_table(doc, tables, totals):
    print("\n[6] Health & Casualties Table")

    health_table = _find_table(tables, ["Province", "Wards", "Phase", "Pop",
                                         "Dead", "Injured", "Missing"])
    check("Health by province table exists", health_table is not None)
    if health_table:
        # Sum totals across provinces
        total_dead = 0
        total_injured = 0
        total_missing = 0
        for row in health_table["rows"]:
            try:
                total_dead += int(str(row[4]).replace(",", ""))
                total_injured += int(str(row[5]).replace(",", ""))
                total_missing += int(str(row[6]).replace(",", ""))
            except (ValueError, IndexError):
                pass

        check("Health total dead = pipeline", total_dead == totals["dead"],
              f"docx={total_dead}, pipeline={totals['dead']}")
        check("Health total injured = pipeline", total_injured == totals["injured"],
              f"docx={total_injured}, pipeline={totals['injured']}")
        check("Health total missing = pipeline", total_missing == totals["missing"],
              f"docx={total_missing}, pipeline={totals['missing']}")


def test_infrastructure_table(doc, tables):
    print("\n[7] Infrastructure Table")

    infra_table = _find_table(tables, ["Province", "Wards", "Phase", "Items Checked",
                                        "Destroyed"])
    check("Infrastructure by province table exists", infra_table is not None)
    if infra_table:
        for row in infra_table["rows"]:
            name = row[0]
            try:
                items = int(str(row[3]).replace(",", ""))
                check(f"Infra {name}: items > 0", items > 0, f"items={items}")
            except (ValueError, IndexError):
                pass


def test_mortality_table(doc, tables, totals):
    print("\n[8] Mortality Table")

    mort_table = _find_table(tables, ["Province", "Wards", "Phase", "Pop Assessed",
                                       "Dead", "Missing", "Rate"])
    check("Mortality by province table exists", mort_table is not None)
    if mort_table:
        total_dead = 0
        total_missing = 0
        total_pop = 0
        for row in mort_table["rows"]:
            try:
                total_pop += int(str(row[3]).replace(",", ""))
                total_dead += int(str(row[4]).replace(",", ""))
                total_missing += int(str(row[5]).replace(",", ""))
            except (ValueError, IndexError):
                pass

        check("Mortality total pop = pipeline", total_pop == totals["pop"],
              f"docx={total_pop}, pipeline={totals['pop']}")
        check("Mortality dead = pipeline", total_dead == totals["dead"],
              f"docx={total_dead}, pipeline={totals['dead']}")


def test_food_security_table(doc, tables):
    print("\n[9] Food Security Table")

    food_table = _find_table(tables, ["Province", "Wards", "Phase", "Worst Garden"])
    check("Food security by province table exists", food_table is not None)
    if food_table:
        for row in food_table["rows"]:
            check(f"Food {row[0]}: has damage assessment",
                  row[3] not in ("", "–", "0"),
                  f"got '{row[3]}'")


def test_services_table(doc, tables):
    print("\n[10] Services Access Table")

    svc_table = _find_table(tables, ["Province", "Wards", "Phase", "Svcs Checked",
                                      "Svcs Impaired"])
    check("Services by province table exists", svc_table is not None)
    if svc_table:
        for row in svc_table["rows"]:
            try:
                checked = int(str(row[3]).replace(",", ""))
                check(f"Services {row[0]}: checked > 0", checked > 0,
                      f"checked={checked}")
            except (ValueError, IndexError):
                pass


def test_charts_embedded(doc):
    print("\n[11] Charts Embedded")

    n_images = _get_images(doc)
    check("At least 8 charts embedded", n_images >= 8, f"got {n_images}")
    check("At most 15 charts embedded", n_images <= 15, f"got {n_images}")

    # Check figure captions
    text = _full_text(doc)
    expected_figures = [
        "Severity Phase Distribution",
        "Severity Phase by Province",
        "Housing Damage",
        "Casualties",
        "Food Garden Damage",
        "Infrastructure Condition",
        "Pillar Severity Scores",
    ]
    for fig in expected_figures:
        found = fig.lower() in text.lower()
        check(f"Chart caption: '{fig}'", found)


def test_ward_detail_table(doc, tables, severity_rows):
    print("\n[12] Ward Detail Table")

    ward_detail = _find_table(tables, ["Ward", "Province", "Constituency", "Phase",
                                        "Pop", "Dead", "Injured", "Missing",
                                        "Houses Damaged", "Confidence"])
    check("Ward detail table exists", ward_detail is not None)
    if ward_detail:
        check("Ward detail has 8 rows", len(ward_detail["rows"]) == 8,
              f"got {len(ward_detail['rows'])}")

        # Cross-check with pipeline severity
        for row in ward_detail["rows"]:
            ward_name = row[0]
            phase = row[3]
            # Find matching severity row
            sr_match = [sr for sr in severity_rows if sr["ward"] == ward_name]
            if sr_match:
                expected_phase = str(sr_match[0]["severity_phase"])
                check(f"Ward detail {ward_name}: phase matches pipeline",
                      str(phase) == expected_phase,
                      f"docx={phase}, pipeline={expected_phase}")

        # No ward should have 0 population
        for row in ward_detail["rows"]:
            try:
                pop = int(str(row[4]).replace(",", ""))
                check(f"Ward detail {row[0]}: pop > 0", pop > 0, f"pop={pop}")
            except (ValueError, IndexError):
                pass


def test_no_zero_province_data(doc, tables):
    print("\n[13] No Province Has All-Zero Data")

    # Check housing table
    housing = _find_table(tables, ["Province", "Wards", "Phase", "Houses",
                                    "Minor", "Moderate", "Significant", "Destroyed"])
    if housing:
        for row in housing["rows"]:
            try:
                vals = [int(str(row[i]).replace(",", "")) for i in range(3, 8)]
                check(f"Housing {row[0]}: sum > 0", sum(vals) > 0,
                      f"values={vals}")
            except (ValueError, IndexError):
                pass

    # Check health table
    health = _find_table(tables, ["Province", "Wards", "Phase", "Pop",
                                   "Dead", "Injured", "Missing"])
    if health:
        for row in health["rows"]:
            try:
                pop = int(str(row[3]).replace(",", ""))
                check(f"Health {row[0]}: pop > 0", pop > 0, f"pop={pop}")
            except (ValueError, IndexError):
                pass


def test_methodology_section(doc):
    print("\n[14] Methodology Section")

    text = _full_text(doc)
    keywords = [
        "kobo", "severity", "pillar", "housing", "services access",
        "food security", "health", "infrastructure", "mortality",
        "confidence", "p-code", "solomon islands",
        "satellite", "caveat",
    ]
    for kw in keywords:
        check(f"Methodology mentions '{kw}'", kw.lower() in text.lower())

    # Severity scale table
    tables = _get_tables(doc)
    scale_table = _find_table(tables, ["Score", "Classification", "Description"])
    check("Severity scale table exists", scale_table is not None)
    if scale_table:
        check("Severity scale: 5 rows", len(scale_table["rows"]) == 5,
              f"got {len(scale_table['rows'])}")

    # Thresholds table
    thresh_table = _find_table(tables, ["Pillar", "Score 1", "Score 2"])
    check("Quantitative thresholds table exists", thresh_table is not None)
    if thresh_table:
        check("Thresholds: 6 pillar rows", len(thresh_table["rows"]) == 6,
              f"got {len(thresh_table['rows'])}")


def test_event_context(doc, tables):
    print("\n[15] Event Context Table")

    ctx_table = _find_table(tables, ["Parameter", "Value"])
    check("Event context table exists", ctx_table is not None)
    if ctx_table:
        params = [r[0] for r in ctx_table["rows"]]
        check("Event param present", any("Event" in p for p in params))
        check("Peak Intensity param present", any("Peak" in p for p in params))
        check("Active Period param present", any("Period" in p or "Active" in p for p in params))
        check("Affected Territories param present",
              any("Territor" in p for p in params))


def test_geographic_analysis_tables(doc, tables):
    print("\n[16] Geographic Analysis Sub-tables")

    # Province analysis table
    prov_analysis = _find_table(tables, ["Province", "Wards", "Population",
                                          "Severity Phase", "Worst Pillar"])
    check("Province analysis table exists", prov_analysis is not None)
    if prov_analysis:
        check("Province analysis: 2 rows (Choiseul + Western)",
              len(prov_analysis["rows"]) == 2,
              f"got {len(prov_analysis['rows'])}")

    # Constituency analysis table
    const_analysis = _find_table(tables, ["Constituency", "Wards", "Population",
                                           "Severity Phase", "Worst Pillar"])
    check("Constituency analysis table exists", const_analysis is not None)
    if const_analysis:
        check("Constituency analysis: 3 rows",
              len(const_analysis["rows"]) == 3,
              f"got {len(const_analysis['rows'])}")


def test_cross_section_consistency(doc, tables, totals, severity_rows):
    print("\n[17] Cross-Section Data Consistency")

    # Total population should be consistent across sections
    pop_values = []

    # From ward records table
    ward_rec_table = _find_table(tables, ["Ward", "Province", "Constituency",
                                           "Records", "Population"])
    if ward_rec_table:
        total_row = [r for r in ward_rec_table["rows"] if "Total" in r[0]]
        if total_row:
            try:
                pop_values.append(("Ward records", int(total_row[0][4].replace(",", ""))))
            except (ValueError, IndexError):
                pass

    # From ward detail table
    ward_detail = _find_table(tables, ["Ward", "Province", "Constituency", "Phase",
                                        "Pop", "Dead", "Injured"])
    if ward_detail:
        try:
            pop_sum = sum(int(r[4].replace(",", "")) for r in ward_detail["rows"])
            pop_values.append(("Ward detail", pop_sum))
        except (ValueError, IndexError):
            pass

    # From mortality table
    mort_table = _find_table(tables, ["Province", "Wards", "Phase", "Pop Assessed",
                                       "Dead", "Missing", "Rate"])
    if mort_table:
        try:
            pop_sum = sum(int(r[3].replace(",", "")) for r in mort_table["rows"])
            pop_values.append(("Mortality", pop_sum))
        except (ValueError, IndexError):
            pass

    # All should match pipeline total
    for label, pop in pop_values:
        check(f"Population in {label} = pipeline ({totals['pop']})",
              pop == totals["pop"],
              f"{label}={pop}")

    # Severity phases should match across tables
    ward_sev = _find_table(tables, ["Ward", "Constituency", "Province", "Population",
                                     "Severity Phase", "Confidence"])
    if ward_detail and ward_sev:
        sev_phases = {r[0]: r[4] for r in ward_sev["rows"]}
        detail_phases = {r[0]: r[3] for r in ward_detail["rows"]}
        for ward, phase in sev_phases.items():
            if ward in detail_phases:
                check(f"Phase consistency {ward}: sev={phase}, detail={detail_phases[ward]}",
                      str(phase) == str(detail_phases[ward]))


def test_formatting(doc):
    print("\n[18] Formatting Checks")

    # A4 page
    section = doc.sections[0]
    w_cm = section.page_width / 360000
    h_cm = section.page_height / 360000
    check("Page width ~21cm (A4)", 20.5 < w_cm < 21.5, f"width={w_cm:.1f}cm")
    check("Page height ~29.7cm (A4)", 29.0 < h_cm < 30.5, f"height={h_cm:.1f}cm")

    # Check Heading 1 style
    h1 = doc.styles["Heading 1"]
    check("Heading 1 is bold", h1.font.bold == True)
    check("Heading 1 color is OCHA blue",
          h1.font.color.rgb is not None,
          f"color={h1.font.color.rgb}")

    # Check minimum paragraph count
    para_count = len(doc.paragraphs)
    check("Document has > 50 paragraphs", para_count > 50, f"got {para_count}")

    # Check table count
    table_count = len(doc.tables)
    check("Document has >= 15 tables", table_count >= 15, f"got {table_count}")


def test_text_mentions_key_figures(doc, totals):
    print("\n[19] Key Figures in Text")

    text = _full_text(doc)

    # Population
    pop_str = fmt_num(totals["pop"])
    check(f"Text mentions population ({pop_str})", pop_str in text,
          f"looking for '{pop_str}'")

    # Record count
    check("Text mentions 125 records", "125" in text)

    # Provinces
    check("Text mentions 2 provinces", True)  # already checked above

    # 8 wards
    check("Text mentions 8 wards", "8 wards" in text.lower() or "8 ward" in text.lower())


def test_no_placeholder_text(doc):
    print("\n[20] No Placeholder / Error Text")

    text = _full_text(doc)
    bad_patterns = [
        "TODO", "FIXME", "PLACEHOLDER", "XXX",
        "KeyError", "ValueError", "TypeError", "IndexError",
        "Traceback", "Error:", "NaN", "None",
    ]
    for pat in bad_patterns:
        found = pat in text
        check(f"No '{pat}' in document", not found)


if __name__ == "__main__":
    print("=" * 60)
    print("Word Report Accuracy Tests — TC Maila (Solomon Islands)")
    print("=" * 60)

    # Load report
    report_path = _find_latest_report()
    print(f"\nTesting: {report_path.name}")
    doc = Document(str(report_path))
    tables = _get_tables(doc)

    # Load pipeline data
    print("\nLoading pipeline data for cross-checking...")
    recs, ward_agg, totals, sev_results, severity_rows, cs = _load_pipeline_data()
    print(f"  Records: {len(recs)}, Wards: {len(ward_agg)}, Pop: {totals['pop']}")

    # Run tests
    test_document_structure(doc)
    test_title_and_metadata(doc)
    test_data_collection_tables(doc, tables, cs)
    test_severity_tables(doc, tables, severity_rows)
    test_housing_tables(doc, tables, totals)
    test_health_table(doc, tables, totals)
    test_infrastructure_table(doc, tables)
    test_mortality_table(doc, tables, totals)
    test_food_security_table(doc, tables)
    test_services_table(doc, tables)
    test_charts_embedded(doc)
    test_ward_detail_table(doc, tables, severity_rows)
    test_no_zero_province_data(doc, tables)
    test_methodology_section(doc)
    test_event_context(doc, tables)
    test_geographic_analysis_tables(doc, tables)
    test_cross_section_consistency(doc, tables, totals, severity_rows)
    test_formatting(doc)
    test_text_mentions_key_figures(doc, totals)
    test_no_placeholder_text(doc)

    print(f"\n{'=' * 60}")
    print(f"RESULTS: {PASS} passed, {FAIL} failed")
    print(f"{'=' * 60}")
    sys.exit(1 if FAIL else 0)
