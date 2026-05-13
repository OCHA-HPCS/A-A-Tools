"""Multi-signal duplicate detection for TC Maila IDA records.

Applies different dedup strategies for Community vs Household assessments:

Community Assessments:
  - Same ward + same village = likely duplicate (keep latest)
  - Also scores on GPS/date/numeric similarity with standard threshold

Household Assessments:
  - Multiple HH records per village are EXPECTED (one per household)
  - Only flag as duplicate when GPS is near-identical (<30m) AND numeric
    fields match highly (>80%) — indicating the same household was
    submitted twice, not two different households in the same village

All weights and thresholds configurable via config/ida_severity_policy.json.
"""

import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .core import si

# ── Policy loading ──

_POLICY_PATH = Path(__file__).resolve().parent.parent.parent / (
    "config/ida_severity_policy.json")

_DEFAULT_DEDUP = {
    "weights": {
        "gps": 0.35, "date": 0.15, "village": 0.20,
        "numeric": 0.30,
    },
    "threshold_community": 0.60,
    "threshold_hh": 0.85,
    "gps_close_m": 100,
    "gps_far_m": 500,
    "gps_hh_close_m": 30,
    "numeric_high": 0.80,
    "numeric_partial": 0.50,
    # Solomon Islands bounding box
    "slb_bbox": {
        "lat_min": -13.0, "lat_max": -4.0,
        "lon_min": 155.0, "lon_max": 170.0,
    },
}


def _load_dedup_policy():
    """Load dedup config from policy JSON or return defaults."""
    try:
        with open(_POLICY_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cfg = raw.get("dedup_maila", _DEFAULT_DEDUP)
        merged = {**_DEFAULT_DEDUP, **cfg}
        merged["weights"] = {**_DEFAULT_DEDUP["weights"],
                             **cfg.get("weights", {})}
        merged["slb_bbox"] = {**_DEFAULT_DEDUP["slb_bbox"],
                              **cfg.get("slb_bbox", {})}
        return merged
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return _DEFAULT_DEDUP


_CFG = _load_dedup_policy()

# Key numeric fields for fingerprint comparison
_NUM_FIELDS = ("total_pop", "total_hh", "total_houses",
               "h_minor_n", "h_moderate_n", "h_signif_n", "h_destroyed_n",
               "dead_f", "dead_m", "injured_f", "injured_m")

# HH-specific numeric fields (household-level data)
_HH_NUM_FIELDS = ("hh_f_lt1", "hh_f_1_5", "hh_f_6_14", "hh_f_15_24",
                  "hh_f_25_59", "hh_f_60p", "hh_m_lt1", "hh_m_1_5",
                  "hh_m_6_14", "hh_m_15_24", "hh_m_25_59", "hh_m_60p")


def _parse_gps(r):
    """Return (lat, lon) floats or (None, None)."""
    lat, lon = r.get("lat"), r.get("lon")
    if lat is not None and lon is not None:
        try:
            return float(lat), float(lon)
        except (ValueError, TypeError):
            pass
    return None, None


def _gps_valid(lat, lon):
    """True if coordinates fall inside the configured SLB bounding box."""
    bb = _CFG["slb_bbox"]
    return (bb["lat_min"] <= lat <= bb["lat_max"]
            and bb["lon_min"] <= lon <= bb["lon_max"])


def _haversine_m(lat1, lon1, lat2, lon2):
    """Haversine distance in metres."""
    R = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _village_tokens(name):
    """Normalise village name to a set of lowercase tokens."""
    return set((name or "").strip().lower().replace("-", " ").split())


def _village_similarity(a, b):
    """Token-overlap similarity between two village names (0.0–1.0)."""
    ta, tb = _village_tokens(a), _village_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta), len(tb))


def _numeric_match_ratio(r1, r2, fields=None):
    """Fraction of key numeric fields where both records have the same value."""
    matches = 0
    compared = 0
    for f in (fields or _NUM_FIELDS):
        v1, v2 = si(r1.get(f)), si(r2.get(f))
        if v1 is None and v2 is None:
            continue
        compared += 1
        if v1 == v2:
            matches += 1
    return matches / compared if compared else 0.0


def _is_hh(r):
    """True if the record is a Household Assessment."""
    return "Household" in (r.get("assess_type") or "")


def _score_pair_community(r1, r2):
    """Score a Community–Community pair. Standard multi-signal approach."""
    w = _CFG["weights"]
    score = 0.0
    reasons = []

    # Same village name is a strong signal for community records
    v1 = r1.get("village_clean", "")
    v2 = r2.get("village_clean", "")
    vsim = _village_similarity(v1, v2)
    if vsim >= 1.0:
        # Exact same village in same ward = very likely duplicate
        score += 0.50
        reasons.append("same_village")
    elif vsim > 0:
        score += w["village"] * vsim
        reasons.append(f"village_sim={vsim:.0%}")

    # GPS signal
    lat1, lon1 = _parse_gps(r1)
    lat2, lon2 = _parse_gps(r2)
    if (lat1 is not None and lat2 is not None
            and _gps_valid(lat1, lon1) and _gps_valid(lat2, lon2)):
        dist = _haversine_m(lat1, lon1, lat2, lon2)
        if dist < _CFG["gps_close_m"]:
            score += w["gps"]
            reasons.append(f"GPS<{_CFG['gps_close_m']}m({dist:.0f}m)")
        elif dist < _CFG["gps_far_m"]:
            score += w["gps"] * 0.3
            reasons.append(f"GPS<{_CFG['gps_far_m']}m({dist:.0f}m)")

    # Date signal
    d1 = r1.get("date_parsed")
    d2 = r2.get("date_parsed")
    if d1 and d2 and d1 == d2:
        score += w["date"]
        reasons.append("same_date")

    # Numeric field match signal
    nmr = _numeric_match_ratio(r1, r2)
    if nmr >= _CFG["numeric_high"]:
        score += w["numeric"]
        reasons.append(f"numeric={nmr:.0%}")
    elif nmr >= _CFG["numeric_partial"]:
        score += w["numeric"] * 0.4
        reasons.append(f"numeric={nmr:.0%}")

    return score, reasons


