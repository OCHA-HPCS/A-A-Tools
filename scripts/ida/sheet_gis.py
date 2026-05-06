"""GIS Export — standalone PowerBI-ready Excel file with full admin hierarchy.

Produces a separate .xlsx alongside the main IDA_Analysis workbook:
  data/events/{slug}/needs-assessment/IDA_GIS_Export.xlsx

Design:
  - Single sheet named 'GIS_Export' with an Excel Table
  - Full admin hierarchy: ADM0, ADM1, ADM2 P-codes on every row
  - One row per ADM2 municipality (ALL municipalities, not just those with IDA)
  - Centroid lat/lon for each ADM2 from IDA GPS records (or ADM1 fallback)
  - Deduplicated IDA aggregates joined where available
  - Severity phase and pillar scores
  - All numeric columns typed as numbers (not strings)

Designed for direct consumption by PowerBI / ArcGIS / QGIS without
any manual cleaning or column renaming.
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from .core import (
    BASE, D_FONT, THIN, si, GIS_OUT_PATH, DOWNLOAD_TS,
    hdr_row, auto_w, add_table, _NOW_CEST,
)

BOUNDARIES = BASE / "data" / "boundaries" / "fsm"

# Standardised headers — snake_case, no special chars, PowerBI-friendly
HEADERS = [
    "adm0_pcode",
    "adm0_name",
    "adm1_pcode",
    "adm1_name",
    "adm2_pcode",
    "adm2_name",
    "region",
    "sub_group",
    "main_outer",
    "population_census",
    "population_2024_est",
    "records",
    "population_assessed",
    "households",
    "dead",
    "injured",
    "missing",
    "houses_ok",
    "houses_minor_damage",
    "houses_major_damage",
    "houses_destroyed",
    "houses_total",
    "pct_houses_damaged",
    "tiered_pct_houses_damaged",
    "tiered_denominator",
    "tiered_denominator_source",
    "tiered_ida_osm_ratio",
    "displaced_pop",
    "pct_displaced",
    "water_unsafe_records",
    "pct_water_unsafe",
    "health_no_access_records",
    "medicines_unavailable_records",
    "food_worst_duration",
    "severity_phase_ida",
    "ida_confidence",
    "pillar_housing",
    "pillar_displacement",
    "pillar_wash",
    "pillar_food_security",
    "pillar_health",
    "pillar_mortality",
    "ida_weighted_score",
    "centroid_lat",
    "centroid_lon",
    "centroid_lat_original",
    "centroid_lon_original",
    "centroid_source",
    "cop_sat_total",
    "cop_sat_destroyed",
    "cop_sat_damaged",
    "cop_sat_possibly_damaged",
    "wfp_sat_total",
    "wfp_sat_likely_damaged",
    "wfp_sat_possibly_damaged",
    "wfp_sat_undamaged",
    "wfp_sat_avg_score",
    # Q1 Access
    "access_road_pct",
    "access_boat_pct",
    "access_air_pct",
    "access_foot_only_pct",
    # Q2 Communications
    "comm_radio_pct",
    "comm_phone_pct",
    "comm_internet_pct",
    "comm_satellite_pct",
    # Q3 Demographics detail
    "female_child_0_5",
    "female_adolescent_6_17",
    "female_adult_18_54",
    "female_elderly_55plus",
    "male_child_0_5",
    "male_adolescent_6_17",
    "male_adult_18_54",
    "male_elderly_55plus",
    "pregnant_breastfeeding",
    "pwd_blind_deaf",
    "pwd_immobile",
    "pwd_other",
    "pwd_total",
    "wellbeing_concern_yes_pct",
    # Q3.6 Displaced disaggregation
    "disp_female_child",
    "disp_female_adolescent",
    "disp_female_adult",
    "disp_female_elderly",
    "disp_male_child",
    "disp_male_adolescent",
    "disp_male_adult",
    "disp_male_elderly",
    # Q3.7 Displaced settlement
    "disp_relatives_friends",
    "disp_church",
    "disp_shelter_school",
    "disp_left_village",
    "disp_other_shelter",
    # Q4 WASH detail
    "water_src_shallow_well",
    "water_src_deep_well",
    "water_src_river",
    "water_src_piped",
    "water_src_tank",
    "water_sources_total_damaged",
    "water_drink_enough_pct",
    "water_cook_enough_pct",
    "water_treatment_boiling_pct",
    "water_treatment_none_pct",
    "public_water_sources_damaged",
    # Q5 Infrastructure
    "infra_schools_damaged",
    "infra_govt_damaged",
    "infra_health_damaged",
    "infra_power_damaged",
    "infra_community_damaged",
    "infra_church_damaged",
    "infra_total_damaged",
    # Q6 Shelter
    "shelter_schools_count",
    "shelter_churches_count",
    "shelter_other_count",
    "shelter_total_count",
    # Q8 Education
    "school_access_yes_pct",
    "school_access_no_pct",
    "edu_safe_resume_no_pct",
    # Q10 Environment
    "env_aquaculture_damage_pct",
    "env_forest_damage_pct",
    # Q11 Security
    "security_major_or_not_secure_pct",
    "pwd_access_no_pct",
    # Q12 Coping
    "coping_weak_pct",
    # Pipeline metadata
    "data_downloaded",
    "analysis_date",
    # Affected population (Central scenario)
    "affected_pop_central",
    "affected_pop_fraction",
]


def _mean(values):
    """Mean of non-None numeric values, or None."""
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 6)


def _pct(num, denom):
    """Percentage rounded to 1 dp, or None."""
    if not denom:
        return None
    return round(num / denom * 100, 1)


# FSM bounding box for GPS validation
_FSM_LAT_MIN, _FSM_LAT_MAX = 0.0, 15.0
_FSM_LON_MIN, _FSM_LON_MAX = 130.0, 170.0


def _in_fsm_bbox(lat, lon):
    """Return True if lat/lon falls within the FSM bounding box."""
    return (_FSM_LAT_MIN <= lat <= _FSM_LAT_MAX and
            _FSM_LON_MIN <= lon <= _FSM_LON_MAX)


def _load_adm2_centroids():
    """Load ADM2 polygon centroids from pre-computed CSV."""
    path = BOUNDARIES / "fsm_adm2_centroids.csv"
    if not path.exists():
        return {}
    out = {}
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["adm2_pcode"]] = {
                "lat": float(row["centroid_lat"]),
                "lon": float(row["centroid_lon"]),
            }
    return out


def _load_adm1_centroids():
    """Load ADM1 centroids from fsm_adm1.geojson."""
    path = BOUNDARIES / "fsm_adm1.geojson"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        gj = json.load(f)
    out = {}
    for feat in gj["features"]:
        props = feat["properties"]
        geom = feat["geometry"]
        coords = geom["coordinates"]
        if geom["type"] == "MultiPolygon":
            pts = [p for poly in coords for ring in poly for p in ring]
        else:
            pts = [p for ring in coords for p in ring]
        if pts:
            out[props["shapeName"]] = {
                "lat": round(sum(p[1] for p in pts) / len(pts), 6),
                "lon": round(sum(p[0] for p in pts) / len(pts), 6),
                "iso": props.get("shapeISO", ""),
            }
    return out


def _load_population_csv():
    """Load fsm_population_adm2.csv into a dict keyed by adm2_Pcode."""
    path = BOUNDARIES / "fsm_population_adm2.csv"
    if not path.exists():
        return {}
    out = {}
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["adm2_Pcode"]] = {
                "adm2_name": row["adm2_Name"],
                "adm1_pcode": row["adm1_Pcode"],
                "adm1_name": row["adm1Name"],
                "main_outer": row["Main_Outer"],
                "region": row["Region"],
                "sub_region": row["Sub_Region"],
                "pop_census": si(row["T_TL"]),
            }
    return out


def _load_severity_csv():
    """Load severity CSV (Chuuk + Yap) into a dict keyed by adm2_pcode."""
    from .core import SEV_PATH
    out = {}
    if not SEV_PATH.exists():
        return out
    with open(SEV_PATH, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            out[row["adm2_pcode"]] = {
                "adm0_pcode": row["adm0_pcode"],
                "adm0_name": row["adm0_name"],
                "adm1_pcode": row["adm1_pcode"],
                "adm1_name": row["adm1_name"],
                "adm2_name": row["adm2_name"],
                "region": row["region"],
                "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
                "pop_census": si(row["population_2010"]),
                "pop_2024": si(row["population_2024_est"]),
                "severity_phase": si(row["severity_phase"]),
            }
    return out


def write(sinlaku, pcm, muni_agg, sev_results, out_path=None,
          cop_agg=None, wfp_agg=None, affected_pop_data=None):
    """Write a standalone GIS Export Excel file with full admin hierarchy.

    Every ADM2 municipality from the severity/population data is included,
    whether or not it has IDA records.  IDA data is joined where available.

    Parameters
    ----------
    sinlaku : list[dict]  – all Sinlaku-category records (pre-dedup)
    pcm : dict             – P-code lookup (municipality → info)
    muni_agg : dict        – per-municipality aggregated totals (deduplicated)
    sev_results : dict     – per-municipality severity derivation results
    out_path : Path, optional – override output path
    cop_agg : dict, optional – Copernicus per-municipality satellite aggregation
    wfp_agg : dict, optional – WFP per-municipality satellite aggregation
    affected_pop_data : list, optional – affected pop results from sheet_affected_pop

    Returns
    -------
    Path – the file that was written
    """
    if out_path is None:
        out_path = GIS_OUT_PATH

    # Load reference data
    sev_csv = _load_severity_csv()
    pop_csv = _load_population_csv()
    adm1_centroids = _load_adm1_centroids()
    adm2_centroids = _load_adm2_centroids()

    # Index affected pop data by pcode for quick lookup
    _aff_pop_by_pcode = {}
    if affected_pop_data:
        for ap in affected_pop_data:
            _aff_pop_by_pcode[ap["pcode"]] = ap

    # Collect GPS centroids AND section-level aggregates per municipality
    gps = defaultdict(lambda: {"lats": [], "lons": []})
    sec_agg = defaultdict(lambda: {
        "n": 0,
        # Q1 Access (count of Yes per mode)
        "access_road": 0, "access_boat": 0, "access_air": 0, "access_foot": 0,
        # Q2 Communications (count of Yes per channel)
        "comm_radio": 0, "comm_phone": 0, "comm_internet": 0, "comm_satellite": 0,
        # Q3 Demographics sums
        "f_child": 0, "f_adolescent": 0, "f_adult": 0, "f_elderly": 0,
        "m_child": 0, "m_adolescent": 0, "m_adult": 0, "m_elderly": 0,
        "pregnant_bf": 0, "pwd_blind_deaf": 0, "pwd_immobile": 0, "pwd_other": 0,
        "wellbeing_yes": 0,
        # Q3.6 Displaced disaggregation sums
        "disp_f_child": 0, "disp_f_adolescent": 0, "disp_f_adult": 0,
        "disp_f_elderly": 0, "disp_m_child": 0, "disp_m_adolescent": 0,
        "disp_m_adult": 0, "disp_m_elderly": 0,
        # Q3.7 Displaced settlement (count)
        "disp_relatives": 0, "disp_church": 0, "disp_shelter_school": 0,
        "disp_left": 0, "disp_other_shelter": 0,
        # Q4 WASH detail — source counts
        "ws_shallow": 0, "ws_deep": 0, "ws_river": 0, "ws_piped": 0,
        "ws_tank": 0,
        # Q4 WASH damage totals (sum of minor+major+destroyed per source)
        "water_src_damaged": 0,
        "water_drink_enough": 0, "water_cook_enough": 0,
        "wt_boiling": 0, "wt_no_treatment": 0,
        "public_water_damaged": 0,
        # Q5 Infrastructure (sum of minor+major+destroyed per type)
        "schools_dmg": 0, "govt_dmg": 0, "health_dmg": 0,
        "power_dmg": 0, "community_dmg": 0, "church_dmg": 0,
        # Q6 Shelter (sums)
        "shelter_schools_n": 0, "shelter_churches_n": 0, "shelter_other_n": 0,
        # Q8 Education
        "school_access_yes": 0, "school_access_no": 0, "edu_safe_no": 0,
        # Q10 Environment
        "env_aqua_yes": 0, "env_forest_yes": 0,
        # Q11 Security
        "security_major_or_not": 0, "pwd_access_no": 0,
        # Coping
        "coping_weak": 0,
    })

    _YES = {"yes", "1", "true"}

    def _is_yes(v):
        return str(v).strip().lower() in _YES if v else False

    for r in sinlaku:
        m = r.get("official") or r["municipality"]
        # GPS
        try:
            lat = float(r["lat"]) if r["lat"] else None
        except (ValueError, TypeError):
            lat = None
        try:
            lon = float(r["lon"]) if r["lon"] else None
        except (ValueError, TypeError):
            lon = None
        if lat is not None and lon is not None:
            gps[m]["lats"].append(lat)
            gps[m]["lons"].append(lon)
            # Only track GPS points validated by dedup (not Weno defaults, etc.)
            if r.get("gps_valid", True) and _in_fsm_bbox(lat, lon):
                if "valid_lats" not in gps[m]:
                    gps[m]["valid_lats"] = []
                    gps[m]["valid_lons"] = []
                gps[m]["valid_lats"].append(lat)
                gps[m]["valid_lons"].append(lon)

        # Only count non-duplicate records for section aggregates
        if r.get("_dup"):
            continue

        sa = sec_agg[m]
        sa["n"] += 1

        # Q1 Access
        if _is_yes(r.get("access_road")):   sa["access_road"] += 1
        if _is_yes(r.get("access_boat")):   sa["access_boat"] += 1
        if _is_yes(r.get("access_air")):    sa["access_air"] += 1
        if _is_yes(r.get("access_foot")):   sa["access_foot"] += 1

        # Q2 Communications
        if _is_yes(r.get("comm_radio")):    sa["comm_radio"] += 1
        if _is_yes(r.get("comm_phone")):    sa["comm_phone"] += 1
        if _is_yes(r.get("comm_internet")): sa["comm_internet"] += 1
        if _is_yes(r.get("comm_satellite")):sa["comm_satellite"] += 1

        # Q3 Demographics
        for k in ("f_child", "f_adolescent", "f_adult", "f_elderly",
                   "m_child", "m_adolescent", "m_adult", "m_elderly",
                   "pregnant_bf", "pwd_blind_deaf", "pwd_immobile", "pwd_other"):
            sa[k] += si(r.get(k)) or 0
        if _is_yes(r.get("wellbeing_concern")): sa["wellbeing_yes"] += 1

        # Q3.6 Displaced disaggregation
        for k in ("disp_f_child", "disp_f_adolescent", "disp_f_adult",
                   "disp_f_elderly", "disp_m_child", "disp_m_adolescent",
                   "disp_m_adult", "disp_m_elderly"):
            sa[k] += si(r.get(k)) or 0

        # Q3.7 Displaced settlement
        for k in ("disp_relatives", "disp_church", "disp_shelter_school",
                   "disp_left", "disp_other_shelter"):
            sa[k] += si(r.get(k)) or 0

        # Q4 WASH — source counts
        for k in ("ws_shallow", "ws_deep", "ws_river", "ws_piped", "ws_tank"):
            sa[k] += si(r.get(k)) or 0

        # Q4 WASH — damage totals across all source types
        for pfx in ("sw", "dw", "rw", "pw", "tk", "ow"):
            for suf in ("minor", "major", "destroyed"):
                sa["water_src_damaged"] += si(r.get(f"{pfx}_{suf}")) or 0
        sa["public_water_damaged"] += si(r.get("public_water_damaged")) or 0
        if _is_yes(r.get("water_drink_enough")): sa["water_drink_enough"] += 1
        if _is_yes(r.get("water_cook_enough")):  sa["water_cook_enough"] += 1
        if _is_yes(r.get("wt_boiling")):         sa["wt_boiling"] += 1
        if _is_yes(r.get("wt_no_treatment")):    sa["wt_no_treatment"] += 1

        # Q5 Infrastructure — count damaged (minor+major+destroyed)
        for label, pfx in [("schools_dmg", "school"), ("govt_dmg", "govt"),
                           ("health_dmg", "health"), ("power_dmg", "power"),
                           ("community_dmg", "community"), ("church_dmg", "church")]:
            for suf in ("minor", "major", "destroyed"):
                sa[label] += si(r.get(f"{pfx}_{suf}")) or 0

        # Q6 Shelter
        sa["shelter_schools_n"]  += si(r.get("shelter_schools_n")) or 0
        sa["shelter_churches_n"] += si(r.get("shelter_churches_n")) or 0
        sa["shelter_other_n"]    += si(r.get("shelter_other_n")) or 0

        # Q8 Education
        sa_val = str(r.get("school_access", "")).strip().lower()
        if sa_val in _YES: sa["school_access_yes"] += 1
        if sa_val in ("no", "0", "false"): sa["school_access_no"] += 1
        if str(r.get("edu_safe_resume", "")).strip().lower() in ("no", "0", "false"):
            sa["edu_safe_no"] += 1

        # Q10 Environment
        if _is_yes(r.get("env_aquaculture")): sa["env_aqua_yes"] += 1
        if _is_yes(r.get("env_forest")):      sa["env_forest_yes"] += 1

        # Q11 Security
        sec_v = str(r.get("security_concern", "")).strip().lower()
        if sec_v in ("major concern", "not secure", "major_concern", "not_secure"):
            sa["security_major_or_not"] += 1
        if str(r.get("pwd_access", "")).strip().lower() in ("no", "0", "false"):
            sa["pwd_access_no"] += 1

        # Coping
        coping_v = str(r.get("coping", "")).strip().lower()
        if coping_v in ("none", "no remaining", "exhausted", "no coping",
                         "no_remaining", "no_coping"):
            sa["coping_weak"] += 1

    # Build the master row set: severity CSV (Chuuk + IDA-covered Yap)
    # plus population CSV for other states (Pohnpei, Kosrae).
    # Exclude Yap P-codes from pop CSV that aren't in the severity CSV
    # so only IDA-assessed Yap municipalities appear.
    sev_states = {v.get("adm1_name", "") for v in sev_csv.values()}
    pop_filtered = {k for k, v in pop_csv.items()
                    if v.get("adm1_name", "") not in sev_states}
    all_pcodes = set(sev_csv.keys()) | pop_filtered

    wb = Workbook()
    ws = wb.active
    ws.title = "GIS_Export"
    ws.sheet_properties.tabColor = "00B050"
    hdr_row(ws, HEADERS)

    # Pipeline metadata timestamps — same value on every row for filtering
    from .sheet_metadata import _download_ts_label
    _download_ts = _download_ts_label()
    _analysis_ts = _NOW_CEST.strftime("%Y-%m-%d %H:%M")

    row_idx = 2
    for pcode in sorted(all_pcodes):
        sev = sev_csv.get(pcode, {})
        pop = pop_csv.get(pcode, {})

        adm2_name = sev.get("adm2_name") or pop.get("adm2_name", "")
        adm1_name = sev.get("adm1_name") or pop.get("adm1_name", "")
        adm1_pcode = sev.get("adm1_pcode") or pop.get("adm1_pcode", "")
        adm0_pcode = sev.get("adm0_pcode", "FSM")
        adm0_name = sev.get("adm0_name", "Federated States of Micronesia")
        region = sev.get("region") or pop.get("region", "")
        sub_group = sev.get("sub_group") or pop.get("sub_region", "")
        main_outer = sev.get("main_outer") or pop.get("main_outer", "")
        pop_census = sev.get("pop_census") or pop.get("pop_census")
        pop_2024 = sev.get("pop_2024")

        # Join IDA aggregates by municipality name
        muni_key = adm2_name
        a = muni_agg.get(muni_key, {})
        sr = sev_results.get(muni_key, {})
        pillars = sr.get("pillars", {})
        sev_agg = sr.get("agg", {})

        n_recs = sev_agg.get("n", a.get("n", 0)) or 0
        pop_assessed = a.get("pop", 0) or 0
        hh = a.get("hh", 0) or 0
        dead = a.get("dead", 0) or 0
        inj = a.get("inj", 0) or 0
        miss = sev_agg.get("miss", 0) or 0
        h_ok = a.get("h_ok", 0) or 0
        h_min = a.get("h_min", 0) or 0
        h_maj = a.get("h_maj", 0) or 0
        h_dst = a.get("h_dst", 0) or 0
        houses_total = h_ok + h_min + h_maj + h_dst
        disp = a.get("disp", 0) or 0
        water_no = sev_agg.get("water_no", 0) or 0
        health_no = sev_agg.get("health_no", 0) or 0
        med_unavail = sev_agg.get("med_unavail", 0) or 0
        food_worst = sev_agg.get("food_worst", "")

        # Coordinates — original (raw GPS average, kept for reference only)
        lat_orig = _mean(gps[muni_key]["lats"]) if muni_key in gps else None
        lon_orig = _mean(gps[muni_key]["lons"]) if muni_key in gps else None

        # Coordinates — prefer COD-AB polygon centroids over IDA GPS.
        # IDA GPS is unreliable: surveyors often submit from Weno or wrong
        # locations, contaminating municipality-level averages.
        lat, lon, centroid_source = None, None, None

        if pcode in adm2_centroids:
            lat = adm2_centroids[pcode]["lat"]
            lon = adm2_centroids[pcode]["lon"]
            centroid_source = "cod_ab_adm2"
        elif adm1_name in adm1_centroids:
            lat = adm1_centroids[adm1_name]["lat"]
            lon = adm1_centroids[adm1_name]["lon"]
            centroid_source = "cod_ab_adm1"
        else:
            # Last resort: validated IDA GPS (only if no COD-AB available)
            g = gps.get(muni_key, {})
            lat = _mean(g.get("valid_lats", [])) if g.get("valid_lats") else None
            lon = _mean(g.get("valid_lons", [])) if g.get("valid_lons") else None
            centroid_source = "gps" if lat is not None else None

        # Use empty string for zero-valued IDA fields (no data, not "0")
        def _or_blank(v):
            return v if v else ""

        vals = [
            adm0_pcode,
            adm0_name,
            adm1_pcode,
            adm1_name,
            pcode,
            adm2_name,
            region,
            sub_group,
            main_outer,
            pop_census,
            _or_blank(pop_2024),
            _or_blank(n_recs),
            _or_blank(pop_assessed),
            _or_blank(hh),
            _or_blank(dead),
            _or_blank(inj),
            _or_blank(miss),
            _or_blank(h_ok),
            _or_blank(h_min),
            _or_blank(h_maj),
            _or_blank(h_dst),
            _or_blank(houses_total),
            _pct(h_maj + h_dst, houses_total) if houses_total else "",
            sr.get("tiered_pct_damage", "") if sr else "",
            _or_blank(sr.get("tiered_denom", "")) if sr else "",
            sr.get("tiered_source", "") if sr else "",
            sr.get("tiered_ratio", "") if sr else "",
            _or_blank(disp),
            _pct(disp, pop_assessed) if pop_assessed else "",
            _or_blank(water_no),
            _pct(water_no, n_recs) if n_recs else "",
            _or_blank(health_no),
            _or_blank(med_unavail),
            food_worst if food_worst else "",
            sr.get("derived", ""),
            sr.get("confidence", ""),
            pillars.get("Housing", ""),
            pillars.get("Displacement", ""),
            pillars.get("WASH", ""),
            pillars.get("Food Security", ""),
            pillars.get("Health", ""),
            pillars.get("Mortality", ""),
            round(sr["weighted"], 2) if sr.get("weighted") is not None else "",
            lat,
            lon,
            lat_orig,
            lon_orig,
            centroid_source or "",
        ]

        # Satellite data columns
        cop = (cop_agg or {}).get(muni_key, {})
        wfp = (wfp_agg or {}).get(muni_key, {})
        vals.extend([
            _or_blank(cop.get("total", 0)),
            _or_blank(cop.get("destroyed", 0)),
            _or_blank(cop.get("damaged", 0)),
            _or_blank(cop.get("possibly_damaged", 0)),
            _or_blank(wfp.get("total", 0)),
            _or_blank(wfp.get("likely_damaged", 0)),
            _or_blank(wfp.get("possibly_damaged", 0)),
            _or_blank(wfp.get("likely_undamaged", 0)),
            wfp.get("avg_damage_score", "") or "",
        ])

        # Section-level aggregated fields (Q1-Q12)
        sa = sec_agg.get(muni_key, {})
        sn = sa.get("n", 0) or 0  # record count for percentages

        pwd_total = (sa.get("pwd_blind_deaf", 0) +
                     sa.get("pwd_immobile", 0) +
                     sa.get("pwd_other", 0))
        shelter_total = (sa.get("shelter_schools_n", 0) +
                         sa.get("shelter_churches_n", 0) +
                         sa.get("shelter_other_n", 0))
        infra_total = (sa.get("schools_dmg", 0) + sa.get("govt_dmg", 0) +
                       sa.get("health_dmg", 0) + sa.get("power_dmg", 0) +
                       sa.get("community_dmg", 0) + sa.get("church_dmg", 0))

        vals.extend([
            # Q1 Access (% of records)
            _pct(sa.get("access_road", 0), sn) if sn else "",
            _pct(sa.get("access_boat", 0), sn) if sn else "",
            _pct(sa.get("access_air", 0), sn) if sn else "",
            _pct(sa.get("access_foot", 0), sn) if sn else "",
            # Q2 Communications (% of records)
            _pct(sa.get("comm_radio", 0), sn) if sn else "",
            _pct(sa.get("comm_phone", 0), sn) if sn else "",
            _pct(sa.get("comm_internet", 0), sn) if sn else "",
            _pct(sa.get("comm_satellite", 0), sn) if sn else "",
            # Q3 Demographics sums
            _or_blank(sa.get("f_child", 0)),
            _or_blank(sa.get("f_adolescent", 0)),
            _or_blank(sa.get("f_adult", 0)),
            _or_blank(sa.get("f_elderly", 0)),
            _or_blank(sa.get("m_child", 0)),
            _or_blank(sa.get("m_adolescent", 0)),
            _or_blank(sa.get("m_adult", 0)),
            _or_blank(sa.get("m_elderly", 0)),
            _or_blank(sa.get("pregnant_bf", 0)),
            _or_blank(sa.get("pwd_blind_deaf", 0)),
            _or_blank(sa.get("pwd_immobile", 0)),
            _or_blank(sa.get("pwd_other", 0)),
            _or_blank(pwd_total),
            _pct(sa.get("wellbeing_yes", 0), sn) if sn else "",
            # Q3.6 Displaced disaggregation
            _or_blank(sa.get("disp_f_child", 0)),
            _or_blank(sa.get("disp_f_adolescent", 0)),
            _or_blank(sa.get("disp_f_adult", 0)),
            _or_blank(sa.get("disp_f_elderly", 0)),
            _or_blank(sa.get("disp_m_child", 0)),
            _or_blank(sa.get("disp_m_adolescent", 0)),
            _or_blank(sa.get("disp_m_adult", 0)),
            _or_blank(sa.get("disp_m_elderly", 0)),
            # Q3.7 Displaced settlement
            _or_blank(sa.get("disp_relatives", 0)),
            _or_blank(sa.get("disp_church", 0)),
            _or_blank(sa.get("disp_shelter_school", 0)),
            _or_blank(sa.get("disp_left", 0)),
            _or_blank(sa.get("disp_other_shelter", 0)),
            # Q4 WASH detail
            _or_blank(sa.get("ws_shallow", 0)),
            _or_blank(sa.get("ws_deep", 0)),
            _or_blank(sa.get("ws_river", 0)),
            _or_blank(sa.get("ws_piped", 0)),
            _or_blank(sa.get("ws_tank", 0)),
            _or_blank(sa.get("water_src_damaged", 0)),
            _pct(sa.get("water_drink_enough", 0), sn) if sn else "",
            _pct(sa.get("water_cook_enough", 0), sn) if sn else "",
            _pct(sa.get("wt_boiling", 0), sn) if sn else "",
            _pct(sa.get("wt_no_treatment", 0), sn) if sn else "",
            _or_blank(sa.get("public_water_damaged", 0)),
            # Q5 Infrastructure
            _or_blank(sa.get("schools_dmg", 0)),
            _or_blank(sa.get("govt_dmg", 0)),
            _or_blank(sa.get("health_dmg", 0)),
            _or_blank(sa.get("power_dmg", 0)),
            _or_blank(sa.get("community_dmg", 0)),
            _or_blank(sa.get("church_dmg", 0)),
            _or_blank(infra_total),
            # Q6 Shelter
            _or_blank(sa.get("shelter_schools_n", 0)),
            _or_blank(sa.get("shelter_churches_n", 0)),
            _or_blank(sa.get("shelter_other_n", 0)),
            _or_blank(shelter_total),
            # Q8 Education
            _pct(sa.get("school_access_yes", 0), sn) if sn else "",
            _pct(sa.get("school_access_no", 0), sn) if sn else "",
            _pct(sa.get("edu_safe_no", 0), sn) if sn else "",
            # Q10 Environment
            _pct(sa.get("env_aqua_yes", 0), sn) if sn else "",
            _pct(sa.get("env_forest_yes", 0), sn) if sn else "",
            # Q11 Security
            _pct(sa.get("security_major_or_not", 0), sn) if sn else "",
            _pct(sa.get("pwd_access_no", 0), sn) if sn else "",
            # Coping
            _pct(sa.get("coping_weak", 0), sn) if sn else "",
            # Pipeline metadata
            _download_ts,
            _analysis_ts,
            # Affected population (Central scenario)
            _aff_pop_by_pcode.get(pcode, {}).get("affected", ""),
            _aff_pop_by_pcode.get(pcode, {}).get("fraction", ""),
        ])

        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=row_idx, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN
        row_idx += 1

    # Freeze header, add Excel Table for PowerBI auto-detect
    ws.freeze_panes = "A2"
    if row_idx > 2:
        tbl_ref = f"A1:{get_column_letter(len(HEADERS))}{row_idx - 1}"
        add_table(ws, tbl_ref, "GIS_Export")
    auto_w(ws, len(HEADERS))

    wb.save(out_path)
    return out_path
