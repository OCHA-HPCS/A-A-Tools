"""Multi-signal duplicate detection for IDA records.

Phase 4 enhanced model — scores pairs within same municipality on:
- GPS proximity (configurable close/far thresholds)
- Same assessment date
- Village name similarity (token overlap)
- Numeric field match (key fields identical)
- Reporter identity (same reporter → higher duplicate signal)

Additional capabilities:
- Temporal clustering: flag 3+ records in same municipality within 24h
- Cross-municipality GPS: flag records in different municipalities < 50m apart
- GPS validity (Chuuk bounding box check)
- All weights and thresholds configurable via config/ida_severity_policy.json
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
        "gps": 0.30, "date": 0.10, "village": 0.15,
        "numeric": 0.25, "reporter": 0.20,
    },
    "threshold": 0.60,
    "gps_close_m": 100,
    "gps_far_m": 500,
    "numeric_high": 0.80,
    "numeric_partial": 0.50,
    "temporal_window_hours": 24,
    "temporal_cluster_min": 3,
    "cross_muni_gps_m": 50,
    "chuuk_bbox": {
        "lat_min": 4.5, "lat_max": 10.0,
        "lon_min": 136.0, "lon_max": 155.0,
    },
}


def _load_dedup_policy():
    """Load dedup config from policy JSON or return defaults."""
    try:
        with open(_POLICY_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cfg = raw.get("dedup", _DEFAULT_DEDUP)
        # Merge with defaults for any missing keys
        merged = {**_DEFAULT_DEDUP, **cfg}
        merged["weights"] = {**_DEFAULT_DEDUP["weights"],
                             **cfg.get("weights", {})}
        merged["chuuk_bbox"] = {**_DEFAULT_DEDUP["chuuk_bbox"],
                                **cfg.get("chuuk_bbox", {})}
        return merged
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return _DEFAULT_DEDUP


_CFG = _load_dedup_policy()

# Key numeric fields for fingerprint comparison
_NUM_FIELDS = ("pop", "hh", "h_ok", "h_minor", "h_major", "h_destroyed",
               "dead", "injured", "missing", "disp_pop")


def _parse_gps(r):
    """Return (lat, lon) floats or (None, None)."""
    try:
        lat = float(r.get("lat", "").strip())
        lon = float(r.get("lon", "").strip())
        return lat, lon
    except (ValueError, TypeError, AttributeError):
        return None, None


def _gps_valid(lat, lon):
    """True if coordinates fall inside the configured bounding box."""
    bb = _CFG["chuuk_bbox"]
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
    return set(name.strip().lower().replace("-", " ").split())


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
            continue  # both missing → skip, don't count as match
        compared += 1
        if v1 == v2:
            matches += 1
    return matches / compared if compared else 0.0


def _reporter_match(r1, r2):
    """Return True if both records have the same non-empty reporter."""
    rep1 = (r1.get("reporter") or "").strip().lower()
    rep2 = (r2.get("reporter") or "").strip().lower()
    return bool(rep1) and rep1 == rep2


def _score_pair(r1, r2):
    """Compute composite duplicate-likelihood score for a record pair.

    Returns (score, reasons) where score is 0.0–1.0.
    Uses configurable weights from policy.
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
    d1, d2 = r1.get("date_parsed", ""), r2.get("date_parsed", "")
    if d1 and d2 and d1 == d2:
        score += w["date"]
        reasons.append("same_date")

    # Village name signal
    v1 = r1.get("village", "")
    v2 = r2.get("village", "")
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

    # Reporter signal
    if _reporter_match(r1, r2):
        score += w["reporter"]
        reasons.append("same_reporter")

    return score, reasons


