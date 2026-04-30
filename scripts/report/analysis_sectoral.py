"""Sectoral analysis — Housing, Displacement, WASH, Food Security, Health, Mortality.

Each sector function produces tables, narrative bullets, and chart data
structured for rendering by the export module.
"""

from collections import Counter, defaultdict

from .core import (
    PILLAR_NAMES, SEVERITY_LABELS, si, sf, pct, fmt_num, _parse_pillars,
)


# ── Housing ──

def analyze_housing(severity_rows, muni_agg, cop_agg=None, wfp_agg=None):
    """Housing damage analysis with satellite triangulation.

    Returns {table, narrative, chart_data, summary_stats}.
    """
    table = []
    totals = {"ok": 0, "minor": 0, "major": 0, "destroyed": 0}

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        muni = row["adm2_name"]
        ida = muni_agg.get(muni, {})
        h_ok = ida.get("h_ok", 0)
        h_min = ida.get("h_minor", 0)
        h_maj = ida.get("h_major", 0)
        h_dst = ida.get("h_destroyed", 0)
        h_total = h_ok + h_min + h_maj + h_dst

        totals["ok"] += h_ok
        totals["minor"] += h_min
        totals["major"] += h_maj
        totals["destroyed"] += h_dst

        # Satellite
        pcode = row["adm2_pcode"]
        cop = (cop_agg or {}).get(pcode, {})
        wfp = (wfp_agg or {}).get(pcode, {})

        pillars = _parse_pillars(row.get("justification", ""))

        table.append({
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Housing", 0),
            "h_ok": h_ok,
            "h_minor": h_min,
            "h_major": h_maj,
            "h_destroyed": h_dst,
            "h_total": h_total,
            "pct_damaged": pct(h_min + h_maj + h_dst, h_total),
            "cop_damaged": cop.get("damaged", 0) + cop.get("destroyed", 0),
            "cop_total": cop.get("total", 0),
            "wfp_damaged": wfp.get("damaged", 0),
            "wfp_total": wfp.get("total", 0),
        })

    grand_total = totals["ok"] + totals["minor"] + totals["major"] + totals["destroyed"]
    summary = {
        **totals,
        "total": grand_total,
        "damaged_total": totals["minor"] + totals["major"] + totals["destroyed"],
        "pct_damaged": pct(
            totals["minor"] + totals["major"] + totals["destroyed"], grand_total),
        "pct_destroyed": pct(totals["destroyed"], grand_total),
    }

    narrative = _housing_narrative(table, summary)

    chart_data = {
        "labels": [r["municipality"] for r in table if r["h_total"] > 0],
        "minor": [r["h_minor"] for r in table if r["h_total"] > 0],
        "major": [r["h_major"] for r in table if r["h_total"] > 0],
        "destroyed": [r["h_destroyed"] for r in table if r["h_total"] > 0],
        "pie_data": {
            "Undamaged": totals["ok"],
            "Minor damage": totals["minor"],
            "Major damage": totals["major"],
            "Destroyed": totals["destroyed"],
        },
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data,
            "summary": summary}


def _housing_narrative(table, summary):
    bullets = []
    if summary["total"]:
        bullets.append(
            f"Of **{fmt_num(summary['total'])} houses** assessed, "
            f"**{fmt_num(summary['damaged_total'])}** ({summary['pct_damaged']:.0f}%) "
            f"sustained damage — including **{fmt_num(summary['destroyed'])} destroyed** "
            f"({summary['pct_destroyed']:.0f}%)."
        )

    # Worst municipalities
    worst = [r for r in table if r["pct_damaged"] >= 80 and r["h_total"] > 0]
    if worst:
        names = ", ".join(r["municipality"] for r in worst[:5])
        bullets.append(
            f"Municipalities with ≥80% housing damage: **{names}**."
        )

    # Satellite corroboration
    sat_rows = [r for r in table if r["cop_total"] > 0]
    if sat_rows:
        bullets.append(
            f"Copernicus EMS satellite imagery covers **{len(sat_rows)} municipalities**, "
            f"enabling cross-validation of IDA self-reported damage."
        )

    return bullets


# ── Displacement ──

