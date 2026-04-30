"""Satellite damage data loader and municipality-level aggregation.

Loads processed Copernicus EMS builtup damage CSV and WFP/Vantor AI-based
damage analysis, performs spatial joins to ADM2 municipality boundaries,
and aggregates damage counts per municipality for triangulation with IDA
self-reported data.  Also loads environmental damage layers (landslides,
tree-cover loss, transport damage) from Copernicus EMS.
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from .core import BASE

SAT_DIR = BASE / "data" / "events" / "sinlaku-fsm" / "sat-imagery" / "processed"
WFP_DIR = (BASE / "data" / "events" / "sinlaku-fsm" / "sat-imagery"
           / "WFP-download-20260427T071221Z-3-001")
ADM2_SHP = BASE / "data" / "boundaries" / "fsm" / "adm2" / "fsm_admbnda_adm2.shp"
SUMMARY_JSON = SAT_DIR / "copernicus_summary.json"
BUILTUP_CSV = SAT_DIR / "copernicus_builtup_damage.csv"
WFP_CSV = (WFP_DIR / "images-examples-labeling_images-sinkalu_typhoon"
           "_zeroshot_output.csv")
OBS_AREAS_CSV = SAT_DIR / "copernicus_observed_areas.csv"
TRANSPORT_CSV = SAT_DIR / "copernicus_transport_damage.csv"

# Damage grade ordering — severity aligned
DAMAGE_GRADES = ["Destroyed", "Damaged", "Possibly damaged"]

# WFP damage score thresholds (Vantor 30cm AI zero-shot)
WFP_SCORE_HIGH = 0.70    # high confidence damage
WFP_SCORE_MEDIUM = 0.50  # moderate confidence


def load_builtup_csv():
    """Load processed Copernicus builtup damage points from CSV.

    Returns list of dicts with keys: latitude, longitude, damage_grade,
    object_category, ADM1_PCODE, ADM1NAME, etc.
    """
    if not BUILTUP_CSV.exists():
        return []
    with open(BUILTUP_CSV, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_summary():
    """Load copernicus_summary.json.  Returns dict or empty dict."""
    if not SUMMARY_JSON.exists():
        return {}
    with open(SUMMARY_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def spatial_join_adm2(rows):
    """Assign each builtup point to a municipality via point-in-polygon.

    Uses geopandas/shapely if available; falls back to nearest-centroid
    if geopandas is not installed.

    Returns rows with added 'ADM2_PCODE' and 'ADM2_NAME' keys.
    Unmatched coastal points get ADM2_PCODE='' and ADM2_NAME='_unmatched_'.
    """
    try:
        import geopandas as gpd
        from shapely.geometry import Point
    except ImportError:
        # Graceful fallback: no spatial join possible
        for r in rows:
            r["ADM2_PCODE"] = ""
            r["ADM2_NAME"] = "_unmatched_"
        return rows

    if not ADM2_SHP.exists() or not rows:
        for r in rows:
            r["ADM2_PCODE"] = ""
            r["ADM2_NAME"] = "_unmatched_"
        return rows

    adm2 = gpd.read_file(str(ADM2_SHP)).to_crs("EPSG:4326")
    target = adm2[adm2["ADM1NAME"].str.contains("Chuuk|Yap", na=False, regex=True)]

    for r in rows:
        try:
            pt = Point(float(r["longitude"]), float(r["latitude"]))
            hits = target[target.geometry.contains(pt)]
            if len(hits) > 0:
                r["ADM2_PCODE"] = hits.iloc[0]["ADM2_PCODE"]
                r["ADM2_NAME"] = hits.iloc[0]["ADM2_NAME"]
            else:
                r["ADM2_PCODE"] = ""
                r["ADM2_NAME"] = "_unmatched_"
        except (ValueError, KeyError):
            r["ADM2_PCODE"] = ""
            r["ADM2_NAME"] = "_unmatched_"

    return rows


def aggregate_by_municipality(rows):
    """Aggregate satellite damage by municipality.

    Returns dict: {municipality_name: {pcode, destroyed, damaged,
    possibly_damaged, total, residential, non_residential, unclassified}}.
    """
    agg = defaultdict(lambda: {
        "pcode": "", "destroyed": 0, "damaged": 0,
        "possibly_damaged": 0, "total": 0,
        "residential": 0, "non_residential": 0, "unclassified": 0,
    })
    for r in rows:
        m = r.get("ADM2_NAME", "_unmatched_")
        if m == "_unmatched_":
            continue
        a = agg[m]
        if not a["pcode"]:
            a["pcode"] = r.get("ADM2_PCODE", "")
        grade = r.get("damage_grade", "")
        if grade == "Destroyed":
            a["destroyed"] += 1
        elif grade == "Damaged":
            a["damaged"] += 1
        elif grade == "Possibly damaged":
            a["possibly_damaged"] += 1
        a["total"] += 1
        cat = r.get("object_category", "")
        if cat == "Residential":
            a["residential"] += 1
        elif cat == "Non residential":
            a["non_residential"] += 1
        else:
            a["unclassified"] += 1
    return dict(agg)


def build_comparison(ida_muni_agg, sat_agg, sev_results=None):
    """Build IDA vs satellite comparison table.

    Returns list of dicts, one per municipality that appears in either dataset.
    Includes IDA housing breakdown (ok/minor/major/destroyed) and geographic
    context (region, sub-group, main/outer) alongside satellite damage grades.
    """
    all_munis = set(ida_muni_agg.keys()) | set(sat_agg.keys())
    rows = []
    for m in sorted(all_munis):
        ida = ida_muni_agg.get(m, {})
        sat = sat_agg.get(m, {})
        ida_dst = ida.get("h_dst", 0)
        sat_dst = sat.get("destroyed", 0)

        # Divergence flag: if IDA and satellite both have data but differ > 3x
        div_flag = ""
        if ida_dst > 0 and sat_dst > 0:
            ratio = max(ida_dst, sat_dst) / min(ida_dst, sat_dst)
            if ratio > 3:
                div_flag = f"DIVERGENT({ratio:.1f}x)"

        conf = ""
        if sev_results and m in sev_results:
            conf = sev_results[m]["confidence"]

        rows.append({
            "municipality": m,
            "pcode": ida.get("pcode", "") or sat.get("pcode", ""),
            "region": ida.get("region", ""),
            "sub_group": ida.get("sub_group", ""),
            "main_outer": ida.get("main_outer", ""),
            "ida_records": ida.get("n", 0),
            "ida_pop": ida.get("pop", 0),
            "ida_h_ok": ida.get("h_ok", 0),
            "ida_h_minor": ida.get("h_min", 0),
            "ida_h_major": ida.get("h_maj", 0),
            "ida_destroyed": ida_dst,
            "sat_total": sat.get("total", 0),
            "sat_destroyed": sat_dst,
            "sat_damaged": sat.get("damaged", 0),
            "sat_possibly_damaged": sat.get("possibly_damaged", 0),
            "divergence_flag": div_flag,
            "confidence": conf,
        })
    return rows


# ── WFP / Vantor data ──

def load_wfp_csv():
    """Load WFP/Vantor AI damage assessment CSV.

    Returns list of dicts with keys: latitude, longitude, damage_score,
    cloud_score, damage (bool str), is_cloudy, building_id, plus_code.
    """
    if not WFP_CSV.exists():
        return []
    with open(WFP_CSV, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def classify_wfp_damage(score):
    """Map continuous WFP damage score to a categorical grade."""
    s = float(score)
    if s >= WFP_SCORE_HIGH:
        return "Likely Damaged"
    if s >= WFP_SCORE_MEDIUM:
        return "Possibly Damaged"
    return "Likely Undamaged"


def spatial_join_wfp_adm2(rows):
    """Assign each WFP point to a municipality via vectorized spatial join."""
    try:
        import geopandas as gpd
        from shapely.geometry import Point
    except ImportError:
        for r in rows:
            r["ADM2_PCODE"] = ""
            r["ADM2_NAME"] = "_unmatched_"
        return rows

    if not ADM2_SHP.exists() or not rows:
        for r in rows:
            r["ADM2_PCODE"] = ""
            r["ADM2_NAME"] = "_unmatched_"
        return rows

    adm2 = gpd.read_file(str(ADM2_SHP)).to_crs("EPSG:4326")
    target = adm2[adm2["ADM1NAME"].str.contains("Chuuk|Yap", na=False, regex=True)]

    # Build GeoDataFrame from points for vectorized sjoin
    geometry = [Point(float(r["longitude"]), float(r["latitude"]))
                for r in rows]
    pts_gdf = gpd.GeoDataFrame(
        {"idx": range(len(rows))}, geometry=geometry, crs="EPSG:4326")

    joined = gpd.sjoin(pts_gdf, target, how="left", predicate="within")

    # Map results back to rows
    matched = {}
    for _, jr in joined.iterrows():
        i = jr["idx"]
        if i not in matched and not (jr.get("ADM2_PCODE") != jr.get("ADM2_PCODE")):
            matched[i] = (
                jr.get("ADM2_PCODE", "") if str(jr.get("ADM2_PCODE", "")) != "nan" else "",
                jr.get("ADM2_NAME", "") if str(jr.get("ADM2_NAME", "")) != "nan" else "",
            )

    for i, r in enumerate(rows):
        if i in matched:
            r["ADM2_PCODE"] = matched[i][0] or ""
            r["ADM2_NAME"] = matched[i][1] or ""
        else:
            r["ADM2_PCODE"] = ""
            r["ADM2_NAME"] = "_unmatched_"
        if not r["ADM2_NAME"] or r["ADM2_NAME"] == "nan":
            r["ADM2_NAME"] = "_unmatched_"

    return rows


def aggregate_wfp_by_municipality(rows):
    """Aggregate WFP damage by municipality.

    Returns dict: {municipality_name: {pcode, total, likely_damaged,
    possibly_damaged, likely_undamaged, cloudy, avg_damage_score}}.
    """
    agg = defaultdict(lambda: {
        "pcode": "", "total": 0, "likely_damaged": 0,
        "possibly_damaged": 0, "likely_undamaged": 0,
        "cloudy": 0, "score_sum": 0.0,
    })
    for r in rows:
        m = r.get("ADM2_NAME", "_unmatched_")
        if m == "_unmatched_":
            continue
        a = agg[m]
        if not a["pcode"]:
            a["pcode"] = r.get("ADM2_PCODE", "")
        a["total"] += 1
        grade = classify_wfp_damage(r["damage_score"])
        if grade == "Likely Damaged":
            a["likely_damaged"] += 1
        elif grade == "Possibly Damaged":
            a["possibly_damaged"] += 1
        else:
            a["likely_undamaged"] += 1
        if r.get("is_cloudy", "0") != "0":
            a["cloudy"] += 1
        a["score_sum"] += float(r["damage_score"])

    result = {}
    for m, a in agg.items():
        result[m] = {
            "pcode": a["pcode"],
            "total": a["total"],
            "likely_damaged": a["likely_damaged"],
            "possibly_damaged": a["possibly_damaged"],
            "likely_undamaged": a["likely_undamaged"],
            "cloudy": a["cloudy"],
            "avg_damage_score": round(a["score_sum"] / a["total"], 3)
            if a["total"] else 0,
        }
    return result


def build_tri_comparison(ida_muni_agg, cop_agg, wfp_agg, sev_results=None):
    """Build three-way IDA vs Copernicus vs WFP comparison table."""
    all_munis = (set(ida_muni_agg.keys())
                 | set(cop_agg.keys())
                 | set(wfp_agg.keys()))
    rows = []
    for m in sorted(all_munis):
        ida = ida_muni_agg.get(m, {})
        cop = cop_agg.get(m, {})
        wfp = wfp_agg.get(m, {})

        conf = ""
        if sev_results and m in sev_results:
            conf = sev_results[m]["confidence"]

        rows.append({
            "municipality": m,
            "pcode": (ida.get("pcode", "")
                      or cop.get("pcode", "")
                      or wfp.get("pcode", "")),
            "region": ida.get("region", ""),
            "sub_group": ida.get("sub_group", ""),
            "main_outer": ida.get("main_outer", ""),
            "ida_records": ida.get("n", 0),
            "ida_pop": ida.get("pop", 0),
            "ida_h_ok": ida.get("h_ok", 0),
            "ida_h_minor": ida.get("h_min", 0),
            "ida_h_major": ida.get("h_maj", 0),
            "ida_destroyed": ida.get("h_dst", 0),
            "cop_total": cop.get("total", 0),
            "cop_destroyed": cop.get("destroyed", 0),
            "cop_damaged": cop.get("damaged", 0),
            "cop_possibly": cop.get("possibly_damaged", 0),
            "wfp_total": wfp.get("total", 0),
            "wfp_likely_damaged": wfp.get("likely_damaged", 0),
            "wfp_possibly_damaged": wfp.get("possibly_damaged", 0),
            "wfp_undamaged": wfp.get("likely_undamaged", 0),
            "wfp_avg_score": wfp.get("avg_damage_score", 0),
            "confidence": conf,
        })
    return rows


# ── Environmental / non-building damage layers ──

def load_observed_areas():
    """Load Copernicus observed-area polygons (landslides + tree cover loss)."""
    result = {
        "landslides": [], "tree_cover_loss": [],
        "landslide_count": 0, "landslide_area_ha": 0.0,
        "tree_loss_count": 0, "tree_loss_area_ha": 0.0,
    }
    if not OBS_AREAS_CSV.exists():
        return result
    with open(OBS_AREAS_CSV, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            area = float(r.get("area_hectares", 0))
            if r.get("observation_type") == "Landslide":
                result["landslides"].append(r)
                result["landslide_count"] += 1
                result["landslide_area_ha"] += area
            else:
                result["tree_cover_loss"].append(r)
                result["tree_loss_count"] += 1
                result["tree_loss_area_ha"] += area
    result["landslide_area_ha"] = round(result["landslide_area_ha"], 2)
    result["tree_loss_area_ha"] = round(result["tree_loss_area_ha"], 2)
    return result


def load_transport_damage():
    """Load Copernicus transport damage lines."""
    result = {"count": 0, "total_length_m": 0.0, "rows": []}
    if not TRANSPORT_CSV.exists():
        return result
    with open(TRANSPORT_CSV, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            result["rows"].append(r)
            result["count"] += 1
            result["total_length_m"] += float(r.get("length_m", 0))
    result["total_length_m"] = round(result["total_length_m"], 1)
    return result
