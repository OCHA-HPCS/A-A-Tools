"""Core data loading and scenario computation for affected population estimates.

Reads chuuk_severity.csv and IDA housing damage data to compute affected
population under multiple scenarios.  Two minimum thresholds are applied
per municipality based on directly observed impacts:

1. **Housing damage** – the affected population is never less than the
   number of people whose houses were damaged (minor + major + destroyed)
   according to direct IDA field-assessment figures.
2. **Displacement** – the affected population is never less than the
   number of people reported as displaced in the IDA.

The effective minimum for each municipality is the higher of these two
directly observed figures.
"""

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
SEV_PATH = BASE / "data" / "events" / "sinlaku-fsm" / "severity" / "chuuk_severity.csv"
IDA_SUMMARY_PATH = BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment" / "chuuk_ida_summary.json"

# ── Scenario definitions ──
# Each scenario maps severity phase → fraction of population considered affected.

SCENARIOS = {
    "Severity – Lower Bound": {
        "description": (
            "Based on IDA severity phases only. Counts full population in Phase 4 "
            "(High impact) areas, applies a 70% fraction for Phase 3 (Moderate), "
            "20% for Phase 2 (Low), and excludes Phase 1 (Minimal). A minimum "
            "threshold based on directly observed housing damage and displacement "
            "ensures that people who are directly affected are always counted. "
            "This produces the most conservative estimate and is closest to the "
            "original CDEOC/IFRC 34,000 figure."
        ),
        "fractions": {4: 1.00, 3: 0.70, 2: 0.20, 1: 0.00},
    },
    "Severity – Central": {
        "description": (
            "Based on IDA severity phases only. Applies 80% for Phase 3 and 30% "
            "for Phase 2, with a small 5% fraction for Phase 1 areas to account "
            "for indirect impacts. A minimum threshold based on directly observed "
            "housing damage and displacement ensures that people who are directly "
            "affected are always counted."
        ),
        "fractions": {4: 1.00, 3: 0.80, 2: 0.30, 1: 0.05},
    },
    "Severity – Upper Bound": {
        "description": (
            "Recommended estimate. High-inclusion severity fractions: 95% of "
            "Phase 3, 60% of Phase 2, and 15% of Phase 1 populations are "
            "counted. A minimum threshold based on directly observed housing "
            "damage and displacement ensures that people who are directly "
            "affected are always counted. This is the recommended reporting "
            "figure for the affected population."
        ),
        "fractions": {4: 1.00, 3: 0.95, 2: 0.60, 1: 0.15},
    },
    "Severity + Damage": {
        "description": (
            "Combines IDA severity classification with physical damage observations. "
            "Includes all Phase 2, 3, and 4 populations, then adjusts each "
            "municipality's affected fraction using IDA-reported housing damage "
            "pillar scores and satellite imagery damage rates (Copernicus EMS / "
            "WFP-Vantor AI) where available. For municipalities with satellite "
            "data, the fraction is the average of IDA-derived and satellite rates. "
            "A minimum threshold based on directly observed housing damage and "
            "displacement ensures that people who are directly affected are always "
            "counted. Phase 1 is excluded. This provides a data-triangulated "
            "estimate grounded in observed damage."
        ),
        "fractions": {4: 1.00, 3: 1.00, 2: 1.00, 1: 0.00},
        "use_damage_adjustment": True,
    },
    "Worst Case": {
        "description": (
            "Maximum impact planning scenario. Counts full population in Phase 3 "
            "and 4 areas, 85% of Phase 2, and 35% of Phase 1. A minimum "
            "threshold based on directly observed housing damage and displacement "
            "ensures that people who are directly affected are always counted. "
            "This represents the upper planning envelope and is intended for "
            "contingency planning purposes where the broadest possible affected "
            "estimate is needed."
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
    """Load municipality severity data from CSV.

    Returns a list of dicts, each representing one municipality row
    with parsed numeric fields added.
    """
    path = Path(sev_path) if sev_path else SEV_PATH
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            r["_phase"] = int(r["severity_phase"])
            r["_pop"] = int(r["population_2024_est"])
            r["_pop_2010"] = int(float(r["population_2010"])) if r.get("population_2010") else 0
            r["_pop_2023"] = int(r.get("population_2023_census") or 0)
            # Parse weighted severity score from justification
            m = re.search(r"weighted=(\d+\.\d+)", r.get("justification", ""))
            r["_weighted_score"] = float(m.group(1)) if m else None
            # Parse pillar scores
            pm = re.search(
                r"pillars=\[Housing=(\d+), Disp=(\d+), WASH=(\d+), "
                r"Food=(\d+), Health=(\d+), Mort=(\d+)\]",
                r.get("justification", ""),
            )
            if pm:
                r["_pillar_housing"] = int(pm.group(1))
                r["_pillar_displacement"] = int(pm.group(2))
                r["_pillar_wash"] = int(pm.group(3))
                r["_pillar_food"] = int(pm.group(4))
                r["_pillar_health"] = int(pm.group(5))
                r["_pillar_mortality"] = int(pm.group(6))
            else:
                for k in ("housing", "displacement", "wash", "food", "health", "mortality"):
                    r[f"_pillar_{k}"] = None
            # Parse satellite data from justification
            sat_match = re.search(
                r"Copernicus EMSR\d+ \((\d+)/(\d+)\)", r.get("justification", "")
            )
            if sat_match:
                r["_cop_damaged"] = int(sat_match.group(1))
                r["_cop_total"] = int(sat_match.group(2))
                r["_cop_damage_rate"] = r["_cop_damaged"] / r["_cop_total"] if r["_cop_total"] else 0
            else:
                r["_cop_damaged"] = r["_cop_total"] = None
                r["_cop_damage_rate"] = None

            wfp_match = re.search(
                r"WFP/Vantor AI \((\d+)/(\d+)\)", r.get("justification", "")
            )
            if wfp_match:
                r["_wfp_damaged"] = int(wfp_match.group(1))
                r["_wfp_total"] = int(wfp_match.group(2))
                r["_wfp_damage_rate"] = r["_wfp_damaged"] / r["_wfp_total"] if r["_wfp_total"] else 0
            else:
                r["_wfp_damaged"] = r["_wfp_total"] = None
                r["_wfp_damage_rate"] = None

            rows.append(r)
    return rows


def load_housing_damage_data(ida_path=None):
    """Load per-municipality housing damage from the IDA summary sidecar.

    Returns a dict keyed by adm2_pcode with housing damage counts,
    displaced population, and derived floor estimates:
        {pcode: {h_ok, h_minor, h_major, h_destroyed, h_damaged,
                 h_total, hh, ida_pop, housing_damage_pop, displaced_pop}}

    ``housing_damage_pop`` = damaged_houses × avg_household_size, where
    avg_household_size is derived from the IDA-reported pop / hh ratio,
    falling back to 4.5 if unavailable.

    ``displaced_pop`` is the direct IDA field-assessment count of displaced
    persons in each municipality.
    """
    path = Path(ida_path) if ida_path else IDA_SUMMARY_PATH
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        ida = json.load(f)

    result = {}
    for _muni_name, d in ida.items():
        pcode = d.get("pcode", "")
        if not pcode:
            continue
        h_ok = d.get("h_ok", 0)
        h_minor = d.get("h_minor", 0)
        h_major = d.get("h_major", 0)
        h_destroyed = d.get("h_destroyed", 0)
        h_damaged = h_minor + h_major + h_destroyed
        h_total = h_ok + h_damaged
        hh = d.get("hh", 0)
        ida_pop = d.get("pop", 0)
        displaced_pop = d.get("displaced_pop", 0)
        avg_hh_size = ida_pop / hh if hh > 0 else 4.5
        housing_damage_pop = round(h_damaged * avg_hh_size)
        result[pcode] = {
            "h_ok": h_ok,
            "h_minor": h_minor,
            "h_major": h_major,
            "h_destroyed": h_destroyed,
            "h_damaged": h_damaged,
            "h_total": h_total,
            "hh": hh,
            "ida_pop": ida_pop,
            "housing_damage_pop": housing_damage_pop,
            "displaced_pop": displaced_pop,
        }
    return result


def _compute_damage_fraction(row):
    """Compute a damage-based affected fraction for a municipality.

    Uses IDA housing pillar score mapped to a fraction, then averages with
    satellite damage rates where available.

    Housing pillar mapping: 5→1.0, 4→0.85, 3→0.60, 2→0.35, 1→0.15
    """
    housing_map = {5: 1.00, 4: 0.85, 3: 0.60, 2: 0.35, 1: 0.15}
    pillar = row.get("_pillar_housing")
    ida_frac = housing_map.get(pillar, 0.50) if pillar else 0.50

    # Collect available satellite damage rates
    sat_rates = []
    if row["_cop_damage_rate"] is not None:
        sat_rates.append(row["_cop_damage_rate"])
    if row["_wfp_damage_rate"] is not None:
        sat_rates.append(row["_wfp_damage_rate"])

    if sat_rates:
        sat_avg = sum(sat_rates) / len(sat_rates)
        # Average IDA-derived fraction with satellite rate
        combined = (ida_frac + sat_avg) / 2
    else:
        combined = ida_frac

    # Clamp to [0.10, 1.00]
    return max(0.10, min(1.00, combined))


def compute_scenario(rows, scenario_name, housing_data=None):
    """Compute affected population for a single scenario.

    Two minimum thresholds are applied per municipality so that the
    affected count is never less than:
      1. the number of people whose houses were damaged or destroyed
         (directly affected – housing damage), AND
      2. the number of people reported as displaced (directly affected –
         displacement)
    according to direct IDA field-assessment figures (chuuk_ida_summary.json).

    Returns a dict with:
        - name: scenario name
        - description: narrative description
        - total_pop: total population across all municipalities
        - affected_total: estimated affected population
        - phase_totals: {phase: {pop, affected, fraction, count}}
        - municipalities: list of per-municipality results
    """
    scenario = SCENARIOS[scenario_name]
    fractions = scenario["fractions"]
    use_damage = scenario.get("use_damage_adjustment", False)
    hd = housing_data or {}

    total_pop = 0
    affected_total = 0
    phase_totals = defaultdict(lambda: {"pop": 0, "affected": 0.0, "count": 0})
    muni_results = []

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

        # Minimum thresholds: never count fewer affected than the directly
        # observed housing damage population or displaced population.
        pcode = r["adm2_pcode"]
        muni_hd = hd.get(pcode, {})
        housing_damage_pop = muni_hd.get("housing_damage_pop", 0)
        displaced_pop = muni_hd.get("displaced_pop", 0)
        # Cap each threshold at municipality population
        housing_threshold = min(housing_damage_pop, pop)
        displaced_threshold = min(displaced_pop, pop)
        effective_threshold = max(housing_threshold, displaced_threshold)

        affected = max(severity_affected, effective_threshold)
        threshold_applied = affected > severity_affected
        threshold_type = ""
        if threshold_applied:
            if displaced_threshold > housing_threshold:
                threshold_type = "displaced"
            else:
                threshold_type = "housing"

        phase_totals[phase]["pop"] += pop
        phase_totals[phase]["affected"] += affected
        phase_totals[phase]["count"] += 1

        muni_results.append({
            "adm2_name": r["adm2_name"],
            "adm2_pcode": r["adm2_pcode"],
            "region": r.get("region", ""),
            "sub_group": r.get("sub_group", ""),
            "main_outer": r.get("main_outer", ""),
            "population": pop,
            "pop_2023": r.get("_pop_2023", 0),
            "phase": phase,
            "phase_label": r.get("severity_label", ""),
            "weighted_score": r.get("_weighted_score"),
            "fraction_applied": round(affected / pop, 4) if pop else 0,
            "affected": round(affected),
            "source_type": r.get("source_type", ""),
            "pillar_housing": r.get("_pillar_housing"),
            "cop_damage_rate": r.get("_cop_damage_rate"),
            "wfp_damage_rate": r.get("_wfp_damage_rate"),
            # Directly affected thresholds
            "housing_damage_pop": housing_threshold,
            "displaced_pop": displaced_threshold,
            "h_damaged": muni_hd.get("h_damaged", 0),
            "h_destroyed": muni_hd.get("h_destroyed", 0),
            "h_minor": muni_hd.get("h_minor", 0),
            "h_total": muni_hd.get("h_total", 0),
            "floor_applied": threshold_applied,
            "floor_type": threshold_type,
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
        "affected_total": round(affected_total := sum(m["affected"] for m in muni_results)),
        "phase_totals": dict(phase_totals),
        "municipalities": sorted(muni_results, key=lambda x: (-x["phase"], -x["affected"])),
    }


def compute_all_scenarios(sev_path=None, ida_path=None):
    """Run all scenarios and return results.

    Returns:
        rows: raw severity data
        results: dict {scenario_name: scenario_result}
    """
    rows = load_severity_data(sev_path)
    housing_data = load_housing_damage_data(ida_path)
    results = {}
    for name in SCENARIOS:
        results[name] = compute_scenario(rows, name, housing_data)
    return rows, results