def analyze_displacement(severity_rows, muni_agg):
    """Displacement analysis by municipality."""
    table = []
    total_disp = 0
    total_pop = 0

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        muni = row["adm2_name"]
        ida = muni_agg.get(muni, {})
        pop = ida.get("pop", 0)
        disp = ida.get("disp_pop", 0)
        total_disp += disp
        total_pop += pop

        pillars = _parse_pillars(row.get("justification", ""))

        table.append({
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Displacement", 0),
            "pop_assessed": pop,
            "hh_assessed": ida.get("hh", 0),
            "disp_pop": disp,
            "disp_hh": ida.get("disp_hh", 0),
            "pct_displaced": pct(disp, pop),
        })

    summary = {
        "total_displaced": total_disp,
        "total_pop": total_pop,
        "pct_displaced": pct(total_disp, total_pop),
    }

    narrative = []
    if total_disp:
        narrative.append(
            f"**{fmt_num(total_disp)} people displaced** "
            f"({summary['pct_displaced']:.0f}% of assessed population)."
        )
    high_disp = [r for r in table if r["pct_displaced"] >= 50 and r["pop_assessed"] > 0]
    if high_disp:
        names = ", ".join(r["municipality"] for r in high_disp[:5])
        narrative.append(
            f"Municipalities with ≥50% displacement: **{names}**."
        )

    chart_data = {
        "labels": [r["municipality"] for r in table if r["pop_assessed"] > 0],
        "displaced": [r["disp_pop"] for r in table if r["pop_assessed"] > 0],
        "remaining": [r["pop_assessed"] - r["disp_pop"]
                      for r in table if r["pop_assessed"] > 0],
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data,
            "summary": summary}


# ── WASH ──

def analyze_wash(severity_rows, muni_agg):
    """WASH (Water, Sanitation, Hygiene) analysis."""
    table = []
    total_no_water = 0
    total_records = 0

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        muni = row["adm2_name"]
        ida = muni_agg.get(muni, {})
        no_water = ida.get("water_safe_no", 0)
        records = ida.get("records", 0)
        total_no_water += no_water
        total_records += records

        pillars = _parse_pillars(row.get("justification", ""))

        table.append({
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("WASH", 0),
            "records": records,
            "water_safe_no": no_water,
            "pct_no_safe_water": pct(no_water, records),
        })

    narrative = []
    critical_wash = [r for r in table if r["pillar_score"] >= 4]
    if critical_wash:
        narrative.append(
            f"**{len(critical_wash)} municipalities** have critical WASH scores (4-5/5) "
            f"— indicating severely disrupted water and sanitation services."
        )
    # WASH is universal issue in Pacific islands post-cyclone
    high_wash = [r for r in table if r["pillar_score"] >= 3]
    if high_wash:
        pct_val = pct(len(high_wash), len(table))
        narrative.append(
            f"WASH is affected in {len(high_wash)}/{len(table)} municipalities "
            f"({pct_val:.0f}%), consistent with typical post-cyclone freshwater "
            f"contamination and infrastructure damage."
        )

    chart_data = {
        "labels": [r["municipality"] for r in table],
        "pillar_scores": [r["pillar_score"] for r in table],
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data}


# ── Food Security ──

def analyze_food_security(severity_rows, muni_agg):
    """Food security and agriculture analysis."""
    table = []
    food_duration_counts = Counter()

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        muni = row["adm2_name"]
        ida = muni_agg.get(muni, {})
        durations = ida.get("food_durations", [])
        for fd in durations:
            food_duration_counts[fd] += 1

        pillars = _parse_pillars(row.get("justification", ""))

        # Worst food duration for this municipality
        dur_rank = {
            "Less than a week": 5, "One week": 4, "Two weeks": 3,
            "Three weeks": 2, "Four weeks or longer": 1,
        }
        worst_dur = ""
        worst_score = 0
        for fd in durations:
            s = dur_rank.get(fd, 0)
            if s > worst_score:
                worst_score = s
                worst_dur = fd

        table.append({
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Food Security", 0),
            "worst_food_duration": worst_dur,
            "food_duration_score": worst_score,
        })

    narrative = []
    critical_food = [r for r in table if r["pillar_score"] >= 4]
    if critical_food:
        names = ", ".join(r["municipality"] for r in critical_food[:5])
        narrative.append(
            f"**{len(critical_food)} municipalities** face critical food insecurity "
            f"(score 4-5/5): **{names}**."
        )
    acute = food_duration_counts.get("Less than a week", 0) + food_duration_counts.get("One week", 0)
    if acute:
        narrative.append(
            f"**{acute} IDA records** report food supply ≤1 week, indicating "
            f"acute food insecurity requiring immediate response."
        )

    chart_data = {
        "labels": [r["municipality"] for r in table],
        "pillar_scores": [r["pillar_score"] for r in table],
        "food_duration_dist": dict(food_duration_counts),
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data}


