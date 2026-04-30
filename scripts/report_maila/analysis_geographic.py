"""Geographic analysis — province, constituency, and ward-level breakdowns.

Adapted for Solomon Islands geographic hierarchy:
  Province → Constituency → Ward → Village

Produces structured analysis objects consumed by chart and export modules.
"""

from collections import defaultdict

from .core import (
    PILLAR_NAMES, SEVERITY_LABELS, SEVERITY_SHORT, aggregate_by_geography,
    si, sf, pct, fmt_num, _parse_pillars,
)


# ── Province-level analysis ──

def analyze_by_province(severity_rows, ward_report_agg):
    """Produce province-level summary table and narrative bullets.

    Returns {table, narrative, chart_data}.
    """
    geo = aggregate_by_geography(severity_rows, "province")

    table = []
    for province, g in sorted(geo.items(), key=lambda x: -x[1]["regional_phase"]):
        phase_str = ", ".join(
            f"Ph{p}: {c}" for p, c in sorted(g["phase_counts"].items(), reverse=True)
        )
        row = {
            "province": province,
            "wards": g["ward_count"],
            "population": g["pop"],
            "regional_phase": g["regional_phase"],
            "severity_label": SEVERITY_SHORT.get(g["regional_phase"], ""),
            "phase_distribution": phase_str,
            "worst_pillar": _worst_pillar(g["pillar_avgs"]),
        }
        for p in PILLAR_NAMES:
            row[f"pillar_{p.lower().replace(' ', '_')}"] = g["pillar_avgs"].get(p, 0)
        table.append(row)

    narrative = _province_narrative(table, geo)
    chart_data = {
        "labels": [r["province"] for r in table],
        "regional_phase": [r["regional_phase"] for r in table],
        "population": [r["population"] for r in table],
        "pillar_data": {
            p: [r.get(f"pillar_{p.lower().replace(' ', '_')}", 0) for r in table]
            for p in PILLAR_NAMES
        },
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _province_narrative(table, geo):
    """Generate analytical narrative bullets for province breakdown."""
    bullets = []
    if not table:
        return bullets

    worst = table[0]
    bullets.append(
        f"**{worst['province']}** is the most severely affected province "
        f"(Phase {worst['regional_phase']} – {worst['severity_label']}) with "
        f"{fmt_num(worst['population'])} people across "
        f"{worst['wards']} wards assessed."
    )

    # Pillar concerns across provinces
    pillar_maxes = defaultdict(lambda: ("", 0))
    for row in table:
        for p in PILLAR_NAMES:
            key = f"pillar_{p.lower().replace(' ', '_')}"
            val = row.get(key, 0)
            if val > pillar_maxes[p][1]:
                pillar_maxes[p] = (row["province"], val)

    for p in PILLAR_NAMES:
        province, val = pillar_maxes[p]
        if val >= 4.0:
            bullets.append(
                f"**{p}** is at critical levels in {province} (score {val:.0f}/5)."
            )
        elif val >= 3.0:
            bullets.append(
                f"**{p}** is a concern in {province} (score {val:.0f}/5)."
            )

    # Phase 4+ concentration
    emergency_count = 0
    for row in table:
        g = geo.get(row["province"], {})
        ph4plus = g.get("phase_counts", {}).get(4, 0) + g.get("phase_counts", {}).get(5, 0)
        emergency_count += ph4plus

    if emergency_count:
        bullets.append(
            f"**{emergency_count} wards** are classified Phase 4+ (High/Extreme impact)."
        )

    return bullets


# ── Constituency-level analysis ──

def analyze_by_constituency(severity_rows, ward_report_agg):
    """Produce constituency-level analysis.

    Returns same structure as analyze_by_province.
    """
    geo = aggregate_by_geography(severity_rows, "constituency")

    table = []
    for const, g in sorted(geo.items(), key=lambda x: -x[1]["regional_phase"]):
        row = {
            "constituency": const,
            "wards": g["ward_count"],
            "population": g["pop"],
            "regional_phase": g["regional_phase"],
            "severity_label": SEVERITY_SHORT.get(g["regional_phase"], ""),
            "phase_distribution": ", ".join(
                f"Ph{p}: {c}" for p, c in sorted(g["phase_counts"].items(), reverse=True)
            ),
            "worst_pillar": _worst_pillar(g["pillar_avgs"]),
        }
        for p in PILLAR_NAMES:
            row[f"pillar_{p.lower().replace(' ', '_')}"] = g["pillar_avgs"].get(p, 0)
        table.append(row)

    narrative = _constituency_narrative(table, geo)
    chart_data = {
        "labels": [r["constituency"] for r in table],
        "regional_phase": [r["regional_phase"] for r in table],
        "population": [r["population"] for r in table],
        "pillar_data": {
            p: [r.get(f"pillar_{p.lower().replace(' ', '_')}", 0) for r in table]
            for p in PILLAR_NAMES
        },
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _constituency_narrative(table, geo):
    bullets = []
    if not table:
        return bullets
    worst = table[0]
    bullets.append(
        f"**{worst['constituency']}** is the most affected constituency "
        f"(Phase {worst['regional_phase']} – {worst['severity_label']}, "
        f"{worst['wards']} wards, pop. {fmt_num(worst['population'])})."
    )
    # Highlight constituencies with uniform high severity
    for row in table:
        g = geo.get(row["constituency"], {})
        total = g.get("count", 0) or g.get("ward_count", 0)
        ph4plus = g.get("phase_counts", {}).get(4, 0) + g.get("phase_counts", {}).get(5, 0)
        if total and ph4plus / total >= 0.5 and total >= 2:
            bullets.append(
                f"**{row['constituency']}**: {ph4plus}/{total} wards at Phase 4+, "
                f"indicating widespread emergency conditions."
            )
    return bullets


# ── Ward detail table ──

def build_ward_table(severity_rows, ward_report_agg):
    """Build a detailed ward-level table combining severity + IDA data.

    Returns list of row-dicts sorted by severity (descending).
    """
    table = []
    for row in severity_rows:
        ward = row["ward"]
        ida = ward_report_agg.get(ward, {})
        pillars = _parse_pillars(row.get("justification", ""))

        h_total = (ida.get("h_minor", 0) + ida.get("h_moderate", 0) +
                   ida.get("h_significant", 0) + ida.get("h_destroyed", 0))

        r = {
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "adm3_pcode": row.get("adm3_pcode", ""),
            "population_assessed": row.get("population_assessed", 0),
            "severity_phase": row["severity_phase"],
            "severity_label": row.get("severity_label", ""),
            "confidence": row.get("confidence", ""),
            "source_type": row.get("source_type", ""),
            # IDA totals
            "ida_records": ida.get("records", 0),
            "ida_pop": ida.get("pop", 0),
            "ida_dead": ida.get("dead", 0),
            "ida_injured": ida.get("injured", 0),
            "ida_missing": ida.get("missing", 0),
            "ida_h_minor": ida.get("h_minor", 0),
            "ida_h_moderate": ida.get("h_moderate", 0),
            "ida_h_significant": ida.get("h_significant", 0),
            "ida_h_destroyed": ida.get("h_destroyed", 0),
            "ida_h_total": h_total,
            "ida_pct_damaged": pct(h_total, ida.get("houses", 0)) if ida.get("houses") else 0,
            # Pillars
            **{f"pillar_{p.lower().replace(' ', '_')}": pillars.get(p, 0)
               for p in PILLAR_NAMES},
        }
        table.append(r)

    table.sort(key=lambda x: (-x["severity_phase"], x["ward"]))
    return table


# ── Pillar helpers ──

def _worst_pillar(pillar_avgs):
    """Return the name of the pillar with the highest average score."""
    if not pillar_avgs:
        return ""
    worst = max(pillar_avgs.items(), key=lambda x: x[1])
    return f"{worst[0]} ({worst[1]:.0f})"
