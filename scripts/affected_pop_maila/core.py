"""Core data loading and scenario computation for affected population estimates.

TC Maila — Solomon Islands (Choiseul, Western, Rennell-Bell provinces).

Reads maila_severity.csv and IDA ward-level housing damage data to compute
affected population under multiple scenarios.  A minimum threshold is applied
per ward based on directly observed housing damage:

1. **Housing damage** – the affected population is never less than the
   number of people whose houses were damaged (moderate + significant +
   destroyed) according to direct IDA field-assessment figures.

Unlike the Chuuk analysis, Solomon Islands IDA does not include a separate
displacement field.  No satellite imagery data (Copernicus/WFP) is currently
available for TC Maila.
"""

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
SEV_PATH = BASE / "data" / "events" / "maila-slb" / "severity" / "maila_severity.csv"

# ── Scenario definitions ──
# Each scenario maps severity phase → fraction of population considered affected.

SCENARIOS = {
    "Severity – Lower Bound": {
        "description": (
            "Based on IDA severity phases only. Counts full population in Phase 4 "
            "(High impact) areas, applies a 70% fraction for Phase 3 (Moderate), "
            "20% for Phase 2 (Low), and excludes Phase 1 (Minimal). A minimum "
            "threshold based on directly observed housing damage ensures that "
            "people who are directly affected are always counted. This produces "
            "the most conservative estimate."
        ),
        "fractions": {4: 1.00, 3: 0.70, 2: 0.20, 1: 0.00},
    },
    "Severity – Central": {
        "description": (
            "Based on IDA severity phases only. Applies 80% for Phase 3 and 30% "
            "for Phase 2, with a small 5% fraction for Phase 1 areas to account "
            "for indirect impacts (e.g. service disruption, food insecurity). "
            "A minimum threshold based on directly observed housing damage ensures "
            "that people who are directly affected are always counted."
        ),
        "fractions": {4: 1.00, 3: 0.80, 2: 0.30, 1: 0.05},
    },
    "Severity – Upper Bound": {
        "description": (
            "Recommended estimate. High-inclusion severity fractions: 95% of "
            "Phase 3, 60% of Phase 2, and 15% of Phase 1 populations are "
            "counted. A minimum threshold based on directly observed housing "
            "damage ensures that people who are directly affected are always "
            "counted. This is the recommended reporting figure for the affected "
            "population."
        ),
        "fractions": {4: 1.00, 3: 0.95, 2: 0.60, 1: 0.15},
    },
    "Severity + Damage": {
        "description": (
            "Combines IDA severity classification with physical damage observations. "
            "Includes all Phase 2, 3, and 4 populations, then adjusts each "
            "ward's affected fraction using the IDA-reported housing damage "
            "pillar score (mapped to damage fractions). No satellite imagery "
            "is currently available for TC Maila, so the estimate relies solely "
            "on field-assessed housing damage indicators. A minimum threshold "
            "based on directly observed housing damage ensures that people who "
            "are directly affected are always counted. Phase 1 is excluded."
        ),
        "fractions": {4: 1.00, 3: 1.00, 2: 1.00, 1: 0.00},
        "use_damage_adjustment": True,
    },
    "Worst Case": {
        "description": (
            "Maximum impact planning scenario. Counts full population in Phase 3 "
            "and 4 areas, 85% of Phase 2, and 35% of Phase 1. A minimum "
            "threshold based on directly observed housing damage ensures that "
            "people who are directly affected are always counted. This represents "
            "the upper planning envelope and is intended for contingency planning "
            "purposes where the broadest possible affected estimate is needed."
        ),
        "fractions": {4: 1.00, 3: 1.00, 2: 0.85, 1: 0.35},
    },
}

# Canonical display order for scenario sheets / charts
SCENARIO_ORDER = [
    "Severity – Lower Bound",
    "Severity – Central",
    "Severity – Upper Bound",
    "Severity + Damage",
    "Worst Case",
]


