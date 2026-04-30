"""Severity derivation — Solomon Islands IDA field-data based JIAF severity scoring.

Adapted for the SLB IDA form which uses:
  - Service access levels (Severe/Moderate/Low/No Problem) instead of Yes/No
  - Infrastructure conditions instead of displacement figures
  - Food garden damage levels instead of food supply duration
  - Health facility functionality (Yes/No/Partially) instead of medicines availability

Thresholds use the same ida_severity_policy.json structure with SLB overrides.
"""

import json
from collections import defaultdict
from pathlib import Path

from .core import si

_POLICY_PATH = Path(__file__).resolve().parent.parent.parent / (
    "config/ida_severity_policy.json")

# SLB-adapted weights — pillars mapped to available form indicators
PILLAR_W = {
    "Housing": 0.25,
    "Services Access": 0.20,
    "Food Security": 0.15,
    "Health": 0.15,
    "Infrastructure": 0.15,
    "Mortality": 0.10,
}

# SLB-adapted thresholds
_SLB_THRESHOLDS = {
    "Housing": {
        "indicator": "pct_significant_plus_destroyed",
        "phase_5": 80, "phase_4": 50, "phase_3": 25, "phase_2": 5,
    },
    "Services Access": {
        "indicator": "pct_communities_with_severe_or_moderate_access",
        "phase_5": 90, "phase_4": 70, "phase_3": 40, "phase_2": 10,
    },
    "Food Security": {
        "indicator": "composite_food_garden_damage_and_service_access",
        "phase_5": 90, "phase_4": 70, "phase_3": 40, "phase_2": 10,
    },
    "Health": {
        "indicator": "composite_health_facility_and_service_access",
        "phase_5": 90, "phase_4": 70, "phase_3": 40, "phase_2": 10,
    },
    "Infrastructure": {
        "indicator": "pct_infra_destroyed_or_inaccessible",
        "phase_5": 80, "phase_4": 60, "phase_3": 30, "phase_2": 5,
    },
    "Mortality": {
        "indicator": "dead_plus_missing_per_1000",
        "phase_5": 10, "phase_4": 3, "phase_3": 1, "phase_2": 0,
    },
}

_SLB_CONFIDENCE = {
    "high":       {"min_records": 5, "min_pop": 500},
    "indicative": {"min_records": 2, "min_pop": 100},
}

# Food garden damage severity mapping
FOOD_DAMAGE_SCORE = {
    "Completely": 5,
    "Significant Damage": 4,
    "Minor Damage": 2,
    "No Damage": 1,
}


def _pct_score(pct, pillar):
    t = _SLB_THRESHOLDS.get(pillar, {})
    if pct >= t.get("phase_5", 999):
        return 5
    if pct >= t.get("phase_4", 999):
        return 4
    if pct >= t.get("phase_3", 999):
        return 3
    if pct > t.get("phase_2", 0):
        return 2
    return 1


def _rate_score(rate, pillar):
    t = _SLB_THRESHOLDS.get(pillar, {})
    if rate >= t.get("phase_5", 999):
        return 5
    if rate >= t.get("phase_4", 999):
        return 4
    if rate >= t.get("phase_3", 999):
        return 3
    if rate > t.get("phase_2", 0):
        return 2
    return 1


def _housing_score(a):
    """Score based on % significant + destroyed / total houses."""
    total = a.get("houses", 0)
    if total == 0:
        return 1
    severe = a.get("h_significant", 0) + a.get("h_destroyed", 0)
    pct = severe / total * 100
    return _pct_score(pct, "Housing")


def _services_access_score(a):
    """Score based on % communities reporting Severe or Moderate service access.

    Uses key services: health, water, food, education.
    """
    n = a.get("n", 0)
    if n == 0:
        return 1
    # Count communities where any of the 4 key services is Severe or Moderate
    impaired = a.get("svc_impaired", 0)
    pct = impaired / n * 100
    return _pct_score(pct, "Services Access")


def _food_security_score(a):
    """Composite: food garden damage + food service access severity.

    - 60% weight: food garden damage (worst across communities)
    - 40% weight: % communities with Severe/Moderate food service access
    """
    n = a.get("n", 0)
    if n == 0:
        return 1
    # Food garden component
    worst_food_score = a.get("worst_food_damage_score", 1)
    food_pct = (worst_food_score - 1) / 4 * 100  # normalize 1-5 to 0-100

    # Food service access component
    food_svc_impaired = a.get("food_svc_impaired", 0)
    food_svc_pct = food_svc_impaired / n * 100

    composite = food_pct * 0.6 + food_svc_pct * 0.4
    return _pct_score(composite, "Food Security")


def _health_score(a):
    """Composite: health facility functionality + health service access.

    - 50% weight: % communities where health facility is NOT functioning
    - 50% weight: % communities with Severe/Moderate health service access
    """
    n = a.get("n", 0)
    if n == 0:
        return 1
    health_not_func = a.get("health_not_func", 0)
    health_svc_impaired = a.get("health_svc_impaired", 0)

    func_pct = health_not_func / n * 100
    svc_pct = health_svc_impaired / n * 100
    composite = func_pct * 0.5 + svc_pct * 0.5
    return _pct_score(composite, "Health")