# ── Health ──

def analyze_health(severity_rows, muni_agg):
    """Health access, casualties, and wellbeing analysis."""
    table = []
    total_dead = 0
    total_injured = 0
    total_missing = 0
    total_sick = 0

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        muni = row["adm2_name"]
        ida = muni_agg.get(muni, {})
        dead = ida.get("dead", 0)
        injured = ida.get("injured", 0)
        missing = ida.get("missing", 0)
        sick = ida.get("sick", 0)
        total_dead += dead
        total_injured += injured
        total_missing += missing
        total_sick += sick

        pillars = _parse_pillars(row.get("justification", ""))

        table.append({
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Health", 0),
            "pop_assessed": ida.get("pop", 0),
            "dead": dead,
            "injured": injured,
            "missing": missing,
            "sick": sick,
            "health_access_no": ida.get("health_no", 0),
        })

    summary = {
        "total_dead": total_dead,
        "total_injured": total_injured,
        "total_missing": total_missing,
        "total_sick": total_sick,
    }

    narrative = []
    if total_dead:
        narrative.append(
            f"**{total_dead} deaths**, **{total_injured} injured**, "
            f"**{total_missing} missing** reported across assessed municipalities."
        )
    no_health = [r for r in table if r["health_access_no"] > 0]
    if no_health:
        narrative.append(
            f"**{len(no_health)} municipalities** report no access to health services."
        )
    critical = [r for r in table if r["pillar_score"] >= 4]
    if critical:
        names = ", ".join(r["municipality"] for r in critical[:5])
        narrative.append(
            f"Critical health scores (4-5/5) in: **{names}**."
        )

    chart_data = {
        "labels": [r["municipality"] for r in table if r["pop_assessed"] > 0],
        "dead": [r["dead"] for r in table if r["pop_assessed"] > 0],
        "injured": [r["injured"] for r in table if r["pop_assessed"] > 0],
        "missing": [r["missing"] for r in table if r["pop_assessed"] > 0],
        "sick": [r["sick"] for r in table if r["pop_assessed"] > 0],
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data,
            "summary": summary}


# ── Mortality ──

def analyze_mortality(severity_rows, muni_agg):
    """Mortality rate analysis by municipality."""
    table = []
    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        muni = row["adm2_name"]
        ida = muni_agg.get(muni, {})
        pop = ida.get("pop", 0)
        dead = ida.get("dead", 0)
        rate = (dead / pop * 1000) if pop > 0 else 0

        pillars = _parse_pillars(row.get("justification", ""))

        table.append({
            "municipality": muni,
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Mortality", 0),
            "pop_assessed": pop,
            "deaths": dead,
            "mortality_rate_per_1000": round(rate, 2),
        })

    narrative = []
    high_mort = [r for r in table if r["mortality_rate_per_1000"] >= 1.0]
    if high_mort:
        names = ", ".join(
            f"{r['municipality']} ({r['mortality_rate_per_1000']:.1f}/1000)"
            for r in high_mort[:5]
        )
        narrative.append(
            f"Elevated mortality rates (≥1/1000): {names}."
        )

    chart_data = {
        "labels": [r["municipality"] for r in table if r["deaths"] > 0],
        "rates": [r["mortality_rate_per_1000"] for r in table if r["deaths"] > 0],
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data}


# ── Cross-pillar severity heatmap data ──

def build_pillar_heatmap(severity_rows):
    """Build pillar-score matrix for heatmap visualization.

    Returns {
        "municipalities": [name, ...],
        "pillars": [pillar_name, ...],
        "scores": [[score, ...], ...],  # rows = munis, cols = pillars
        "phases": [phase, ...],
    }
    """
    munis = []
    scores = []
    phases = []

    for row in sorted(severity_rows, key=lambda x: (-x["severity_phase"], x["adm2_name"])):
        pillars = _parse_pillars(row.get("justification", ""))
        if not pillars:
            continue
        munis.append(row["adm2_name"])
        phase = row["severity_phase"]
        phases.append(phase)
        # IDA Severity as first column, then the 6 pillar scores
        scores.append([phase] + [pillars.get(p, 0) for p in PILLAR_NAMES])

    return {
        "municipalities": munis,
        "pillars": ["IDA Severity"] + PILLAR_NAMES,
        "scores": scores,
        "phases": phases,
    }
