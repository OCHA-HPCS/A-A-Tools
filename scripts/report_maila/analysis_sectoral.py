"""Sectoral analysis — Housing, Services Access, Food Security, Health, Infrastructure, Mortality.

Adapted for the Solomon Islands IDA form which uses:
  - 4-tier housing damage (minor/moderate/significant/destroyed)
  - Service access levels (Severe/Moderate/Low/No Problem)
  - Food garden damage levels
  - Infrastructure condition categories
  - Health facility functionality

Each sector function produces tables, narrative bullets, and chart data.
"""

from collections import Counter, defaultdict

from .core import (
    PILLAR_NAMES, SEVERITY_LABELS, si, sf, pct, fmt_num, _parse_pillars,
)


# ── Housing ──

def analyze_housing(severity_rows, ward_report_agg):
    """Housing damage analysis — 4-tier damage classification.

    Returns {table, narrative, chart_data, summary_stats}.
    """
    table = []
    totals = {"minor": 0, "moderate": 0, "significant": 0, "destroyed": 0, "houses": 0}

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        ward = row["ward"]
        ida = ward_report_agg.get(ward, {})
        h_minor = ida.get("h_minor", 0)
        h_mod = ida.get("h_moderate", 0)
        h_sig = ida.get("h_significant", 0)
        h_dst = ida.get("h_destroyed", 0)
        houses = ida.get("houses", 0)
        h_total_dmg = h_minor + h_mod + h_sig + h_dst

        totals["minor"] += h_minor
        totals["moderate"] += h_mod
        totals["significant"] += h_sig
        totals["destroyed"] += h_dst
        totals["houses"] += houses

        pillars = _parse_pillars(row.get("justification", ""))

        table.append({
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Housing", 0),
            "houses": houses,
            "h_minor": h_minor,
            "h_moderate": h_mod,
            "h_significant": h_sig,
            "h_destroyed": h_dst,
            "h_total_damaged": h_total_dmg,
            "pct_damaged": pct(h_total_dmg, houses),
            "pop_assessed": row.get("population_assessed", 0),
        })

    total_damaged = totals["minor"] + totals["moderate"] + totals["significant"] + totals["destroyed"]
    summary = {
        **totals,
        "total_damaged": total_damaged,
        "pct_damaged": pct(total_damaged, totals["houses"]),
        "pct_destroyed": pct(totals["destroyed"], totals["houses"]),
        "pct_significant_plus": pct(
            totals["significant"] + totals["destroyed"], totals["houses"]),
    }

    narrative = _housing_narrative(table, summary)

    chart_data = {
        "labels": [r["ward"] for r in table if r["houses"] > 0],
        "minor": [r["h_minor"] for r in table if r["houses"] > 0],
        "moderate": [r["h_moderate"] for r in table if r["houses"] > 0],
        "significant": [r["h_significant"] for r in table if r["houses"] > 0],
        "destroyed": [r["h_destroyed"] for r in table if r["houses"] > 0],
        "pie_data": {
            "Undamaged": max(0, totals["houses"] - total_damaged),
            "Minor damage": totals["minor"],
            "Moderate damage": totals["moderate"],
            "Significant damage": totals["significant"],
            "Destroyed": totals["destroyed"],
        },
    }

    return {"table": table, "narrative": narrative, "chart_data": chart_data,
            "summary": summary}


def _housing_narrative(table, summary):
    bullets = []
    if summary["houses"]:
        bullets.append(
            f"Of **{fmt_num(summary['houses'])} houses** assessed, "
            f"**{fmt_num(summary['total_damaged'])}** ({summary['pct_damaged']:.0f}%) "
            f"sustained damage — including **{fmt_num(summary['destroyed'])} destroyed** "
            f"({summary['pct_destroyed']:.0f}%) and "
            f"**{fmt_num(summary['significant'])} significantly damaged** "
            f"({pct(summary['significant'], summary['houses']):.0f}%)."
        )

    # Worst wards
    worst = [r for r in table if r["pct_damaged"] >= 80 and r["houses"] > 0]
    if worst:
        names = ", ".join(r["ward"] for r in worst[:5])
        bullets.append(
            f"Wards with ≥80% housing damage: **{names}**."
        )

    return bullets