def _load_adm2_centroids_for_validation():
    """Load COD-AB ADM2 centroids keyed by municipality name (lowercase)."""
    import csv
    path = Path(__file__).resolve().parent.parent.parent / (
        "data/boundaries/fsm/fsm_adm2_centroids.csv")
    out = {}
    if not path.exists():
        return out
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["adm2_name"].strip().lower()] = (
                float(row["centroid_lat"]), float(row["centroid_lon"])
            )
    return out


# Weno coordinates (most common false-GPS source)
_WENO_LAT, _WENO_LON = 7.445, 151.850
_WENO_THRESHOLD_KM = 8.0  # if GPS is within 8km of Weno (covers Chuuk lagoon)
_MUNI_FAR_FROM_WENO_KM = 30.0  # municipality must be >30km from Weno to trigger
_MUNI_THRESHOLD_KM = 50.0  # max acceptable distance from COD-AB centroid


def _haversine_km(lat1, lon1, lat2, lon2):
    """Haversine distance in kilometres."""
    return _haversine_m(lat1, lon1, lat2, lon2) / 1000.0


def flag_gps_issues(records):
    """Flag records with invalid GPS coordinates.

    Flags applied:
    - GPS_MISSING: no GPS captured
    - GPS_BOGUS: outside FSM/Chuuk bounding box
    - GPS_WENO_DEFAULT: GPS near Weno but municipality is elsewhere
    - GPS_FAR_FROM_MUNI: GPS >50km from COD-AB centroid of assigned municipality

    Also sets r["gps_valid"] = True/False for downstream use.
    Mutates records in place, appending to existing flags.
    """
    cod_centroids = _load_adm2_centroids_for_validation()

    for r in records:
        if r.get("category") != "Sinlaku":
            continue
        lat, lon = _parse_gps(r)
        extra = []

        if lat is None or lon is None:
            extra.append("GPS_MISSING")
            r["gps_valid"] = False
        elif not _gps_valid(lat, lon):
            extra.append(f"GPS_BOGUS({lat:.2f},{lon:.2f})")
            r["gps_valid"] = False
        else:
            # GPS is within bbox — check against COD-AB centroid
            muni = (r.get("official") or r.get("municipality", "")).strip().lower()
            cod = cod_centroids.get(muni)
            r["gps_valid"] = True

            if cod:
                dist_to_muni = _haversine_km(lat, lon, cod[0], cod[1])
                dist_to_weno = _haversine_km(lat, lon, _WENO_LAT, _WENO_LON)
                muni_to_weno = _haversine_km(cod[0], cod[1], _WENO_LAT, _WENO_LON)

                # Weno default: GPS near Weno, municipality is far from Weno
                if (muni != "weno"
                        and dist_to_weno < _WENO_THRESHOLD_KM
                        and muni_to_weno > _MUNI_FAR_FROM_WENO_KM):
                    extra.append(f"GPS_WENO_DEFAULT(d={dist_to_muni:.0f}km)")
                    r["gps_valid"] = False
                elif dist_to_muni > _MUNI_THRESHOLD_KM:
                    extra.append(
                        f"GPS_FAR_FROM_MUNI({dist_to_muni:.0f}km)")
                    r["gps_valid"] = False

        if extra:
            existing = r.get("flags", "")
            new_flags = "; ".join(f for f in [existing] + extra if f)
            r["flags"] = new_flags


