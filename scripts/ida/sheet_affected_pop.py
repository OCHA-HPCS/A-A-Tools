"""Sheet: Affected Population — Central scenario by municipality.

Computes affected population using the 'Severity – Central' model
(Phase 4=100%, Phase 3=80%, Phase 2=40%, Phase 1=10%).
Pure severity-proportional model — no IDA floor applied.
"""

from openpyxl.styles import Font, PatternFill, Alignment, numbers

from .core import hdr_row, auto_w, add_table, si, THIN, D_FONT

# Central scenario fractions
CENTRAL_FRACTIONS = {4: 1.00, 3: 0.80, 2: 0.40, 1: 0.10}

HEADERS = [
    "P-code", "Municipality", "Region", "Sub-group", "Main/Outer",
    "Severity Phase", "Population (2024)",
    "Fraction Applied", "Affected Population (Central)",
]


def compute_affected_pop(pcm, muni_agg):
    """Compute per-municipality affected population using Central scenario.

    Pure severity-proportional model (no IDA floor).

    Returns:
        list of dicts with affected pop data per municipality, and
        int total affected population.
    """
    results = []
    for name, info in sorted(pcm.items(), key=lambda x: x[1]["pcode"]):
        phase = info.get("phase", 1)
        pop = info.get("pop24") or info.get("pop23") or 0
        if not pop:
            continue

        fraction = CENTRAL_FRACTIONS.get(phase, 0)
        affected = round(pop * fraction)

        results.append({
            "pcode": info["pcode"],
            "name": info["name"],
            "region": info.get("region", ""),
            "sub_group": info.get("sub_group", ""),
            "main_outer": info.get("main_outer", ""),
            "phase": phase,
            "population": pop,
            "fraction": fraction,
            "affected": affected,
            "floor_applied": "",
        })

    total = sum(r["affected"] for r in results)
    return results, total


def write(wb, pcm, muni_agg):
    """Write the Affected Population sheet to the workbook.

    Returns (results_list, total_affected) for use by other modules.
    """
    results, total = compute_affected_pop(pcm, muni_agg)
    return write_from_results(wb, results, total)


def write_from_results(wb, results, total):
    """Write the Affected Population sheet from pre-computed results."""

    ws = wb.create_sheet("Affected Population")
    ws.sheet_properties.tabColor = "7030A0"  # purple

    # Title row
    ws.cell(1, 1, "AFFECTED POPULATION — CENTRAL SCENARIO")
    ws.cell(1, 1).font = Font(name="Calibri", bold=True, size=13,
                               color="1F4E79")
    ws.cell(2, 1, f"Model: Severity – Central | Total: {total:,}")
    ws.cell(2, 1).font = Font(name="Calibri", italic=True, size=10,
                               color="666666")
    ws.cell(3, 1, "Fractions: Phase 4=100%, Phase 3=80%, Phase 2=40%, Phase 1=10%")
    ws.cell(3, 1).font = Font(name="Calibri", italic=True, size=9,
                               color="999999")

    hdr_row(ws, HEADERS, row=5)

    for ri, r in enumerate(results, 6):
        vals = [
            r["pcode"], r["name"], r["region"], r["sub_group"],
            r["main_outer"], r["phase"], r["population"],
            r["fraction"], r["affected"],
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            if ci == 8:  # fraction column
                c.number_format = '0%'
            elif ci in (7, 9):  # population columns
                c.number_format = '#,##0'

    # Summary row
    sum_row = 6 + len(results)
    ws.cell(sum_row, 1, "TOTAL").font = Font(bold=True)
    ws.cell(sum_row, 7, sum(r["population"] for r in results)).font = Font(bold=True)
    ws.cell(sum_row, 7).number_format = '#,##0'
    ws.cell(sum_row, 9, total).font = Font(bold=True)
    ws.cell(sum_row, 9).number_format = '#,##0'

    # Add Excel Table
    if results:
        from openpyxl.utils import get_column_letter
        tbl_ref = f"A5:{get_column_letter(len(HEADERS))}{5 + len(results)}"
        add_table(ws, tbl_ref, "AffectedPopulation")

    auto_w(ws, len(HEADERS))
    return results, total