# ── Services Access ──

def analyze_services_access(severity_rows, recs):
    """Services access analysis using traffic-light indicators.

    Returns {table, narrative, chart_data}.
    """
    from ida_maila.core import SVC_COLS

    # Aggregate services by ward
    ward_svc = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for r in recs:
        w = r["ward_clean"]
        for key, label in SVC_COLS:
            val = r.get(key, "")
            if val:
                ward_svc[w][label][val] += 1

    table = []
    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        ward = row["ward"]
        pillars = _parse_pillars(row.get("justification", ""))
        svc_data = ward_svc.get(ward, {})

        # Count services with Severe/Moderate access
        impaired_count = 0
        total_checks = 0
        for label, vals in svc_data.items():
            total = sum(vals.values())
            severe = vals.get("Severe", 0) + vals.get("Moderate", 0)
            if total > 0:
                total_checks += 1
                if severe > 0:
                    impaired_count += 1

        table.append({
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Services Access", 0),
            "services_checked": total_checks,
            "services_impaired": impaired_count,
            "pct_impaired": pct(impaired_count, total_checks) if total_checks else 0,
            "svc_detail": dict(svc_data),
            "pop_assessed": row.get("population_assessed", 0),
        })

    narrative = _services_narrative(table)
    chart_data = {
        "labels": [r["ward"] for r in table],
        "impaired": [r["services_impaired"] for r in table],
        "total": [r["services_checked"] for r in table],
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _services_narrative(table):
    bullets = []
    total_wards = len(table)
    impaired_wards = sum(1 for r in table if r["services_impaired"] > 0)
    if total_wards:
        bullets.append(
            f"**{impaired_wards} of {total_wards} wards** report impaired access "
            f"(Severe or Moderate) to at least one essential service."
        )
    # Worst wards
    worst = [r for r in table if r["pct_impaired"] >= 50]
    if worst:
        names = ", ".join(r["ward"] for r in worst[:5])
        bullets.append(
            f"Wards with ≥50% services impaired: **{names}**."
        )
    return bullets


# ── Food Security ──

def analyze_food_security(severity_rows, recs):
    """Food security analysis — garden damage + food service access.

    Returns {table, narrative, chart_data}.
    """
    from ida_maila.severity import FOOD_DAMAGE_SCORE

    ward_food = defaultdict(lambda: {
        "garden_damage_counts": defaultdict(int),
        "worst_damage": "",
        "worst_score": 1,
        "food_svc_impaired": 0,
        "n": 0,
    })
    for r in recs:
        w = r["ward_clean"]
        wf = ward_food[w]
        wf["n"] += 1
        fg = r.get("food_garden_damage", "")
        if fg:
            wf["garden_damage_counts"][fg] += 1
            score = FOOD_DAMAGE_SCORE.get(fg, 1)
            if score > wf["worst_score"]:
                wf["worst_score"] = score
                wf["worst_damage"] = fg
        if r.get("svc_food") in ("Severe", "Moderate"):
            wf["food_svc_impaired"] += 1

    table = []
    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        ward = row["ward"]
        pillars = _parse_pillars(row.get("justification", ""))
        wf = ward_food.get(ward, {})

        table.append({
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Food Security", 0),
            "worst_damage": wf.get("worst_damage", ""),
            "worst_score": wf.get("worst_score", 1),
            "food_svc_impaired": wf.get("food_svc_impaired", 0),
            "n_records": wf.get("n", 0),
            "pct_food_svc_impaired": pct(
                wf.get("food_svc_impaired", 0),
                wf.get("n", 0)) if wf.get("n") else 0,
            "pop_assessed": row.get("population_assessed", 0),
        })

    narrative = _food_narrative(table)
    # Garden damage distribution
    damage_dist = defaultdict(int)
    for wf in ward_food.values():
        for dmg, cnt in wf["garden_damage_counts"].items():
            damage_dist[dmg] += cnt

    chart_data = {
        "labels": [r["ward"] for r in table],
        "scores": [r["worst_score"] for r in table],
        "garden_damage_dist": dict(damage_dist),
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _food_narrative(table):
    bullets = []
    severe = [r for r in table if r["worst_score"] >= 4]
    if severe:
        names = ", ".join(r["ward"] for r in severe[:5])
        bullets.append(
            f"**{len(severe)} wards** report significant or complete food garden damage, "
            f"threatening food security: **{names}**."
        )
    impaired = [r for r in table if r["pct_food_svc_impaired"] >= 50]
    if impaired:
        bullets.append(
            f"**{len(impaired)} wards** have ≥50% communities reporting "
            f"Severe/Moderate food access constraints."
        )
    return bullets


# ── Health ──

def analyze_health(severity_rows, recs, ward_report_agg):
    """Health analysis — facility functionality + health service access + casualties.

    Returns {table, narrative, chart_data}.
    """
    ward_health = defaultdict(lambda: {
        "health_not_func": 0,
        "health_svc_impaired": 0,
        "n": 0,
    })
    for r in recs:
        w = r["ward_clean"]
        wh = ward_health[w]
        wh["n"] += 1
        if r.get("health_functioning") == "No":
            wh["health_not_func"] += 1
        if r.get("svc_health") in ("Severe", "Moderate"):
            wh["health_svc_impaired"] += 1

    table = []
    total_dead = 0
    total_injured = 0
    total_missing = 0

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        ward = row["ward"]
        pillars = _parse_pillars(row.get("justification", ""))
        wh = ward_health.get(ward, {})
        ida = ward_report_agg.get(ward, {})

        dead = ida.get("dead", 0)
        injured = ida.get("injured", 0)
        missing = ida.get("missing", 0)
        total_dead += dead
        total_injured += injured
        total_missing += missing

        table.append({
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Health", 0),
            "dead": dead,
            "injured": injured,
            "missing": missing,
            "health_not_func": wh.get("health_not_func", 0),
            "health_svc_impaired": wh.get("health_svc_impaired", 0),
            "n_records": wh.get("n", 0),
            "pop_assessed": row.get("population_assessed", 0),
        })

    narrative = _health_narrative(table, total_dead, total_injured, total_missing)
    chart_data = {
        "labels": [r["ward"] for r in table],
        "dead": [r["dead"] for r in table],
        "injured": [r["injured"] for r in table],
        "missing": [r["missing"] for r in table],
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data,
            "totals": {"dead": total_dead, "injured": total_injured,
                       "missing": total_missing}}


def _health_narrative(table, dead, injured, missing):
    bullets = []
    if dead or injured or missing:
        bullets.append(
            f"Across all assessed wards: **{dead} fatalities**, **{injured} injured**, "
            f"**{missing} missing**."
        )
    no_func = [r for r in table if r["health_not_func"] > 0]
    if no_func:
        names = ", ".join(r["ward"] for r in no_func[:5])
        bullets.append(
            f"**{len(no_func)} wards** report non-functioning health facilities: **{names}**."
        )
    return bullets


# ── Infrastructure ──

def analyze_infrastructure(severity_rows, recs):
    """Infrastructure condition analysis — roads, wharves, bridges, etc.

    Returns {table, narrative, chart_data}.
    """
    from ida_maila.core import INFRA_COLS

    BAD_INFRA = {"Destroyed", "Damaged and not accessible"}

    ward_infra = defaultdict(lambda: {
        "total_checks": 0, "destroyed": 0,
        "detail": defaultdict(lambda: defaultdict(int)),
        "n": 0,
    })
    for r in recs:
        w = r["ward_clean"]
        wi = ward_infra[w]
        wi["n"] += 1
        for key, label in INFRA_COLS:
            val = r.get(key, "")
            if val and val != "Community does not have this infrastructure":
                wi["total_checks"] += 1
                wi["detail"][label][val] += 1
                if val in BAD_INFRA:
                    wi["destroyed"] += 1

    table = []
    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        ward = row["ward"]
        pillars = _parse_pillars(row.get("justification", ""))
        wi = ward_infra.get(ward, {})

        table.append({
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Infrastructure", 0),
            "infra_total_checks": wi.get("total_checks", 0),
            "infra_destroyed": wi.get("destroyed", 0),
            "pct_destroyed": pct(wi.get("destroyed", 0), wi.get("total_checks", 0)),
            "pop_assessed": row.get("population_assessed", 0),
        })

    narrative = _infrastructure_narrative(table)
    chart_data = {
        "labels": [r["ward"] for r in table],
        "destroyed": [r["infra_destroyed"] for r in table],
        "total": [r["infra_total_checks"] for r in table],
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _infrastructure_narrative(table):
    bullets = []
    severe = [r for r in table if r["pct_destroyed"] >= 50]
    if severe:
        names = ", ".join(r["ward"] for r in severe[:5])
        bullets.append(
            f"**{len(severe)} wards** report ≥50% infrastructure destroyed or "
            f"inaccessible: **{names}**."
        )
    total_checks = sum(r["infra_total_checks"] for r in table)
    total_destroyed = sum(r["infra_destroyed"] for r in table)
    if total_checks:
        bullets.append(
            f"Overall, **{total_destroyed} of {total_checks}** infrastructure items assessed "
            f"({pct(total_destroyed, total_checks):.0f}%) are destroyed or inaccessible."
        )
    return bullets


# ── Mortality ──

def analyze_mortality(severity_rows, ward_report_agg):
    """Mortality analysis — dead + missing per 1,000 population.

    Returns {table, narrative, chart_data}.
    """
    table = []
    total_dead = 0
    total_missing = 0
    total_pop = 0

    for row in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        ward = row["ward"]
        ida = ward_report_agg.get(ward, {})
        pillars = _parse_pillars(row.get("justification", ""))

        dead = ida.get("dead", 0)
        missing = ida.get("missing", 0)
        pop = row.get("population_assessed", 0)
        total_dead += dead
        total_missing += missing
        total_pop += pop

        rate = (dead + missing) / pop * 1000 if pop else 0

        table.append({
            "ward": ward,
            "province": row.get("province", ""),
            "constituency": row.get("constituency", ""),
            "severity_phase": row["severity_phase"],
            "pillar_score": pillars.get("Mortality", 0),
            "dead": dead,
            "missing": missing,
            "pop_assessed": pop,
            "rate_per_1000": round(rate, 2),
        })

    narrative = _mortality_narrative(table, total_dead, total_missing, total_pop)
    chart_data = {
        "labels": [r["ward"] for r in table],
        "rate": [r["rate_per_1000"] for r in table],
    }
    return {"table": table, "narrative": narrative, "chart_data": chart_data}


def _mortality_narrative(table, dead, missing, pop):
    bullets = []
    overall_rate = (dead + missing) / pop * 1000 if pop else 0
    bullets.append(
        f"Overall mortality + missing rate: **{overall_rate:.1f} per 1,000** "
        f"({dead} dead, {missing} missing across {fmt_num(pop)} assessed population)."
    )
    high_rate = [r for r in table if r["rate_per_1000"] >= 3.0]
    if high_rate:
        names = ", ".join(f"{r['ward']} ({r['rate_per_1000']:.1f}‰)" for r in high_rate[:5])
        bullets.append(
            f"Wards with elevated mortality rates (≥3.0/1,000): **{names}**."
        )
    return bullets


# ── Pillar heatmap ──

def build_pillar_heatmap(severity_rows):
    """Build a ward × pillar matrix for heatmap chart.

    Returns {wards, pillars, matrix} where matrix[i][j] is score.
    """
    wards = []
    matrix = []
    for row in sorted(severity_rows, key=lambda x: (-x["severity_phase"], x["ward"])):
        pillars = _parse_pillars(row.get("justification", ""))
        wards.append(row["ward"])
        matrix.append([pillars.get(p, 0) for p in PILLAR_NAMES])

    return {"wards": wards, "pillars": PILLAR_NAMES, "matrix": matrix}