def detect_temporal_clusters(records):
    """Flag records in temporal clusters (3+ same-municipality within window).

    Returns list of (municipality, date, count) clusters found.
    Appends TEMPORAL_CLUSTER flag to affected records.
    """
    sinlaku = [r for r in records if r.get("category") == "Sinlaku"]
    by_muni = defaultdict(list)
    for r in sinlaku:
        m = (r.get("official") or r["municipality"]).strip().lower()
        by_muni[m].append(r)

    window_h = _CFG["temporal_window_hours"]
    min_cluster = _CFG["temporal_cluster_min"]
    clusters = []

    for m, group in by_muni.items():
        if len(group) < min_cluster:
            continue
        # Parse dates and sort
        dated = []
        for r in group:
            dp = r.get("date_parsed", "")
            if dp:
                try:
                    dt = datetime.strptime(dp, "%Y-%m-%d")
                    dated.append((dt, r))
                except ValueError:
                    pass
        dated.sort(key=lambda x: x[0])

        # Sliding window: find clusters of min_cluster within window_h
        for i in range(len(dated)):
            cluster_recs = [dated[i]]
            for j in range(i + 1, len(dated)):
                diff_hours = (dated[j][0] - dated[i][0]).total_seconds() / 3600
                if diff_hours <= window_h:
                    cluster_recs.append(dated[j])
                else:
                    break
            if len(cluster_recs) >= min_cluster:
                clusters.append((m, str(dated[i][0].date()),
                                 len(cluster_recs)))
                for _, r in cluster_recs:
                    if "TEMPORAL_CLUSTER" not in r.get("flags", ""):
                        existing = r.get("flags", "")
                        flag = f"TEMPORAL_CLUSTER({len(cluster_recs)}in{window_h}h)"
                        r["flags"] = "; ".join(f for f in [existing, flag] if f)
                break  # only flag largest cluster per municipality

    return clusters


def detect_cross_municipality_gps(records):
    """Flag records in different municipalities with GPS < cross_muni_gps_m apart.

    Returns list of (idx_a, idx_b, muni_a, muni_b, distance_m) pairs.
    Appends CROSS_MUNI_GPS flag to affected records.
    """
    threshold_m = _CFG["cross_muni_gps_m"]
    sinlaku = [(i, r) for i, r in enumerate(records)
               if r.get("category") == "Sinlaku"]

    # Build GPS index for valid points
    gps_records = []
    for idx, r in sinlaku:
        lat, lon = _parse_gps(r)
        if lat is not None and _gps_valid(lat, lon):
            m = (r.get("official") or r["municipality"]).strip().lower()
            gps_records.append((idx, r, m, lat, lon))

    pairs = []
    for i in range(len(gps_records)):
        for j in range(i + 1, len(gps_records)):
            idx_a, ra, ma, lat_a, lon_a = gps_records[i]
            idx_b, rb, mb, lat_b, lon_b = gps_records[j]
            if ma == mb:
                continue  # same municipality, handled by detect_duplicates
            dist = _haversine_m(lat_a, lon_a, lat_b, lon_b)
            if dist < threshold_m:
                pairs.append((idx_a, idx_b, ma, mb, dist))
                for r in (ra, rb):
                    if "CROSS_MUNI_GPS" not in r.get("flags", ""):
                        existing = r.get("flags", "")
                        flag = f"CROSS_MUNI_GPS({dist:.0f}m)"
                        r["flags"] = "; ".join(
                            f for f in [existing, flag] if f)
    return pairs


def detect_duplicates(records):
    """Run pairwise multi-signal duplicate scoring within each municipality.

    Mutates records in place:
    - Adds 'dedup_score' (float) and 'dedup_reasons' (str) to each record
    - Adds 'is_duplicate' (bool): True for records that should be excluded
      from aggregation
    - Appends LIKELY_DUPLICATE to flags for flagged records

    Returns list of (record_idx_kept, record_idx_dropped, score, reasons).
    """
    threshold = _CFG["threshold"]
    sinlaku = [(i, r) for i, r in enumerate(records)
               if r.get("category") == "Sinlaku"]

    # Group by municipality
    by_muni = {}
    for idx, r in sinlaku:
        m = (r.get("official") or r["municipality"]).strip().lower()
        by_muni.setdefault(m, []).append((idx, r))

    # Initialise all records
    for _, r in sinlaku:
        r["dedup_score"] = 0.0
        r["dedup_reasons"] = ""
        r["is_duplicate"] = False

    pairs = []
    for m, group in by_muni.items():
        if len(group) < 2:
            continue
        # Compare all pairs; flag the later record as duplicate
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
