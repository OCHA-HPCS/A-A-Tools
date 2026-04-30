"""Geographic analysis — region, sub-group, and main/outer island breakdowns.

Produces structured analysis objects that the chart and export modules
consume.  Each analysis function returns a dict of tables (list-of-dicts)
ready for rendering.
"""

from collections import defaultdict

from .core import (
    PILLAR_NAMES, SEVERITY_LABELS, SEVERITY_SHORT, aggregate_by_geography,
    si, sf, pct, fmt_num, _parse_pillars,
)


# ── Region-level analysis ──

def analyze_by_region(severity_rows, muni_agg, cop_agg=None, wfp_agg=None):
    """Produce region-level summary table and narrative bullets.

    Returns {
        "table": [...],        # list of row-dicts for table rendering
        "narrative": [...],    # list of plain-text bullet strings
        "chart_data": {...},   # data for bar chart
    }
    """
    geo = aggregate_by_geography(severity_rows, "region")

    table = []
    for region, g in sorted(geo.items(), key=lambda x: -x[1]["regional_phase"]):
        phase_str = ", ".join(
            f"Ph{p}: {c}" for p, c in sorted(g["phase_counts"].items(), reverse=True)
        )
        # Satellite triangulation
        cop_dmg, wfp_dmg = _sat_totals_for_group(
            g["munis"], cop_agg, wfp_agg)

        row = {
            "region": region,
            "municipalities": g["muni_count"],
            "population": g["pop"],
            "regional_phase": g["regional_phase"],
            "severity_label": SEVERITY_SHORT.get(g["regional_phase"], ""),
            "phase_distribution": phase_str,
            "worst_pillar": _worst_pillar(g["pillar_avgs"]),
            "cop_structures_damaged": cop_dmg,
            "wfp_structures_damaged": wfp_dmg,
        }
        # Pillar averages
        for p in PILLAR_NAMES:
            row[f"pillar_{p.lower().replace(' ', '_')}"] = g["pillar_avgs"].get(p, 0)
        table.append(row)

    narrative = _region_narrative(table, geo)
    chart_data = _region_chart_data(table)
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _region_narrative(table, geo):
    """Generate analytical narrative bullets for region breakdown."""
    bullets = []
    if not table:
        return bullets

    worst = table[0]
    bullets.append(
        f"**{worst['region']}** is the most severely affected region "
        f"(Phase {worst['regional_phase']} – {worst['severity_label']}) with "
        f"{fmt_num(worst['population'])} people across "
        f"{worst['municipalities']} municipalities."
    )

    # Identify pillars of concern across regions
    pillar_maxes = defaultdict(lambda: ("", 0))
    for row in table:
        for p in PILLAR_NAMES:
            key = f"pillar_{p.lower().replace(' ', '_')}"
            val = row.get(key, 0)
            if val > pillar_maxes[p][1]:
                pillar_maxes[p] = (row["region"], val)

    for p in PILLAR_NAMES:
        region, val = pillar_maxes[p]
        if val >= 4.0:
            bullets.append(
                f"**{p}** is at critical levels in {region} (avg score {val:.1f}/5)."
            )
        elif val >= 3.0:
            bullets.append(
                f"**{p}** is a concern in {region} (avg score {val:.1f}/5)."
            )

    # Phase 4+ concentration
    emergency_count = 0
    emergency_pop = 0
    for row in table:
        g = geo.get(row["region"], {})
        ph4plus = g.get("phase_counts", {}).get(4, 0) + g.get("phase_counts", {}).get(5, 0)
        if ph4plus:
            emergency_count += ph4plus
            # Rough pop estimate
            emergency_pop += row["population"] * ph4plus // row["municipalities"]

    if emergency_count:
        bullets.append(
            f"**{emergency_count} municipalities** are classified Phase 4+ (High/Extreme impact), "
            f"affecting an estimated {fmt_num(emergency_pop)} people."
        )

    return bullets