def _infrastructure_score(a):
    """Score based on % infrastructure items destroyed or inaccessible."""
    total_checks = a.get("infra_total_checks", 0)
    if total_checks == 0:
        return 1
    destroyed = a.get("infra_destroyed", 0)
    pct = destroyed / total_checks * 100
    return _pct_score(pct, "Infrastructure")


def _mortality_score(a):
    """Dead + missing per 1,000 assessed population."""
    pop = a.get("pop", 0)
    cas = a.get("dead", 0) + a.get("missing", 0)
    if pop == 0:
        return 1
    rate = cas / pop * 1000
    return _rate_score(rate, "Mortality")


def compute_severity(recs):
    """Aggregate IDA data per ward and compute pillar-based severity.

    Returns dict mapping ward name to {pillars, weighted, derived, agg, confidence, notes}.
    """
    ward_agg = defaultdict(lambda: {
        "n": 0, "pop": 0, "hh": 0, "houses": 0,
        "h_minor": 0, "h_moderate": 0, "h_significant": 0, "h_destroyed": 0,
        "dead": 0, "missing": 0, "injured": 0,
        "svc_impaired": 0,  # communities with any key service Severe/Moderate
        "health_svc_impaired": 0,
        "food_svc_impaired": 0,
        "health_not_func": 0,
        "school_not_func": 0,
        "worst_food_damage_score": 1,
        "infra_total_checks": 0, "infra_destroyed": 0,
        "constituency": "",
    })

    INFRA_KEYS = ["road_condition", "church_condition", "wharf_condition",
                  "water_infra_condition", "bridge_condition"]
    BAD_INFRA = {"Destroyed", "Damaged and not accessible"}
    KEY_SVCS = ["svc_health", "svc_education", "svc_water", "svc_food"]

    for r in recs:
        w = r["ward_clean"]
        a = ward_agg[w]
        a["n"] += 1
        a["pop"] += si(r.get("total_pop")) or 0
        a["hh"] += si(r.get("total_hh")) or 0
        a["houses"] += si(r.get("total_houses")) or 0
        a["h_minor"] += r["h_minor"]
        a["h_moderate"] += r["h_moderate"]
        a["h_significant"] += r["h_significant"]
        a["h_destroyed"] += r["h_destroyed"]
        a["dead"] += r["dead_total"]
        a["missing"] += r["missing_total"]
        a["injured"] += r["injured_total"]

        if not a["constituency"]:
            a["constituency"] = r["constituency_clean"]

        # Services access — count communities with Severe or Moderate
        if any(r.get(k) in ("Severe", "Moderate") for k in KEY_SVCS):
            a["svc_impaired"] += 1
        if r.get("svc_health") in ("Severe", "Moderate"):
            a["health_svc_impaired"] += 1
        if r.get("svc_food") in ("Severe", "Moderate"):
            a["food_svc_impaired"] += 1

        # Health facility
        if r.get("health_functioning") == "No":
            a["health_not_func"] += 1
        if r.get("school_functioning") == "No":
            a["school_not_func"] += 1

        # Food garden damage
        fg = r.get("food_garden_damage") or ""
        fg_score = FOOD_DAMAGE_SCORE.get(fg, 1)
        if fg_score > a["worst_food_damage_score"]:
            a["worst_food_damage_score"] = fg_score

        # Infrastructure checks
        for ik in INFRA_KEYS:
            val = r.get(ik)
            if val and val not in ("", None,
                                   "Community does not have this infrastructure"):
                a["infra_total_checks"] += 1
                if val in BAD_INFRA:
                    a["infra_destroyed"] += 1

    # Score each ward
    sev_results = {}
    for w, a in ward_agg.items():
        pillars = {
            "Housing": _housing_score(a),
            "Services Access": _services_access_score(a),
            "Food Security": _food_security_score(a),
            "Health": _health_score(a),
            "Infrastructure": _infrastructure_score(a),
            "Mortality": _mortality_score(a),
        }
        weighted = sum(pillars[p] * PILLAR_W[p] for p in PILLAR_W)
        derived = max(1, min(5, round(weighted)))

        # Confidence
        notes = []
        if a["n"] >= _SLB_CONFIDENCE["high"]["min_records"] and \
           a["pop"] >= _SLB_CONFIDENCE["high"]["min_pop"]:
            confidence = "high"
        elif a["n"] >= _SLB_CONFIDENCE["indicative"]["min_records"] and \
             a["pop"] >= _SLB_CONFIDENCE["indicative"]["min_pop"]:
            confidence = "indicative"
        else:
            confidence = "low"
            notes.append("Insufficient data for reliable scoring")

        if a["n"] == 1:
            notes.append("Single community record")

        sev_results[w] = {
            "pillars": pillars,
            "weighted": weighted,
            "derived": derived,
            "agg": dict(a),
            "confidence": confidence,
            "notes": notes,
        }

    return sev_results