def load_severity_data(sev_path=None):
    """Load ward-level severity data from CSV.

    Returns a list of dicts, each representing one ward row
    with parsed numeric fields added.
    """
    path = Path(sev_path) if sev_path else SEV_PATH
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            r["_phase"] = int(r["severity_phase"])
            r["_pop"] = int(r["population_assessed"])
            # Parse weighted severity score from justification
            m = re.search(r"weighted=(\d+\.\d+)", r.get("justification", ""))
            r["_weighted_score"] = float(m.group(1)) if m else None
            # Parse pillar scores (Solomon uses different pillars than Chuuk)
            pm = re.search(
                r"pillars=\[Hous=(\d+), Svcs=(\d+), Food=(\d+), "
                r"Hlth=(\d+), Infra=(\d+), Mort=(\d+)\]",
                r.get("justification", ""),
            )
            if pm:
                r["_pillar_housing"] = int(pm.group(1))
                r["_pillar_services"] = int(pm.group(2))
                r["_pillar_food"] = int(pm.group(3))
                r["_pillar_health"] = int(pm.group(4))
                r["_pillar_infrastructure"] = int(pm.group(5))
                r["_pillar_mortality"] = int(pm.group(6))
            else:
                for k in ("housing", "services", "food", "health", "infrastructure", "mortality"):
                    r[f"_pillar_{k}"] = None

            # Parse confidence
            r["_confidence"] = r.get("confidence", "")

            rows.append(r)
    return rows