def _score_pair_hh(r1, r2):
    """Score a Household–Household pair.

    Multiple HH records per village are expected (different households).
    Only flag when evidence strongly suggests the SAME household was
    submitted twice: very close GPS (<30m) + high numeric match.
    Village name alone is NOT a dedup signal for HH records.
    """
    score = 0.0
    reasons = []

    # GPS signal — must be very close (same house, not just same village)
    lat1, lon1 = _parse_gps(r1)
    lat2, lon2 = _parse_gps(r2)
    gps_close = False
    if (lat1 is not None and lat2 is not None
            and _gps_valid(lat1, lon1) and _gps_valid(lat2, lon2)):
        dist = _haversine_m(lat1, lon1, lat2, lon2)
        if dist < _CFG.get("gps_hh_close_m", 30):
            score += 0.40
            reasons.append(f"GPS<{_CFG.get('gps_hh_close_m', 30)}m({dist:.0f}m)")
            gps_close = True
        elif dist < _CFG["gps_close_m"]:
            score += 0.15
            reasons.append(f"GPS<{_CFG['gps_close_m']}m({dist:.0f}m)")

    # Numeric match — use HH-specific fields for stronger signal
    nmr = _numeric_match_ratio(r1, r2, _HH_NUM_FIELDS)
    if nmr >= _CFG["numeric_high"]:
        score += 0.40
        reasons.append(f"hh_numeric={nmr:.0%}")
    elif nmr >= _CFG["numeric_partial"]:
        score += 0.15
        reasons.append(f"hh_numeric={nmr:.0%}")

    # Same date — only contributes if GPS is already close
    d1 = r1.get("date_parsed")
    d2 = r2.get("date_parsed")
    if d1 and d2 and d1 == d2 and gps_close:
        score += 0.15
        reasons.append("same_date")

    # Village name is NOT used as a signal for HH pairs — it's expected
    # that many HH records share the same village name

    return score, reasons


def _score_pair(r1, r2):
    """Route to appropriate scoring based on assessment type pair."""
    hh1 = _is_hh(r1)
    hh2 = _is_hh(r2)

    if not hh1 and not hh2:
        # Community–Community
        return _score_pair_community(r1, r2)
    elif hh1 and hh2:
        # Household–Household
        return _score_pair_hh(r1, r2)
    else:
        # Mixed Community–HH: these are never duplicates of each other
        # (different form types, different data granularity)
        return 0.0, []


def detect_duplicates(records):
    """Run pairwise multi-signal duplicate scoring within each ward.

    Uses different thresholds for Community vs Household records:
    - Community: threshold 0.60 (same village = strong signal)
    - Household: threshold 0.85 (only flag near-identical GPS + data)
    - Mixed (Community–HH): never flagged as duplicates

    Mutates records in place:
    - Adds 'dedup_score' (float) and 'dedup_reasons' (str) to each record
    - Adds 'is_duplicate' (bool): True for records that should be excluded
    - Appends LIKELY_DUPLICATE to flags for flagged records

    Returns list of (record_idx_kept, record_idx_dropped, score, reasons).
    """
    threshold_comm = _CFG.get("threshold_community", 0.60)
    threshold_hh = _CFG.get("threshold_hh", 0.85)

    # Group by ward
    by_ward = defaultdict(list)
    for idx, r in enumerate(records):
        by_ward[r["ward_clean"]].append((idx, r))

    # Initialise all records
    for r in records:
        r["dedup_score"] = 0.0
        r["dedup_reasons"] = ""
        r["is_duplicate"] = False

    pairs = []
    for ward, group in by_ward.items():
        if len(group) < 2:
            continue

        # Separate community and HH records for efficient comparison
        comm_recs = [(idx, r) for idx, r in group if not _is_hh(r)]
        hh_recs = [(idx, r) for idx, r in group if _is_hh(r)]

        # Community–Community comparisons (threshold_comm)
        for i in range(len(comm_recs)):
            for j in range(i + 1, len(comm_recs)):
                idx_a, ra = comm_recs[i]
                idx_b, rb = comm_recs[j]
                score, reasons = _score_pair(ra, rb)
                if score >= threshold_comm:
                    rb["is_duplicate"] = True
                    rb["dedup_score"] = score
                    rb["dedup_reasons"] = "; ".join(reasons)
                    flag_str = f"LIKELY_DUPLICATE(score={score:.2f})"
                    existing = rb.get("flags", "")
                    rb["flags"] = "; ".join(
                        f for f in [existing, flag_str] if f)
                    pairs.append((idx_a, idx_b, score, reasons))

        # Household–Household comparisons (threshold_hh)
        for i in range(len(hh_recs)):
            for j in range(i + 1, len(hh_recs)):
                idx_a, ra = hh_recs[i]
                idx_b, rb = hh_recs[j]
                score, reasons = _score_pair(ra, rb)
                if score >= threshold_hh:
                    rb["is_duplicate"] = True
                    rb["dedup_score"] = score
                    rb["dedup_reasons"] = "; ".join(reasons)
                    flag_str = f"LIKELY_DUPLICATE(score={score:.2f})"
                    existing = rb.get("flags", "")
                    rb["flags"] = "; ".join(
                        f for f in [existing, flag_str] if f)
                    pairs.append((idx_a, idx_b, score, reasons))

        # Community–HH: never duplicates (different form types)

    return pairs
