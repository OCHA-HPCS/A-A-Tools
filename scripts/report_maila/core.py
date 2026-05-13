"""Core data loading, constants, and shared helpers for Maila report generation.

Loads IDA field data, computes severity per ward, provides geographic lookups
and OCHA styling constants used by all Maila report sub-modules.

Geography: Solomon Islands — Province → Constituency → Ward → Village
Pillars: Housing, Services Access, Food Security, Health, Infrastructure, Mortality
"""

import csv
import json
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

# ── Paths ──

BASE = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = BASE / "config"
EVENTS_JSON = CONFIG_DIR / "events.json"

_CEST = timezone(timedelta(hours=2))
_NOW = datetime.now(_CEST)
TIMESTAMP = _NOW.strftime("%d%m%Y-%Hh%MCEST")
DATE_LABEL = _NOW.strftime("%d %B %Y")

# ── OCHA brand colours ──

OCHA_BLUE_HEX = "#009EDB"
BLACK_HEX = "#000000"
GREY_HEX = "#808080"
WHITE_HEX = "#FFFFFF"
LIGHT_BLUE_HEX = "#D6EAF8"

# Yellow-to-orange severity palette (IDA-derived 5-phase scale)
SEVERITY_COLORS = {
    5: "#E65100",
    4: "#FF8A65",
    3: "#FFB74D",
    2: "#FFE082",
    1: "#FFF9C4",
}
SEVERITY_LABELS = {
    5: "Phase 5 – Extreme impact / critical conditions",
    4: "Phase 4 – High impact",
    3: "Phase 3 – Moderate impact",
    2: "Phase 2 – Low impact",
    1: "Phase 1 – Minimal impact / adequate conditions",
}

SEVERITY_SHORT = {
    5: "Extreme impact",
    4: "High impact",
    3: "Moderate impact",
    2: "Low impact",
    1: "Minimal impact",
}

ALL_PHASES = [5, 4, 3, 2, 1]

SEVERITY_SCALE = [
    (1, "Minimal impact / adequate conditions",
     "Essential basic services and ability to meet needs for survival, protection, "
     "and dignity are intact. No significant housing damage or displacement. "
     "Households meet basic food and non-food needs without atypical coping strategies. "
     "Health services functional; no excess mortality. Livelihood systems adequate; "
     "coping mechanisms are sustainable."),
    (2, "Low impact",
     "Deterioration of living conditions with stressed basic services and borderline "
     "inability to meet basic sectoral needs. Minor housing damage; limited displacement. "
     "Households meet minimum food needs but cannot afford essential non-food expenditures "
     "without stress-level coping strategies. Basic services partially disrupted; "
     "livelihoods under stress but still functioning."),
    (3, "Moderate impact",
     "Elevated deterioration of living conditions and human wellbeing. Moderate strain on "
     "basic services and moderate inability to meet needs for survival, protection, and "
     "dignity. Notable housing damage and localised displacement; water and sanitation "
     "access degraded. Food consumption gaps or minimum needs met only through accelerated "
     "depletion of livelihood assets. Health services under pressure; increased morbidity."),
    (4, "High impact",
     "Elevated mortality or risk of death. High strain on basic services and extreme inability "
     "to meet needs for survival, protection, and dignity. Severe housing destruction and "
     "large-scale displacement; significant disruption to water, sanitation, and health "
     "services. Large food consumption gaps; households resort to emergency coping strategies "
     "including asset liquidation. Livelihoods face near-complete collapse."),
    (5, "Extreme impact / critical conditions",
     "Widespread mortality or risk of death. Collapse of basic services and total inability "
     "to meet needs for survival, protection, and dignity. Near-complete destruction of "
     "housing and infrastructure; mass displacement with no prospect of return. Acute food "
     "and water deprivation; health system non-functional. Livelihood systems have collapsed; "
     "households face destitution with no remaining coping capacity."),
]

# SLB-specific pillars (adapted from ida_maila/severity.py)
PILLAR_NAMES = [
    "Housing", "Services Access", "Food Security", "Health",
    "Infrastructure", "Mortality",
]
PILLAR_SHORT = {
    "Housing": "Hous",
    "Services Access": "Svcs",
    "Food Security": "Food",
    "Health": "Hlth",
    "Infrastructure": "Infra",
    "Mortality": "Mort",
}