def _region_chart_data(table):
    """Structure data for a region severity bar chart."""
    return {
        "labels": [r["region"] for r in table],
        "regional_phase": [r["regional_phase"] for r in table],
        "population": [r["population"] for r in table],
        "pillar_data": {
            p: [r.get(f"pillar_{p.lower().replace(' ', '_')}", 0) for r in table]
            for p in PILLAR_NAMES
        },
    }


# ── Sub-group analysis ──

def analyze_by_subgroup(severity_rows, muni_agg, cop_agg=None, wfp_agg=None):
    """Produce sub-group-level analysis (e.g. Northern Namoneas, Faichuk).

    Returns same structure as analyze_by_region.
    """
    geo = aggregate_by_geography(severity_rows, "sub_group")

    table = []
    for sg, g in sorted(geo.items(), key=lambda x: -x[1]["regional_phase"]):
        cop_dmg, wfp_dmg = _sat_totals_for_group(g["munis"], cop_agg, wfp_agg)
        row = {
            "sub_group": sg,
            "municipalities": g["muni_count"],
            "population": g["pop"],
            "regional_phase": g["regional_phase"],
            "severity_label": SEVERITY_SHORT.get(g["regional_phase"], ""),
            "phase_distribution": ", ".join(
                f"Ph{p}: {c}" for p, c in sorted(g["phase_counts"].items(), reverse=True)
            ),
            "worst_pillar": _worst_pillar(g["pillar_avgs"]),
            "cop_structures_damaged": cop_dmg,
            "wfp_structures_damaged": wfp_dmg,
        }
        for p in PILLAR_NAMES:
            row[f"pillar_{p.lower().replace(' ', '_')}"] = g["pillar_avgs"].get(p, 0)
        table.append(row)

    narrative = _subgroup_narrative(table, geo)
    chart_data = {
        "labels": [r["sub_group"] for r in table],
        "regional_phase": [r["regional_phase"] for r in table],
        "population": [r["population"] for r in table],
        "pillar_data": {
            p: [r.get(f"pillar_{p.lower().replace(' ', '_')}", 0) for r in table]
            for p in PILLAR_NAMES
        },
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _subgroup_narrative(table, geo):
    bullets = []
    if not table:
        return bullets
    worst = table[0]
    bullets.append(
        f"**{worst['sub_group']}** is the most affected sub-group "
        f"(Phase {worst['regional_phase']} – {worst['severity_label']}, "
        f"{worst['municipalities']} municipalities, "
        f"pop. {fmt_num(worst['population'])})."
    )
    # Highlight sub-groups with uniform high severity
    for row in table:
        g = geo.get(row["sub_group"], {})
        total = g.get("count", 0)
        ph4plus = g.get("phase_counts", {}).get(4, 0) + g.get("phase_counts", {}).get(5, 0)
        if total and ph4plus / total >= 0.5 and total >= 2:
            bullets.append(
                f"**{row['sub_group']}**: {ph4plus}/{total} municipalities at Phase 4+, "
                f"indicating widespread emergency conditions."
            )
    return bullets


# ── Main/Outer island analysis ──

def analyze_by_island_type(severity_rows, muni_agg, cop_agg=None, wfp_agg=None):
    """Compare Main vs Outer island municipalities.

    Returns analysis dict with table, narrative, chart_data.
    """
    geo = aggregate_by_geography(severity_rows, "main_outer")

    table = []
    for itype, g in sorted(geo.items()):
        cop_dmg, wfp_dmg = _sat_totals_for_group(g["munis"], cop_agg, wfp_agg)
        row = {
            "island_type": itype,
            "municipalities": g["muni_count"],
            "population": g["pop"],
            "regional_phase": g["regional_phase"],
            "severity_label": SEVERITY_SHORT.get(g["regional_phase"], ""),
            "phase_distribution": ", ".join(
                f"Ph{p}: {c}" for p, c in sorted(g["phase_counts"].items(), reverse=True)
            ),
            "worst_pillar": _worst_pillar(g["pillar_avgs"]),
            "cop_structures_damaged": cop_dmg,
            "wfp_structures_damaged": wfp_dmg,
        }
        for p in PILLAR_NAMES:
            row[f"pillar_{p.lower().replace(' ', '_')}"] = g["pillar_avgs"].get(p, 0)
        table.append(row)

    narrative = _island_type_narrative(table, geo)
    chart_data = {
        "labels": [r["island_type"] for r in table],
        "regional_phase": [r["regional_phase"] for r in table],
        "population": [r["population"] for r in table],
        "pillar_data": {
            p: [r.get(f"pillar_{p.lower().replace(' ', '_')}", 0) for r in table]
            for p in PILLAR_NAMES
        },
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _island_type_narrative(table, geo):
    bullets = []
    main_row = next((r for r in table if r["island_type"] == "Main"), None)
    outer_row = next((r for r in table if r["island_type"] == "Outer"), None)

    if main_row and outer_row:
        if main_row["regional_phase"] > outer_row["regional_phase"]:
            bullets.append(
                f"**Main islands** are more severely affected "
                f"(Phase {main_row['regional_phase']} – {main_row['severity_label']}) than "
                f"outer islands (Phase {outer_row['regional_phase']} – {outer_row['severity_label']})."
            )
        elif outer_row["regional_phase"] > main_row["regional_phase"]:
            bullets.append(
                f"**Outer islands** are more severely affected "
                f"(Phase {outer_row['regional_phase']} – {outer_row['severity_label']}) than "
                f"main islands (Phase {main_row['regional_phase']} – {main_row['severity_label']})."
            )
        else:
            bullets.append(
                f"Main and Outer islands show similar severity "
                f"(both Phase {main_row['regional_phase']} – {main_row['severity_label']})."
            )

        # WASH comparison
        main_wash = main_row.get("pillar_wash", 0)
        outer_wash = outer_row.get("pillar_wash", 0)
        if outer_wash >= 4.0:
            bullets.append(
                f"WASH conditions are critical on outer islands (avg {outer_wash:.1f}/5), "
                f"likely due to limited freshwater infrastructure and salt-water intrusion."
            )

    if outer_row:
        g = geo.get("Outer", {})
        ph4plus = g.get("phase_counts", {}).get(4, 0) + g.get("phase_counts", {}).get(5, 0)
        if ph4plus:
            bullets.append(
                f"{ph4plus} outer island municipalities are at Phase 4+ — "
                f"remoteness compounds response challenges."
            )

    return bullets


# ── Municipality detail table ──

def build_municipality_table(severity_rows, muni_agg, cop_agg=None, wfp_agg=None):
    """Build a detailed municipality-level table combining all data sources.

    Returns list of row-dicts sorted by severity (descending).
    """
    table = []
    for row in severity_rows:
        muni = row["adm2_name"]
        pcode = row["adm2_pcode"]
        ida = muni_agg.get(muni, {})

        # Satellite data
        cop_data = (cop_agg or {}).get(pcode, {})
        wfp_data = (wfp_agg or {}).get(pcode, {})

        pillars = _parse_pillars(row.get("justification", ""))
        h_total = (ida.get("h_ok", 0) + ida.get("h_minor", 0) +
                   ida.get("h_major", 0) + ida.get("h_destroyed", 0))

        r = {
            "pcode": pcode,
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "population_2024": row["population_2024_est"],
            "severity_phase": row["severity_phase"],
            "severity_label": row.get("severity_label", ""),
            "source_type": row.get("source_type", ""),
            # IDA totals
            "ida_records": ida.get("records", 0),
            "ida_pop": ida.get("pop", 0),
            "ida_dead": ida.get("dead", 0),
            "ida_injured": ida.get("injured", 0),
            "ida_displaced": ida.get("disp_pop", 0),
            "ida_h_destroyed": ida.get("h_destroyed", 0),
            "ida_h_damaged": ida.get("h_major", 0) + ida.get("h_minor", 0),
            "ida_h_total": h_total,
            "ida_pct_damaged": pct(
                ida.get("h_minor", 0) + ida.get("h_major", 0) + ida.get("h_destroyed", 0),
                h_total) if h_total else 0,
            # Satellite
            "cop_damaged": cop_data.get("damaged", 0) + cop_data.get("destroyed", 0),
            "cop_total": cop_data.get("total", 0),
            "wfp_damaged": wfp_data.get("damaged", 0),
            "wfp_total": wfp_data.get("total", 0),
            # Pillars
            **{f"pillar_{p.lower().replace(' ', '_')}": pillars.get(p, 0)
               for p in PILLAR_NAMES},
        }
        table.append(r)

    table.sort(key=lambda x: (-x["severity_phase"], x["municipality"]))
    return table


# ── Triangulation summary ──

def build_triangulation_summary(severity_rows, muni_agg, cop_agg, wfp_agg):
    """Compare IDA self-reported damage with satellite-detected damage.

    Returns list of row-dicts for municipalities where satellite data exists.
    """
    table = []
    for row in severity_rows:
        muni = row["adm2_name"]
        pcode = row["adm2_pcode"]
        ida = muni_agg.get(muni, {})
        cop = (cop_agg or {}).get(pcode, {})
        wfp = (wfp_agg or {}).get(pcode, {})

        if not cop and not wfp:
            continue

        ida_dmg = (ida.get("h_major", 0) + ida.get("h_destroyed", 0))
        ida_total = (ida.get("h_ok", 0) + ida.get("h_minor", 0) +
                     ida.get("h_major", 0) + ida.get("h_destroyed", 0))
        cop_dmg = cop.get("damaged", 0) + cop.get("destroyed", 0)
        cop_total = cop.get("total", 0)
        wfp_dmg = wfp.get("damaged", 0)
        wfp_total = wfp.get("total", 0)

        r = {
            "pcode": pcode,
            "municipality": muni,
            "severity_phase": row["severity_phase"],
            "ida_damaged": ida_dmg,
            "ida_total": ida_total,
            "ida_pct": pct(ida_dmg, ida_total),
            "cop_damaged": cop_dmg,
            "cop_total": cop_total,
            "cop_pct": pct(cop_dmg, cop_total),
            "wfp_damaged": wfp_dmg,
            "wfp_total": wfp_total,
            "wfp_pct": pct(wfp_dmg, wfp_total),
            "convergence": _convergence_label(
                pct(ida_dmg, ida_total),
                pct(cop_dmg, cop_total),
                pct(wfp_dmg, wfp_total),
            ),
        }
        table.append(r)

    table.sort(key=lambda x: (-x["severity_phase"], x["municipality"]))
    return table


def _convergence_label(ida_pct, cop_pct, wfp_pct):
    """Label data convergence across sources."""
    sources = [v for v in [ida_pct, cop_pct, wfp_pct] if v > 0]
    if len(sources) < 2:
        return "Single source"
    avg = sum(sources) / len(sources)
    spread = max(sources) - min(sources)
    if spread < 15:
        return "Strong convergence"
    elif spread < 30:
        return "Moderate convergence"
    else:
        return "Divergent — needs review"


# ── Private helpers ──

def _worst_pillar(pillar_avgs):
    """Return the pillar with the highest average score."""
    if not pillar_avgs:
        return ""
    worst = max(pillar_avgs.items(), key=lambda x: x[1])
    return f"{worst[0]} ({worst[1]:.1f})"


def _sat_totals_for_group(muni_names, cop_agg, wfp_agg):
    """Sum satellite damage counts for a list of municipality names."""
    cop_total = 0
    wfp_total = 0
    # cop_agg/wfp_agg are keyed by pcode, so we can't directly use names
    # For now return 0s; proper implementation needs pcode lookup
    return cop_total, wfp_total
