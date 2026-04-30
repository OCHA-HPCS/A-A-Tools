"""Multi-signal duplicate detection for TC Maila IDA records.

Adapted from the Sinlaku/Chuuk dedup module to Solomon Islands context.
Scores record pairs within the same ward on:
- GPS proximity (configurable close/far thresholds)
- Same assessment date
- Village name similarity (token overlap)
- Numeric field match (key fields identical)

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
    "threshold": 0.60,
    "gps_close_m": 100,
    "gps_far_m": 500,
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


def _numeric_match_ratio(r1, r2):
    """Fraction of key numeric fields where both records have the same value."""
    matches = 0
    compared = 0
    for f in _NUM_FIELDS:
        v1, v2 = si(r1.get(f)), si(r2.get(f))
        if v1 is None and v2 is None:
            continue
        compared += 1
        if v1 == v2:
            matches += 1
    return matches / compared if compared else 0.0


def _score_pair(r1, r2):
    """Compute composite duplicate-likelihood score for a record pair.

    Returns (score, reasons) where score is 0.0–1.0.
    """
    w = _CFG["weights"]
    score = 0.0
    reasons = []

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

    # Village name signal
    v1 = r1.get("village_clean", "")
    v2 = r2.get("village_clean", "")
    vsim = _village_similarity(v1, v2)
    if vsim > 0:
        score += w["village"] * vsim
        reasons.append(f"village_sim={vsim:.0%}")

    # Numeric field match signal
    nmr = _numeric_match_ratio(r1, r2)
    if nmr >= _CFG["numeric_high"]:
        score += w["numeric"]
        reasons.append(f"numeric={nmr:.0%}")
    elif nmr >= _CFG["numeric_partial"]:
        score += w["numeric"] * 0.4
        reasons.append(f"numeric={nmr:.0%}")

    return score, reasons


def detect_duplicates(records):
    """Run pairwise multi-signal duplicate scoring within each ward.

    Mutates records in place:
    - Adds 'dedup_score' (float) and 'dedup_reasons' (str) to each record
    - Adds 'is_duplicate' (bool): True for records that should be excluded
    - Appends LIKELY_DUPLICATE to flags for flagged records

    Returns list of (record_idx_kept, record_idx_dropped, score, reasons).
    """
    threshold = _CFG["threshold"]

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
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                idx_a, ra = group[i]
                idx_b, rb = group[j]
                score, reasons = _score_pair(ra, rb)
                if score >= threshold:
                    # Keep earlier record (by index), flag later
                    rb["is_duplicate"] = True
                    rb["dedup_score"] = score
                    rb["dedup_reasons"] = "; ".join(reasons)
                    flag_str = f"LIKELY_DUPLICATE(score={score:.2f})"
                    existing = rb.get("flags", "")
                    rb["flags"] = "; ".join(
                        f for f in [existing, flag_str] if f)
                    pairs.append((idx_a, idx_b, score, reasons))

    return pairs