FONT_PRIMARY = "Roboto"
FONT_FALLBACK = "Calibri"


# ── Helpers ──

def si(v):
    """Safe int conversion."""
    if v is None or v == "":
        return None
    try:
        return int(float(str(v).strip()))
    except (ValueError, TypeError):
        return None


def sf(v, default=0.0):
    """Safe float conversion."""
    if v is None or v == "":
        return default
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return default


def pct(num, denom, decimals=1):
    """Safe percentage calculation."""
    if not denom:
        return 0.0
    return round(num / denom * 100, decimals)


def fmt_num(n):
    """Format number with comma separators."""
    if n is None:
        return "–"
    return f"{n:,}"


# ── Event context ──

def load_event_config(event_slug="maila-slb"):
    """Load event metadata from events.json."""
    with open(EVENTS_JSON, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    ev = cfg["events"].get(event_slug)
    if not ev:
        raise ValueError(f"Event '{event_slug}' not found in events.json")
    return ev


# ── IDA data loader (uses the ida_maila package) ──

def load_ida_data():
    """Load and prepare IDA records using the ida_maila.core module.

    Returns (all_records, ward_agg, totals, severity_results).
    """
    import sys
    sys.path.insert(0, str(BASE / "scripts"))
    from ida_maila.core import load_ida, aggregate_by_ward, compute_totals
    from ida_maila.quality import apply_quality_flags
    from ida_maila.dedup import detect_duplicates
    from ida_maila.severity import compute_severity

    recs = load_ida()
    apply_quality_flags(recs)
    detect_duplicates(recs)
    ward_agg = aggregate_by_ward(recs)
    totals = compute_totals(recs)
    sev_results = compute_severity(recs)

    return recs, ward_agg, totals, sev_results


# ── Data collection summary ──

def build_collection_summary(recs, ward_agg, totals):
    """Build data collection metadata for the report.

    Returns dict with date ranges, record counts by province/constituency/ward,
    and coverage statistics.
    """
    from collections import Counter

    # Date range
    dates = [r.get("assess_date", "") for r in recs if r.get("assess_date")]
    date_min = min(dates) if dates else ""
    date_max = max(dates) if dates else ""

    # Records by province
    prov_counts = Counter(r.get("province_clean", "") for r in recs)
    # Records by constituency
    const_counts = Counter(r.get("constituency_clean", "") for r in recs)
    # Records by ward
    ward_counts = Counter(r.get("ward_clean", "") for r in recs)

    # Date range by province
    prov_dates = {}
    for r in recs:
        p = r.get("province_clean", "")
        d = r.get("assess_date", "")
        if d:
            prov_dates.setdefault(p, []).append(d)

    prov_date_ranges = {}
    for p, ds in sorted(prov_dates.items()):
        prov_date_ranges[p] = {"start": min(ds), "end": max(ds), "n": len(ds)}

    # Ward-level details
    ward_details = []
    for ward, agg in sorted(ward_agg.items()):
        ward_details.append({
            "ward": ward,
            "province": agg.get("province", ""),
            "constituency": agg.get("constituency", ""),
            "records": agg.get("n", 0),
            "population": agg.get("pop", 0),
            "households": agg.get("hh", 0),
            "villages": len(agg.get("villages", set())),
        })

    return {
        "total_records": len(recs),
        "date_min": date_min,
        "date_max": date_max,
        "provinces": dict(sorted(prov_counts.items())),
        "constituencies": dict(sorted(const_counts.items())),
        "wards": dict(sorted(ward_counts.items())),
        "province_date_ranges": prov_date_ranges,
        "ward_details": ward_details,
        "total_population": totals.get("pop", 0),
        "total_households": totals.get("hh", 0),
        "total_houses": totals.get("houses", 0),
        "total_wards": len(ward_agg),
        "total_provinces": len(prov_counts),
        "total_constituencies": len(const_counts),
    }


# ── Severity row builder ──

def build_severity_rows(sev_results, ward_agg):
    """Build severity CSV-style rows from computed severity results.

    Returns list of dicts matching the structure used by the report modules,
    keyed by ward instead of municipality.
    """
    from ida_maila.core import (
        ADM0_NAME, ADM0_PCODE, ADM1_PCODES, ADM2_PCODES,
        ADM3_PCODES, WARD_CONSTITUENCY, PHASE_LABELS,
    )

    rows = []
    for ward, sr in sorted(sev_results.items()):
        agg = sr["agg"]
        constituency = agg.get("constituency", "") or WARD_CONSTITUENCY.get(ward, "")
        # Derive province from ward prefix
        ward_num = ward.split()[0] if ward else ""
        if ward_num.startswith("1"):
            province = "Choiseul"
        elif ward_num.startswith("2"):
            province = "Western"
        elif ward_num.startswith("5"):
            province = "Rennell-Bell"
        else:
            province = agg.get("province", "") or ""

        pop = agg.get("pop", 0)
        phase = sr["derived"]
        pillars = sr["pillars"]

        # Build justification string matching Chuuk format
        pillar_str = ", ".join(
            f"{PILLAR_SHORT.get(p, p)}={pillars.get(p, 0)}"
            for p in PILLAR_NAMES
        )
        justification = (
            f"IDA-derived severity: weighted={sr['weighted']:.2f}, "
            f"pillars=[{pillar_str}], confidence={sr['confidence']}"
        )
        if sr.get("notes"):
            justification += "; " + "; ".join(sr["notes"])

        rows.append({
            "event_name": "Tropical Cyclone Maila",
            "event_glide": "TC-2026-000051-SLB",
            "adm0_name": ADM0_NAME,
            "adm0_pcode": ADM0_PCODE,
            "adm1_name": province,
            "adm1_pcode": ADM1_PCODES.get(province, ""),
            "adm2_name": constituency,
            "adm2_pcode": ADM2_PCODES.get(constituency, ""),
            "adm3_name": ward,
            "adm3_pcode": ADM3_PCODES.get(ward, ""),
            "province": province,
            "constituency": constituency,
            "ward": ward,
            "population_assessed": pop,
            "severity_phase": phase,
            "severity_label": PHASE_LABELS.get(phase, f"Phase {phase}"),
            "date_assigned": _NOW.strftime("%Y-%m-%d"),
            "source": f"IDA Field Assessment (n={agg.get('n', 0)}, pop={pop})",
            "source_type": "IDA",
            "justification": justification,
            "confidence": sr["confidence"],
            # Aggregated ward stats
            "n_records": agg.get("n", 0),
            "hh": agg.get("hh", 0),
            "houses": agg.get("houses", 0),
            "dead": agg.get("dead", 0),
            "missing": agg.get("missing", 0),
            "injured": agg.get("injured", 0),
            "h_minor": agg.get("h_minor", 0),
            "h_moderate": agg.get("h_moderate", 0),
            "h_significant": agg.get("h_significant", 0),
            "h_destroyed": agg.get("h_destroyed", 0),
        })

    return rows


# ── SDR context loader ──

def load_sdr_context(event_slug="maila-slb", territory="slb"):
    """Scan SDR folder for PDF/markdown/text files and return names.

    Returns dict mapping filename -> content string for .md/.txt files,
    and filename -> "(PDF)" for PDFs.
    """
    sdr_dir = BASE / "data" / "SDR" / event_slug / territory
    if not sdr_dir.exists():
        return {}
    context = {}
    for fp in sorted(sdr_dir.iterdir()):
        if fp.suffix.lower() in (".md", ".txt"):
            context[fp.name] = fp.read_text(encoding="utf-8", errors="replace")
        elif fp.suffix.lower() == ".pdf":
            context[fp.name] = f"(PDF document: {fp.name})"
    return context


# ── Aggregation helpers ──

def aggregate_by_geography(severity_rows, group_key):
    """Aggregate severity rows by a geographic key (province, constituency).

    Returns dict: group_value -> {
        wards, pop, phase_counts, phase_pop, regional_phase,
        avg_severity, pillar_avgs
    }
    """
    groups = defaultdict(lambda: {
        "wards": [],
        "pop": 0,
        "phase_counts": defaultdict(int),
        "phase_pop": defaultdict(int),
        "severity_sum": 0,
        "weighted_severity_sum": 0,
        "pillar_sums": defaultdict(float),
        "count": 0,
    })

    for row in severity_rows:
        key = row.get(group_key, "Unknown") or "Unknown"
        g = groups[key]
        g["wards"].append(row["ward"])
        ward_pop = row["population_assessed"]
        g["pop"] += ward_pop
        phase = row["severity_phase"]
        g["phase_counts"][phase] += 1
        g["phase_pop"][phase] += ward_pop
        g["severity_sum"] += phase
        g["weighted_severity_sum"] += phase * ward_pop
        g["count"] += 1

        # Parse pillar scores from justification
        pillars = _parse_pillars(row.get("justification", ""))
        for p, score in pillars.items():
            g["pillar_sums"][p] += score

    result = {}
    for key, g in groups.items():
        n = g["count"]
        total_pop = g["pop"]

        if total_pop > 0:
            weighted_avg = g["weighted_severity_sum"] / total_pop
        else:
            weighted_avg = g["severity_sum"] / n if n else 0

        max_observed = max(g["phase_counts"].keys()) if g["phase_counts"] else 0
        regional_phase = min(round(weighted_avg), max_observed)
        regional_phase = max(regional_phase, 1)

        result[key] = {
            "wards": g["wards"],
            "ward_count": n,
            "pop": total_pop,
            "phase_counts": dict(g["phase_counts"]),
            "phase_pop": dict(g["phase_pop"]),
            "regional_phase": regional_phase,
            "avg_severity": round(g["severity_sum"] / n, 2) if n else 0,
            "pillar_avgs": {
                p: round(g["pillar_sums"][p] / n) if n else 0
                for p in PILLAR_NAMES
            },
        }
    return result


def _parse_pillars(justification):
    """Extract pillar scores from justification string.

    Handles both long and short pillar names.
    """
    import re
    pillars = {}
    m = re.search(r"pillars=\[([^\]]+)\]", justification)
    if not m:
        return pillars
    for pair in m.group(1).split(","):
        pair = pair.strip()
        if "=" not in pair:
            continue
        name, val = pair.split("=", 1)
        name = name.strip()
        name_map = {
            "Hous": "Housing", "Housing": "Housing",
            "Svcs": "Services Access", "Services Access": "Services Access",
            "Food": "Food Security", "Food Security": "Food Security",
            "Hlth": "Health", "Health": "Health",
            "Infra": "Infrastructure", "Infrastructure": "Infrastructure",
            "Mort": "Mortality", "Mortality": "Mortality",
        }
        full = name_map.get(name, name)
        pillars[full] = sf(val)
    return pillars


def aggregate_ida_by_ward(recs, ward_agg):
    """Reshape ward_agg for report consumption.

    Returns dict: ward_name -> {pop, hh, dead, injured, missing, ...}
    """
    result = {}
    for ward, a in ward_agg.items():
        h_total = (a.get("h_minor", 0) + a.get("h_moderate", 0) +
                   a.get("h_significant", 0) + a.get("h_destroyed", 0))
        result[ward] = {
            "pop": a.get("pop", 0),
            "hh": a.get("hh", 0),
            "houses": a.get("houses", 0),
            "dead": a.get("dead", 0),
            "injured": a.get("injured", 0),
            "missing": a.get("missing", 0),
            "h_minor": a.get("h_minor", 0),
            "h_moderate": a.get("h_moderate", 0),
            "h_significant": a.get("h_significant", 0),
            "h_destroyed": a.get("h_destroyed", 0),
            "h_total": h_total,
            "records": a.get("n", 0),
            "constituency": a.get("constituency", ""),
            "province": a.get("province", ""),
            "villages": a.get("villages", set()),
        }
    return result


def compute_report_totals(ward_report_agg):
    """Compute grand totals from ward report aggregation."""
    totals = defaultdict(int)
    for w, a in ward_report_agg.items():
        for k in ("pop", "hh", "dead", "injured", "missing",
                  "h_minor", "h_moderate", "h_significant", "h_destroyed",
                  "h_total", "records", "houses"):
            totals[k] += a.get(k, 0)
    totals["h_damaged"] = (totals["h_minor"] + totals["h_moderate"] +
                           totals["h_significant"] + totals["h_destroyed"])
    return dict(totals)