def load_housing_damage_data():
    """Load per-ward housing damage from IDA data.

    Uses ida_maila.core to load and aggregate data, then produces a dict
    keyed by ward name with housing damage counts and derived floor estimates.

    Returns:
        {ward_name: {h_minor, h_moderate, h_significant, h_destroyed, h_damaged,
                     hh, ida_pop, housing_damage_pop}}

    ``housing_damage_pop`` = (moderate + significant + destroyed) x avg_household_size,
    where avg_household_size is derived from the IDA-reported pop / hh ratio,
    falling back to 5.0 if unavailable (Solomon Islands average).
    """
    import sys
    scripts_dir = str(BASE / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from ida_maila.core import load_ida, aggregate_by_ward

    recs = load_ida()
    ward_agg = aggregate_by_ward(recs)

    result = {}
    for ward_name, d in ward_agg.items():
        h_minor = d.get("h_minor", 0)
        h_moderate = d.get("h_moderate", 0)
        h_significant = d.get("h_significant", 0)
        h_destroyed = d.get("h_destroyed", 0)
        # For affected pop floor, count moderate + significant + destroyed
        # (minor damage does not typically render a house uninhabitable)
        h_damaged = h_moderate + h_significant + h_destroyed
        hh = d.get("hh", 0)
        ida_pop = d.get("pop", 0)
        avg_hh_size = ida_pop / hh if hh > 0 else 5.0
        housing_damage_pop = round(h_damaged * avg_hh_size)

        result[ward_name] = {
            "h_minor": h_minor,
            "h_moderate": h_moderate,
            "h_significant": h_significant,
            "h_destroyed": h_destroyed,
            "h_damaged": h_damaged,
            "h_total": h_minor + h_damaged,
            "hh": hh,
            "ida_pop": ida_pop,
            "housing_damage_pop": housing_damage_pop,
            "province": d.get("province", ""),
            "constituency": d.get("constituency", ""),
            "n_records": d.get("n", 0),
        }
    return result


def _compute_damage_fraction(row):
    """Compute a damage-based affected fraction for a ward.

    Uses IDA housing pillar score mapped to a fraction.
    No satellite data available for TC Maila.

    Housing pillar mapping: 5->1.0, 4->0.85, 3->0.60, 2->0.35, 1->0.15
    """
    housing_map = {5: 1.00, 4: 0.85, 3: 0.60, 2: 0.35, 1: 0.15}
    pillar = row.get("_pillar_housing")
    return housing_map.get(pillar, 0.50) if pillar else 0.50


def compute_scenario(rows, scenario_name, housing_data=None):
    """Compute affected population for a single scenario.

    A minimum threshold is applied per ward so that the affected count
    is never less than the number of people whose houses were damaged
    (moderate + significant + destroyed) according to IDA field-assessment.

    Returns a dict with:
        - name: scenario name
        - description: narrative description
        - total_pop: total population across all wards
        - affected_total: estimated affected population
        - phase_totals: {phase: {pop, affected, fraction, count}}
        - wards: list of per-ward results
    """
    scenario = SCENARIOS[scenario_name]
    fractions = scenario["fractions"]
    use_damage = scenario.get("use_damage_adjustment", False)
    hd = housing_data or {}

    total_pop = 0
    affected_total = 0
    phase_totals = defaultdict(lambda: {"pop": 0, "affected": 0.0, "count": 0})
    ward_results = []

    for r in rows:
        phase = r["_phase"]
        pop = r["_pop"]
        total_pop += pop

        base_frac = fractions.get(phase, 0)

        if use_damage and phase >= 2:
            damage_frac = _compute_damage_fraction(r)
            effective_frac = base_frac * damage_frac
        else:
            effective_frac = base_frac

        severity_affected = pop * effective_frac

        # Minimum threshold: never count fewer affected than the directly
        # observed housing damage population.
        ward_name = r.get("ward", r.get("adm3_name", ""))
        ward_hd = hd.get(ward_name, {})
        housing_damage_pop = ward_hd.get("housing_damage_pop", 0)
        # Cap at ward population
        housing_threshold = min(housing_damage_pop, pop)

        affected = max(severity_affected, housing_threshold)
        threshold_applied = affected > severity_affected

        phase_totals[phase]["pop"] += pop
        phase_totals[phase]["affected"] += affected
        phase_totals[phase]["count"] += 1

        ward_results.append({
            "ward_name": ward_name,
            "province": r.get("province", r.get("adm1_name", "")),
            "constituency": r.get("constituency", r.get("adm2_name", "")),
            "adm3_pcode": r.get("adm3_pcode", ""),
            "population": pop,
            "phase": phase,
            "phase_label": r.get("severity_label", ""),
            "weighted_score": r.get("_weighted_score"),
            "confidence": r.get("_confidence", ""),
            "fraction_applied": round(affected / pop, 4) if pop else 0,
            "affected": round(affected),
            "source_type": r.get("source_type", ""),
            "pillar_housing": r.get("_pillar_housing"),
            "pillar_services": r.get("_pillar_services"),
            "pillar_food": r.get("_pillar_food"),
            "pillar_health": r.get("_pillar_health"),
            "pillar_infrastructure": r.get("_pillar_infrastructure"),
            "pillar_mortality": r.get("_pillar_mortality"),
            # Housing damage thresholds
            "housing_damage_pop": housing_threshold,
            "h_damaged": ward_hd.get("h_damaged", 0),
            "h_destroyed": ward_hd.get("h_destroyed", 0),
            "h_significant": ward_hd.get("h_significant", 0),
            "h_moderate": ward_hd.get("h_moderate", 0),
            "h_minor": ward_hd.get("h_minor", 0),
            "h_total": ward_hd.get("h_total", 0),
            "hh": ward_hd.get("hh", 0),
            "n_records": ward_hd.get("n_records", 0),
            "floor_applied": threshold_applied,
        })

    # Compute per-phase effective fractions
    for ph in phase_totals:
        pt = phase_totals[ph]
        pt["fraction"] = round(pt["affected"] / pt["pop"], 4) if pt["pop"] else 0

    return {
        "name": scenario_name,
        "description": scenario["description"],
        "fractions": fractions,
        "total_pop": total_pop,
        "affected_total": round(sum(m["affected"] for m in ward_results)),
        "phase_totals": dict(phase_totals),
        "wards": sorted(ward_results, key=lambda x: (-x["phase"], -x["affected"])),
    }


def compute_all_scenarios(sev_path=None):
    """Run all scenarios and return results.

    Returns:
        rows: raw severity data
        results: dict {scenario_name: scenario_result}
    """
    rows = load_severity_data(sev_path)
    housing_data = load_housing_damage_data()
    results = {}
    for name in SCENARIOS:
        results[name] = compute_scenario(rows, name, housing_data)
    return rows, results
