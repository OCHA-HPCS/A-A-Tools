"""Core data loading, constants, and shared helpers for report generation.

Loads IDA, severity, satellite, and SDR data; provides common structures
(event context, geographic lookups, OCHA styling constants) used by all
report sub-modules.
"""

import csv
import json
import os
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


def download_ts_label():
    """Return a human-readable download timestamp for report metadata."""
    # Prefer the value set by the IDA core module (set by download_kobo_fsm.py)
    try:
        from ida.core import DOWNLOAD_TS
        if DOWNLOAD_TS is not None:
            return DOWNLOAD_TS.strftime("%Y-%m-%d %H:%M %Z")
    except ImportError:
        pass
    env_ts = os.getenv("KOBO_FSM_LAST_DOWNLOAD", "")
    if env_ts:
        return env_ts
    return "manual export (timestamp not tracked)"

# ── OCHA brand colours ──

OCHA_BLUE_HEX = "#009EDB"
BLACK_HEX = "#000000"
GREY_HEX = "#808080"
WHITE_HEX = "#FFFFFF"
LIGHT_BLUE_HEX = "#D6EAF8"

# Yellow-to-orange severity palette
SEVERITY_COLORS = {
    5: "#E65100",   # Extreme impact — deep orange
    4: "#FF8A65",   # High impact — medium orange
    3: "#FFB74D",   # Moderate impact — light orange
    2: "#FFE082",   # Low impact — amber/yellow
    1: "#FFF9C4",   # Minimal impact — pale yellow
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

ALL_PHASES = [5, 4, 3, 2, 1]  # always include all phases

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

PILLAR_NAMES = [
    "Housing", "Displacement", "WASH", "Food Security", "Health", "Mortality",
]
PILLAR_SHORT = {
    "Housing": "Hous", "Displacement": "Disp", "WASH": "WASH",
    "Food Security": "Food", "Health": "Hlth", "Mortality": "Mort",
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

def load_event_config(event_slug):
    """Load event metadata from events.json."""
    with open(EVENTS_JSON, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    ev = cfg["events"].get(event_slug)
    if not ev:
        raise ValueError(f"Event '{event_slug}' not found in events.json")
    return ev


# ── Severity CSV loader ──

def load_severity(event_slug):
    """Load severity CSV into list of dicts with parsed numeric fields.

    Returns list of dicts, each representing one municipality row.
    """
    sev_path = (BASE / "data" / "events" / event_slug
                / "severity" / "chuuk_severity.csv")
    if not sev_path.exists():
        return []
    rows = []
    with open(sev_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["severity_phase"] = si(row.get("severity_phase")) or 0
            row["population_2024_est"] = si(row.get("population_2024_est")) or 0
            row["population_2010"] = si(row.get("population_2010")) or 0
            rows.append(row)
    return rows


# ── IDA data loader (uses the ida package) ──

def load_ida_data():
    """Load and prepare IDA records using the ida.core module.

    Returns (all_records, sinlaku_records, pcodes_map).
    """
    import sys
    sys.path.insert(0, str(BASE / "scripts"))
    from ida.core import load_ida, load_pcodes, match_pc, apply_quality_flags

    recs = load_ida()
    pcm = load_pcodes()

    for r in recs:
        if r.get("state_clean") == "Chuuk":
            info, mt = match_pc(r["municipality"], pcm)
            r["pcode"] = info["pcode"] if info else ""
            r["official"] = info["name"] if info else ""
            r["match"] = mt
            r["phase"] = info["phase"] if info else ""
            r["region"] = info["region"] if info else ""
            r["sub_group"] = info.get("sub_group", "") if info else ""
            r["main_outer"] = info.get("main_outer", "") if info else ""
            r["pop24"] = info["pop24"] if info else ""
        else:
            r.update(pcode="", official="", match="", region="",
                     sub_group="", main_outer="", phase="", pop24="")

    apply_quality_flags(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    return recs, sinlaku, pcm


# ── Satellite data loader ──

def load_satellite_data():
    """Load Copernicus + WFP satellite data.

    Returns (cop_summary, cop_agg, wfp_agg) — each may be empty dict/list.
    """
    import sys
    sys.path.insert(0, str(BASE / "scripts"))
    try:
        from ida.satellite import (
            load_builtup_csv, load_summary, spatial_join_adm2,
            aggregate_by_municipality,
            load_wfp_csv, spatial_join_wfp_adm2, aggregate_wfp_by_municipality,
        )
        cop_summary = load_summary()
        cop_rows = load_builtup_csv()
        if cop_rows:
            cop_rows = spatial_join_adm2(cop_rows)
        cop_agg = aggregate_by_municipality(cop_rows) if cop_rows else {}

        wfp_rows = load_wfp_csv()
        if wfp_rows:
            wfp_rows = spatial_join_wfp_adm2(wfp_rows)
        wfp_agg = aggregate_wfp_by_municipality(wfp_rows) if wfp_rows else {}
    except (ImportError, FileNotFoundError):
        cop_summary, cop_agg, wfp_agg = {}, {}, {}
    return cop_summary, cop_agg, wfp_agg


# ── SDR context loader ──

def load_sdr_context(event_slug, territory="fsm"):
    """Scan SDR folder for markdown/text files and extract context snippets.

    Returns dict mapping filename -> content string for .md files.
    """
    sdr_dir = BASE / "data" / "SDR" / event_slug / territory
    if not sdr_dir.exists():
        return {}
    context = {}
    for fp in sorted(sdr_dir.iterdir()):
        if fp.suffix.lower() in (".md", ".txt"):
            context[fp.name] = fp.read_text(encoding="utf-8", errors="replace")
    return context


# ── Aggregation helpers ──

def aggregate_by_geography(severity_rows, group_key):
    """Aggregate severity rows by a geographic key (region, sub_group, main_outer).

    Returns dict: group_value -> {
        munis, pop, phase_counts, phase_pop, regional_phase,
        avg_severity, pillar_avgs: {Housing: avg, ...}
    }

    ``regional_phase`` is an integer severity assigned to the group using
    population-weighted averaging, rounded to the nearest integer and
    capped at the highest phase actually observed in the group.  This
    avoids fractional phases (e.g. 3.6) and never assigns a phase higher
    than what any individual municipality received.
    """
    groups = defaultdict(lambda: {
        "munis": [],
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
        g["munis"].append(row["adm2_name"])
        muni_pop = row["population_2024_est"]
        g["pop"] += muni_pop
        phase = row["severity_phase"]
        g["phase_counts"][phase] += 1
        g["phase_pop"][phase] += muni_pop
        g["severity_sum"] += phase
        g["weighted_severity_sum"] += phase * muni_pop
        g["count"] += 1

        # Parse pillar scores from justification
        pillars = _parse_pillars(row.get("justification", ""))
        for p, score in pillars.items():
            g["pillar_sums"][p] += score

    result = {}
    for key, g in groups.items():
        n = g["count"]
        total_pop = g["pop"]

        # Population-weighted average, rounded to integer
        if total_pop > 0:
            weighted_avg = g["weighted_severity_sum"] / total_pop
        else:
            weighted_avg = g["severity_sum"] / n if n else 0

        max_observed = max(g["phase_counts"].keys()) if g["phase_counts"] else 0
        regional_phase = min(round(weighted_avg), max_observed)
        regional_phase = max(regional_phase, 1)  # floor at 1

        result[key] = {
            "munis": g["munis"],
            "muni_count": n,
            "pop": total_pop,
            "phase_counts": dict(g["phase_counts"]),
            "phase_pop": dict(g["phase_pop"]),
            "regional_phase": regional_phase,
            "avg_severity": round(g["severity_sum"] / n, 2) if n else 0,
            "pillar_avgs": {
                p: round(g["pillar_sums"][p] / n, 1) if n else 0
                for p in PILLAR_NAMES
            },
        }
    return result


def _parse_pillars(justification):
    """Extract pillar scores from justification string.

    Example: 'pillars=[Housing=4, Disp=3, WASH=1, Food=4, Health=1, Mort=2]'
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
        # Map short names back to full
        name_map = {
            "Hous": "Housing", "Housing": "Housing",
            "Disp": "Displacement", "Displacement": "Displacement",
            "WASH": "WASH",
            "Food": "Food Security", "Food Security": "Food Security",
            "Hlth": "Health", "Health": "Health",
            "Mort": "Mortality", "Mortality": "Mortality",
        }
        full = name_map.get(name, name)
        pillars[full] = sf(val)
    return pillars


def aggregate_ida_by_municipality(sinlaku, pcm):
    """Aggregate deduplicated IDA records by municipality.

    Returns dict: muni_name -> {pop, hh, dead, injured, missing, sick,
        disp_pop, h_ok, h_minor, h_major, h_destroyed, ...}
    """
    agg = defaultdict(lambda: {
        "pop": 0, "hh": 0, "dead": 0, "injured": 0, "missing": 0,
        "sick": 0, "disp_pop": 0, "disp_hh": 0,
        "h_ok": 0, "h_minor": 0, "h_major": 0, "h_destroyed": 0,
        "records": 0, "pcode": "", "region": "", "sub_group": "",
        "main_outer": "", "phase": 0, "pop24": 0,
        "water_safe_no": 0, "health_no": 0,
        "food_durations": [],
    })
    for r in sinlaku:
        m = r.get("official") or r.get("municipality", "")
        if not m:
            continue
        a = agg[m]
        a["pop"] += si(r.get("pop")) or 0
        a["hh"] += si(r.get("hh")) or 0
        a["dead"] += si(r.get("dead")) or 0
        a["injured"] += si(r.get("injured")) or 0
        a["missing"] += si(r.get("missing")) or 0
        a["sick"] += si(r.get("sick")) or 0
        a["disp_pop"] += si(r.get("disp_pop")) or 0
        a["disp_hh"] += si(r.get("disp_hh")) or 0
        a["h_ok"] += si(r.get("h_ok")) or 0
        a["h_minor"] += si(r.get("h_minor")) or 0
        a["h_major"] += si(r.get("h_major")) or 0
        a["h_destroyed"] += si(r.get("h_destroyed")) or 0
        a["records"] += 1
        a["pcode"] = r.get("pcode", "")
        a["region"] = r.get("region", "")
        a["sub_group"] = r.get("sub_group", "")
        a["main_outer"] = r.get("main_outer", "")
        a["phase"] = r.get("phase", 0)
        a["pop24"] = r.get("pop24", 0)
        if r.get("water_safe") == "No":
            a["water_safe_no"] += 1
        if r.get("health_access") == "No":
            a["health_no"] += 1
        fd = r.get("food_dur", "")
        if fd:
            a["food_durations"].append(fd)
    return dict(agg)


def compute_totals(muni_agg):
    """Compute grand totals from municipality aggregation."""
    totals = defaultdict(int)
    for m, a in muni_agg.items():
        for k in ("pop", "hh", "dead", "injured", "missing", "sick",
                  "disp_pop", "disp_hh", "h_ok", "h_minor", "h_major",
                  "h_destroyed", "records"):
            totals[k] += a[k]
    totals["h_damaged"] = totals["h_minor"] + totals["h_major"] + totals["h_destroyed"]
    totals["h_total"] = totals["h_ok"] + totals["h_damaged"]
    return dict(totals)


def compute_data_collection_range(sinlaku):
    """Extract earliest and latest assessment dates from IDA records.

    Returns (earliest_str, latest_str) in 'YYYY-MM-DD' format,
    or ('N/A', 'N/A') if no parseable dates found.
    """
    from datetime import datetime as _dt
    dates = []
    for r in sinlaku:
        raw = r.get("date_parsed") or r.get("date", "")
        if not raw:
            continue
        raw_s = str(raw).strip()[:10]
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
            try:
                dates.append(_dt.strptime(raw_s, fmt))
                break
            except ValueError:
                continue
    if not dates:
        return "N/A", "N/A"
    earliest = min(dates).strftime("%Y-%m-%d")
    latest = max(dates).strftime("%Y-%m-%d")
    return earliest, latest
