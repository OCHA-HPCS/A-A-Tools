"""Severity derivation — IDA field-data based JIAF severity scoring.

Thresholds, weights, and confidence rules are loaded from
``config/ida_severity_policy.json``.  If the file is missing or
malformed the module falls back to built-in defaults so the pipeline
never breaks.

Policy decisions (Government/IOM, 2026-05-01):
  - Population: IDA-assessed population (from KoBo field data) is used as the
    main population for all severity calculations, not census estimates.
  - Housing damage: Uses Tiered % Damage — the housing damage denominator is
    selected via IDA/OSM plausibility ratio (0.7–1.3 = plausible → IDA;
    outside range → OSM). This corrects for over- or under-reporting.
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from .core import si, SEV_PATH, SEV_CSV_OUT, TIERED_RATIO_LOW, TIERED_RATIO_HIGH

# ── Policy loading ──

_POLICY_PATH = Path(__file__).resolve().parent.parent.parent / (
    "config/ida_severity_policy.json")

_DEFAULT_WEIGHTS = {
    "Housing": 0.25, "Displacement": 0.20, "WASH": 0.20,
    "Food Security": 0.15, "Health": 0.10, "Mortality": 0.10,
}

_DEFAULT_THRESHOLDS = {
    "Housing":       {"phase_5": 90, "phase_4": 60, "phase_3": 30, "phase_2": 0},
    "Displacement":  {"phase_5": 80, "phase_4": 50, "phase_3": 20, "phase_2": 0},
    "WASH":          {"phase_5": 95, "phase_4": 70, "phase_3": 40, "phase_2": 0},
    "Food Security": {"phase_5_rule": "less_than_week_and_2plus_records",
                      "phase_4_values": ["Less than a week", "One week"],
                      "phase_3_values": ["Two weeks"],
                      "phase_2_values": ["Three weeks"]},
    "Health":        {"phase_5": 90, "phase_4": 70, "phase_3": 40, "phase_2": 0},
    "Mortality":     {"phase_5": 10, "phase_4": 3, "phase_3": 1, "phase_2": 0},
}

_DEFAULT_CONFIDENCE = {
    "high":       {"min_records": 2, "min_pop": 100},
    "indicative": {"min_records": 1, "min_pop": 50},
}


def _load_policy():
    """Load policy JSON or return defaults."""
    try:
        with open(_POLICY_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        weights = raw.get("pillar_weights", _DEFAULT_WEIGHTS)
        thresholds = raw.get("thresholds", _DEFAULT_THRESHOLDS)
        confidence = raw.get("confidence", _DEFAULT_CONFIDENCE)
        # Strip comment keys
        confidence = {k: v for k, v in confidence.items()
                      if not k.startswith("_")}
        return weights, thresholds, confidence
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return _DEFAULT_WEIGHTS, _DEFAULT_THRESHOLDS, _DEFAULT_CONFIDENCE


PILLAR_W, _THRESHOLDS, _CONFIDENCE = _load_policy()

FOOD_RANK = {
    "Less than a week": 5, "One week": 4, "Two weeks": 3,
    "Three weeks": 2, "Four weeks or longer": 1, "": 1,
}


def _pct_score(pct, pillar):
    """Score a percentage-based pillar using policy thresholds."""
    t = _THRESHOLDS.get(pillar, {})
    if pct >= t.get("phase_5", 999): return 5
    if pct >= t.get("phase_4", 999): return 4
    if pct >= t.get("phase_3", 999): return 3
    if pct > t.get("phase_2", 0):   return 2
    return 1


def _rate_score(rate, pillar):
    """Score a rate-based pillar (per-1000) using policy thresholds."""
    t = _THRESHOLDS.get(pillar, {})
    if rate >= t.get("phase_5", 999): return 5
    if rate >= t.get("phase_4", 999): return 4
    if rate >= t.get("phase_3", 999): return 3
    if rate > t.get("phase_2", 0):   return 2
    return 1


def _housing_score(a, tiered_denom=None):
    """Score housing damage using Tiered % Damage.

    If ``tiered_denom`` is provided, it overrides the IDA housing total
    as the denominator (selected via IDA/OSM plausibility ratio).
    Numerator is always (destroyed + major) from IDA field data.
    """
    h_ok = a.get("h_ok", 0); h_mn = a.get("h_min", 0)
    h_mj = a.get("h_maj", 0); h_ds = a.get("h_dst", 0)
    ida_total = h_ok + h_mn + h_mj + h_ds
    denom = tiered_denom if tiered_denom and tiered_denom > 0 else ida_total
    if denom == 0:
        return 1
    pct = (h_ds + h_mj) / denom * 100
    # Cap at 100% when OSM denominator is smaller than IDA damage count
    pct = min(pct, 100.0)
    return _pct_score(pct, "Housing")


def _displacement_score(a):
    pop = a.get("pop", 0); disp = a.get("disp", 0)
    if pop == 0:
        return 1
    pct = disp / pop * 100
    return _pct_score(pct, "Displacement")


def _water_score(a):
    n = a.get("n", 0)
    if n == 0:
        return 1
    pct = a.get("water_no", 0) / n * 100
    return _pct_score(pct, "WASH")


def _food_score(a):
    """Food security uses string-based thresholds from policy."""
    worst = a.get("food_worst", ""); n = a.get("n", 0)
    ltw = a.get("food_ltw", 0)
    t = _THRESHOLDS.get("Food Security", {})
    # Phase 5 special rule
    if (t.get("phase_5_rule") == "less_than_week_and_2plus_records"
            and worst == "Less than a week" and n >= 2 and ltw >= 2):
        return 5
    # Phase 4
    if worst in t.get("phase_4_values", ["Less than a week", "One week"]):
        return 4
    # Phase 3
    if worst in t.get("phase_3_values", ["Two weeks"]):
        return 3
    # Phase 2
    if worst in t.get("phase_2_values", ["Three weeks"]):
        return 2
    return 1


def _health_score(a):
    n = a.get("n", 0)
    if n == 0:
        return 1
    ha_pct = a.get("health_no", 0) / n * 100
    med_pct = a.get("med_unavail", 0) / n * 100
    avg = (ha_pct + med_pct) / 2
    return _pct_score(avg, "Health")


def _mortality_score(a):
    pop = a.get("pop", 0); cas = a.get("dead", 0) + a.get("miss", 0)
    if pop == 0:
        return 1
    rate = cas / pop * 1000
    return _rate_score(rate, "Mortality")


def compute_severity(sinlaku, osm_counts=None):
    """Aggregate IDA data per municipality and compute pillar-based severity.

    Parameters
    ----------
    sinlaku : list[dict]
        Deduplicated Sinlaku-category IDA records.
    osm_counts : dict, optional
        OSM building counts per municipality name (from load_osm_building_counts).
        Used for Tiered % Damage denominator selection.

    Returns (sev_agg, sev_results) where sev_results maps municipality name
    to {pillars, weighted, derived, agg, tiered_info}.

    Policy notes (Government/IOM, 2026-05-01):
      - Population: IDA-assessed population used for all severity calculations.
      - Housing: Tiered % Damage — denominator selected via IDA/OSM ratio.
    """
    osm = osm_counts or {}

    sev_agg = defaultdict(lambda: {
        "n": 0, "pop": 0, "disp": 0, "dead": 0, "miss": 0,
        "h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0,
        "water_no": 0, "health_no": 0, "med_unavail": 0,
        "food_worst": "", "food_worst_rank": 0, "food_ltw": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        a = sev_agg[m]
        a["n"] += 1
        a["pop"] += si(x["pop"]) or 0
        a["disp"] += si(x["disp_pop"]) or 0
        a["dead"] += si(x["dead"]) or 0
        a["miss"] += si(x["missing"]) or 0
        a["h_ok"] += si(x["h_ok"]) or 0
        a["h_min"] += si(x["h_minor"]) or 0
        a["h_maj"] += si(x["h_major"]) or 0
        a["h_dst"] += si(x["h_destroyed"]) or 0
        if x["water_safe"] == "No":
            a["water_no"] += 1
        if x["health_access"] == "No":
            a["health_no"] += 1
        if x["medicines"] == "Not Available":
            a["med_unavail"] += 1
        fd = x["food_dur"]
        if fd == "Less than a week":
            a["food_ltw"] += 1
        fd_rank = FOOD_RANK.get(fd, 0)
        if fd_rank > a["food_worst_rank"]:
            a["food_worst_rank"] = fd_rank
            a["food_worst"] = fd

    sev_results = {}
    for m, a in sev_agg.items():
        # Tiered denominator selection for Housing pillar
        ida_total = a["h_ok"] + a["h_min"] + a["h_maj"] + a["h_dst"]
        osm_count = osm.get(m, 0)
        tiered_denom = None
        tiered_source = "ida"
        tiered_ratio = None

        if osm_count > 0 and ida_total > 0:
            tiered_ratio = ida_total / osm_count
            if TIERED_RATIO_LOW <= tiered_ratio <= TIERED_RATIO_HIGH:
                tiered_denom = ida_total
                tiered_source = "ida"
            else:
                tiered_denom = osm_count
                tiered_source = "osm"
        elif ida_total > 0:
            tiered_denom = ida_total
            tiered_source = "ida"

        # Compute tiered % damage for reporting
        dmg = a["h_dst"] + a["h_maj"]
        denom = tiered_denom if tiered_denom and tiered_denom > 0 else ida_total
        tiered_pct = min(dmg / denom * 100, 100.0) if denom > 0 else 0.0

        pillars = {
            "Housing":       _housing_score(a, tiered_denom=tiered_denom),
            "Displacement":  _displacement_score(a),
            "WASH":          _water_score(a),
            "Food Security": _food_score(a),
            "Health":        _health_score(a),
            "Mortality":     _mortality_score(a),
        }
        weighted = sum(pillars[p] * PILLAR_W[p] for p in pillars)
        derived_phase = max(1, min(5, round(weighted)))
        population = a["pop"]

        # MIRA-aligned confidence: single-record is normal for rapid IDA
        hi = _CONFIDENCE.get("high", {"min_records": 2, "min_pop": 100})
        ind = _CONFIDENCE.get("indicative", {"min_records": 1, "min_pop": 50})
        if a["n"] >= hi["min_records"] and population >= hi["min_pop"]:
            confidence = "high"
        elif a["n"] >= ind["min_records"] and population >= ind["min_pop"]:
            confidence = "indicative"
        else:
            confidence = "low"

        notes = []
        if a["n"] < ind["min_records"]:
            notes.append("no records")
        if population < ind["min_pop"]:
            notes.append("very small pop")

        sev_results[m] = {"pillars": pillars, "weighted": weighted,
                          "derived": derived_phase, "agg": a,
                          "confidence": confidence,
                          "sample_size_flag": a["n"] < ind["min_records"],
                          "population_flag": population < ind["min_pop"],
                          "notes": notes,
                          "tiered_pct_damage": round(tiered_pct, 1),
                          "tiered_denom": tiered_denom,
                          "tiered_source": tiered_source,
                          "tiered_ratio": round(tiered_ratio, 2) if tiered_ratio else None,
                          "osm_count": osm_count,
                          "ida_housing_total": ida_total,
                          "population_source": "IDA assessed"}

    return sev_agg, sev_results


def compute_satellite_severity(cop_agg, wfp_agg):
    """Derive severity from satellite imagery for municipalities without IDA.

    Uses housing damage percentages from Copernicus and/or WFP to score
    against the Housing pillar thresholds.  Where both sources exist,
    use the higher damage estimate (conservative/worst-case).

    Returns dict: {municipality_name: {phase, confidence, source, pillars, weighted,
                                        cop_pct_damaged, wfp_pct_damaged}}.
    """
    all_munis = set(cop_agg.keys()) | set(wfp_agg.keys())
    sat_sev = {}

    for m in all_munis:
        cop = cop_agg.get(m, {})
        wfp = wfp_agg.get(m, {})

        # Copernicus: destroyed + damaged as % of total
        cop_total = cop.get("total", 0)
        cop_dmg = cop.get("destroyed", 0) + cop.get("damaged", 0)
        cop_pct = (cop_dmg / cop_total * 100) if cop_total > 0 else 0

        # WFP: likely_damaged as % of total
        wfp_total = wfp.get("total", 0)
        wfp_dmg = wfp.get("likely_damaged", 0)
        wfp_pct = (wfp_dmg / wfp_total * 100) if wfp_total > 0 else 0

        # Use worst-case (higher damage %) from available sources
        pct_damaged = max(cop_pct, wfp_pct)

        # Score using Housing pillar thresholds
        housing_phase = _pct_score(pct_damaged, "Housing")

        # Build source description
        sources = []
        if cop_total > 0:
            sources.append(f"Copernicus EMSR872 ({cop_dmg}/{cop_total})")
        if wfp_total > 0:
            sources.append(f"WFP/Vantor AI ({wfp_dmg}/{wfp_total})")

        # Confidence: based on sample size
        total_pts = cop_total + wfp_total
        if total_pts >= 50:
            confidence = "high"
        elif total_pts >= 10:
            confidence = "indicative"
        else:
            confidence = "low"

        # Satellite can only assess Housing damage — single-pillar estimate
        pillars = {"Housing": housing_phase}
        sat_sev[m] = {
            "phase": housing_phase,
            "confidence": confidence,
            "source": "; ".join(sources),
            "source_type": "Sat Imagery/Copernicus+WFP" if (cop_total and wfp_total)
                           else "Sat Imagery/Copernicus" if cop_total
                           else "Sat Imagery/WFP",
            "pillars": pillars,
            "weighted": float(housing_phase),
            "cop_pct_damaged": round(cop_pct, 1),
            "wfp_pct_damaged": round(wfp_pct, 1),
        }

    return sat_sev


def merge_severity(sev_results, sat_sev, pcm):
    """Three-tier severity merge: IDA > Satellite > SDR.

    Returns merged dict: {municipality_name(lowercase): {phase, label, source_type,
    source, justification_suffix, confidence}}.

    Priority:
      1. IDA (field verification) — highest
      2. Satellite imagery (Copernicus + WFP) — where no IDA
      3. SDR (secondary data review) — where neither IDA nor satellite
    """
    phase_labels = {
        1: "Phase 1 – Minimal impact / adequate conditions",
        2: "Phase 2 – Low impact",
        3: "Phase 3 – Moderate impact",
        4: "Phase 4 – High impact",
        5: "Phase 5 – Extreme impact / critical conditions",
    }

    merged = {}

    # Start with all municipalities from pcm (Chuuk 40 + Yap IDA-covered 2 = 42)
    for key, info in pcm.items():
        m = info["name"]

        if m in sev_results:
            # Tier 1: IDA — field-verified, takes precedence
            sr = sev_results[m]
            phase = sr["derived"]

            # Build pillar detail string for justification
            p = sr["pillars"]
            pillar_str = (f"Housing={p['Housing']}, Disp={p['Displacement']}, "
                         f"WASH={p['WASH']}, Food={p['Food Security']}, "
                         f"Health={p['Health']}, Mort={p['Mortality']}")

            # If satellite also available, note it as corroborating
            sat_note = ""
            if m in sat_sev:
                ss = sat_sev[m]
                sat_note = (f"; Satellite corroboration: {ss['source']} "
                           f"({ss['cop_pct_damaged']}%/{ss['wfp_pct_damaged']}% damaged)")

            merged[key] = {
                "phase": phase,
                "label": phase_labels.get(phase, ""),
                "source_type": "IDA",
                "source": f"IDA Field Assessment (n={sr['agg']['n']}, "
                         f"pop={sr['agg']['pop']})",
                "justification_suffix": (
                    f"IDA-derived severity: weighted={sr['weighted']:.2f}, "
                    f"pillars=[{pillar_str}], "
                    f"confidence={sr['confidence']}{sat_note}"
                ),
                "confidence": sr["confidence"],
            }

        elif m in sat_sev:
            # Tier 2: Satellite imagery — when no IDA available
            ss = sat_sev[m]
            merged[key] = {
                "phase": ss["phase"],
                "label": phase_labels.get(ss["phase"], ""),
                "source_type": ss["source_type"],
                "source": ss["source"],
                "justification_suffix": (
                    f"Satellite-derived severity (Housing pillar only): "
                    f"cop={ss['cop_pct_damaged']}% damaged, "
                    f"wfp={ss['wfp_pct_damaged']}% damaged, "
                    f"confidence={ss['confidence']}"
                ),
                "confidence": ss["confidence"],
            }

        else:
            # Tier 3: SDR — keep existing severity from CSV
            merged[key] = {
                "phase": info["phase"],
                "label": phase_labels.get(info["phase"], ""),
                "source_type": "SDR",
                "source": None,  # keep existing
                "justification_suffix": None,  # keep existing
                "confidence": "low",
            }

    return merged


def override_severity(sev_results, pcm, sinlaku):
    """Override SDR severity with IDA-derived severity where data exists.

    Mutates pcm entries and sinlaku records in place.
    """
    for m, sr in sev_results.items():
        key = m.lower()
        if key in pcm:
            pcm[key]["phase"] = sr["derived"]

    for r in sinlaku:
        m = r.get("official") or r["municipality"]
        key = m.lower()
        if key in pcm:
            r["phase"] = pcm[key]["phase"]


def write_severity_csv(pcm, merged=None, affected_pop_data=None):
    """Write updated severity back to severity CSV (Chuuk + Yap).

    If ``merged`` is provided (from merge_severity), uses the 3-tier
    source_type, source, and justification.  Otherwise falls back to
    phase-only update (legacy behaviour).

    If ``affected_pop_data`` is provided, adds/updates the
    affected_pop_central column.
    """
    phase_labels = {
        1: "Phase 1 – Minimal impact / adequate conditions",
        2: "Phase 2 – Low impact",
        3: "Phase 3 – Moderate impact",
        4: "Phase 4 – High impact",
        5: "Phase 5 – Extreme impact / critical conditions",
    }

    # Build affected pop lookup by pcode
    aff_by_pcode = {}
    if affected_pop_data:
        for ap in affected_pop_data:
            aff_by_pcode[ap["pcode"]] = ap["affected"]

    sev_rows = []
    with open(SEV_PATH, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        # Add affected_pop_central column if not already present
        if "affected_pop_central" not in fieldnames:
            fieldnames.append("affected_pop_central")
        for row in reader:
            nm = row["adm2_name"].strip().lower()
            if nm in pcm:
                row["severity_phase"] = str(pcm[nm]["phase"])
                row["severity_label"] = phase_labels.get(
                    pcm[nm]["phase"], row["severity_label"])

                # Apply merged metadata if available
                if merged and nm in merged:
                    mg = merged[nm]
                    row["severity_phase"] = str(mg["phase"])
                    row["severity_label"] = mg["label"]
                    row["source_type"] = mg["source_type"]
                    if mg["source"] is not None:
                        row["source"] = mg["source"]
                    if mg["justification_suffix"] is not None:
                        row["justification"] = mg["justification_suffix"]
                    row["date_assigned"] = _today_str()

            # Add affected pop
            pcode = row.get("adm2_pcode", "")
            row["affected_pop_central"] = aff_by_pcode.get(pcode, "")

            sev_rows.append(row)
    with open(SEV_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sev_rows)
    # Also write timestamped copy
    import shutil
    shutil.copy2(SEV_PATH, SEV_CSV_OUT)
    print(f"  Severity CSV: {SEV_CSV_OUT.name}")


def _today_str():
    """Return today's date as YYYY-MM-DD."""
    from datetime import date
    return date.today().isoformat()
