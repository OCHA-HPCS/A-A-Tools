"""Load official IDA aggregated data from DECEM/IOM SPREP release.

Source: https://fsm-data.sprep.org/dataset/typhoon-sinlaku
File: ida_sinlaku_assessment_data_raw_plusLookup.xlsx

This module provides municipality-level aggregated IDA data as released
by DECEM/IOM, replacing KoBo-derived aggregation for final analysis alignment.
"""

from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent.parent.parent
OFFICIAL_PATH = (BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
                 / "official" / "ida_sinlaku_raw_plusLookup.xlsx")

# Column mapping: official Excel header → our internal field name
_COL_MAP = {
    "municipality": "municipality",
    "village": "village",
    "state": "state",
    "total_pop_hh": "hh",
    "total_pop": "pop",
    "female_total": "female",
    "male_total": "male",
    "female_infant": "f_child",
    "female_adolescent": "f_adolescent",
    "female_adult": "f_adult",
    "female_elderly": "f_elderly",
    "male_infant": "m_child",
    "male_adolescent": "m_adolescent",
    "male_adult": "m_adult",
    "male_elderly": "m_elderly",
    "num_sick": "sick",
    "num_injured": "injured",
    "num_missing": "missing",
    "num_dead": "dead",
    "num_undamaged": "h_ok",
    "num_p_damaged": "h_minor",
    "num_damaged_hh": "h_major",
    "num_destroyed": "h_destroyed",
    "total_idps_hh": "disp_hh",
    "total_idps": "disp_pop",
    "female_total_idps": "disp_f",
    "male_total_idps": "disp_m",
    "female_infant_idps": "disp_f_child",
    "female_adolescent_idps": "disp_f_adolescent",
    "female_adult_idps": "disp_f_adult",
    "female_elderly_idps": "disp_f_elderly",
    "male_infant_idps": "disp_m_child",
    "male_adolescent_idps": "disp_m_adolescent",
    "male_adult_idps": "disp_m_adult",
    "male_elderly_idps": "disp_m_elderly",
    "idps_with_friends": "disp_relatives",
    "idps_church": "disp_church",
    "idps_school": "disp_shelter_school",
    "ids_collective": "disp_left",
    "idps_other": "disp_other_shelter",
    # WASH
    "water_source": "water_source",
    "water_No_WaterTank_un_damaged": "tk_ok",
    "water_No_WaterTank_minor": "tk_minor",
    "water_No_WaterTank_major": "tk_major",
    "water_No_WaterTank_Fully_Damaged": "tk_destroyed",
    "Water_Quality": "water_safe",
    "enough_available": "water_drink_enough",
    "How_long": "water_drink_duration",
    "Water_Quality_cook": "water_cook",
    "enough_available_cook": "water_cook_enough",
    "How_long_cook": "water_cook_duration",
    "water_treatment_practice": "water_treatment",
    "water_available_handwashing": "soap",
    "water_well_un_damaged": "sw_ok",
    "water_No_Well_minor": "sw_minor",
    "water_No_Well_major": "sw_major",
    "water_No_Well_Fully_Damaged": "sw_destroyed",
    "water_No_dwell_un_damaged": "dw_ok",
    "water_No_dwell_minor": "dw_minor",
    "water_No_dwell_major": "dw_major",
    "water_No_dwell_Fully_Damaged": "dw_destroyed",
    "water_No_PipedWater_un_damaged": "pw_ok",
    "water_No_PipedWater_minor": "pw_minor",
    "water_No_PipedWater_major": "pw_major",
    "water_No_PipedWater_Fully_Damaged": "pw_destroyed",
    # Infrastructure
    "schools_no_damage": "school_ok",
    "schools_p_damage": "school_minor",
    "schools_f_damage": "school_major",
    "schools_des": "school_destroyed",
    "gov_no_damage": "govt_ok",
    "gov_p_damage": "govt_minor",
    "gov_f_damage": "govt_major",
    "gov_des": "govt_destroyed",
    "ele_no_damage": "health_ok",
    "ele_p_damage": "health_minor",
    "ele_f_damage": "health_major",
    "ele_des": "health_destroyed",
    "ele_no_damage_001": "power_ok",
    "ele_p_damage_001": "power_minor",
    "ele_f_damage_001": "power_major",
    "ele_des_001": "power_destroyed",
    "fuel_no_damage": "fuel_ok",
    "fuel_p_damage": "fuel_minor",
    "fuel_f_damage": "fuel_major",
    "fuel_des": "fuel_destroyed",
    "ch_no_damage": "church_ok",
    "ch_p_damage": "church_minor",
    "ch_f_damage": "church_major",
    "ch_des": "church_destroyed",
    "total_schools": "total_schools",
    "total_churches": "total_churches",
    "schools_shelter_num": "shelter_schools_n",
    "churchs_shelter_num": "shelter_churches_n",
    "others_shelter_num": "shelter_other_n",
    # Agriculture/Food
    "agri_impact_banana": "ag_banana",
    "agri_impact_breadfruit": "ag_breadfruit",
    "agri_impact_coconut": "ag_coconut",
    "agri_impact_taro": "ag_taro",
    "agri_impact_casava": "ag_cassava",
    "agri_impact_Livestock": "ag_livestock",
    "food_supply": "food_dur",
    "school_access_children": "school_access",
    # Health
    "access_to_health": "health_access",
    "no_health_impact_injured": "health_impact",
    "aval_medecine_supplies": "medicines",
    # Environment
    "envir_water_contamination": "env_water_contam",
    "envir_water_contamination_n": "env_water_contam_n",
    "envir_land_degradation": "env_land_degrad",
    "envir_land_degradation_n": "env_land_degrad_n",
    "envir_aqua_damage": "env_aquaculture",
    # Security / Protection
    "gen_prot_securitySupport": "security_concern",
    "gen_prot_access_svces_pwds": "pwd_access",
    "overall_coping": "coping",
    # Access & Comms
    "access_means": "access_means",
    "comm_means": "comm_means",
    # Vulnerable groups
    "total_plw": "pregnant_bf",
    "total_pwd_blind": "pwd_blind_deaf",
    "total_pwd_immobile": "pwd_immobile",
    "total_pwd_other": "pwd_other",
    "wellbeing_concern": "wellbeing_concern",
}


def si(v):
    """Safe int conversion."""
    if v is None or v == "" or v == "n/a":
        return None
    try:
        return int(float(str(v).strip()))
    except (ValueError, TypeError):
        return None


def load_official_ida(path=None):
    """Load official IDA municipality-level aggregated data.

    Returns list of dicts, one per municipality, with our internal field names.
    Each dict also has 'category'='Sinlaku' and 'source'='official'.
    """
    p = Path(path) if path else OFFICIAL_PATH
    if not p.exists():
        raise FileNotFoundError(f"Official IDA file not found: {p}")

    wb = openpyxl.load_workbook(str(p), read_only=True, data_only=True)
    ws = wb["ida_sinlaku_assessment_data_raw"]

    headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]
    col_idx = {}
    for i, h in enumerate(headers):
        if h and h in _COL_MAP:
            col_idx[_COL_MAP[h]] = i

    records = []
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
        muni_idx = col_idx.get("municipality")
        if muni_idx is None:
            continue
        muni = row[muni_idx]
        if not muni:
            continue

        rec = {"source": "official", "category": "Sinlaku"}
        for field_name, col_i in col_idx.items():
            val = row[col_i]
            rec[field_name] = val
        # Normalize municipality name
        rec["municipality_clean"] = str(rec.get("municipality", "")).strip().title()
        rec["state_clean"] = str(rec.get("state", "Chuuk")).strip().title()
        records.append(rec)

    wb.close()
    return records


def aggregate_official(records, pcm=None):
    """Build municipality-level aggregation dict from official records.

    Returns (muni_agg, totals) compatible with the existing analyze_ida pipeline.
    """
    from collections import defaultdict

    muni_agg = defaultdict(lambda: {
        "n": 1, "pop": 0, "dead": 0, "inj": 0, "sick": 0, "missing": 0,
        "h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0,
        "disp": 0, "disp_hh": 0, "hh": 0,
        "pcode": "", "region": "", "sub_group": "", "main_outer": "",
    })

    totals = {
        "pop": 0, "hh": 0, "dead": 0, "inj": 0, "miss": 0, "sick": 0,
        "disp": 0, "h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0,
    }

    for rec in records:
        m = rec["municipality_clean"]
        pop = si(rec.get("pop")) or 0
        hh = si(rec.get("hh")) or 0
        dead = si(rec.get("dead")) or 0
        inj = si(rec.get("injured")) or 0
        miss = si(rec.get("missing")) or 0
        sick = si(rec.get("sick")) or 0
        disp = si(rec.get("disp_pop")) or 0
        disp_hh = si(rec.get("disp_hh")) or 0
        h_ok = si(rec.get("h_ok")) or 0
        h_min = si(rec.get("h_minor")) or 0
        h_maj = si(rec.get("h_major")) or 0
        h_dst = si(rec.get("h_destroyed")) or 0

        muni_agg[m]["pop"] = pop
        muni_agg[m]["hh"] = hh
        muni_agg[m]["dead"] = dead
        muni_agg[m]["inj"] = inj
        muni_agg[m]["sick"] = sick
        muni_agg[m]["missing"] = miss
        muni_agg[m]["h_ok"] = h_ok
        muni_agg[m]["h_min"] = h_min
        muni_agg[m]["h_maj"] = h_maj
        muni_agg[m]["h_dst"] = h_dst
        muni_agg[m]["disp"] = disp
        muni_agg[m]["disp_hh"] = disp_hh

        # P-code matching
        if pcm:
            from ida.core import match_pc
            info, mt = match_pc(m, pcm)
            if info:
                muni_agg[m]["pcode"] = info["pcode"]
                muni_agg[m]["region"] = info["region"]
                muni_agg[m]["sub_group"] = info.get("sub_group", "")
                muni_agg[m]["main_outer"] = info.get("main_outer", "")

        totals["pop"] += pop
        totals["hh"] += hh
        totals["dead"] += dead
        totals["inj"] += inj
        totals["miss"] += miss
        totals["sick"] += sick
        totals["disp"] += disp
        totals["h_ok"] += h_ok
        totals["h_min"] += h_min
        totals["h_maj"] += h_maj
        totals["h_dst"] += h_dst

    return dict(muni_agg), totals


def get_official_summary():
    """Return a summary dict of key figures from official IDA data."""
    records = load_official_ida()
    _, totals = aggregate_official(records)

    total_houses = totals["h_ok"] + totals["h_min"] + totals["h_maj"] + totals["h_dst"]
    total_damaged = totals["h_min"] + totals["h_maj"] + totals["h_dst"]

    return {
        "source": "DECEM/IOM Official IDA (SPREP Release, May 2026)",
        "municipalities_assessed": len(records),
        "total_population_assessed": totals["pop"],
        "total_households_assessed": totals["hh"],
        "total_houses_assessed": total_houses,
        "total_houses_damaged": total_damaged,
        "houses_partially_damaged": totals["h_min"],
        "houses_major_damage": totals["h_maj"],
        "houses_destroyed": totals["h_dst"],
        "houses_undamaged": totals["h_ok"],
        "housing_damage_rate": round(total_damaged / total_houses * 100, 1) if total_houses else 0,
        "total_displaced": totals["disp"],
        "total_dead": totals["dead"],
        "total_injured": totals["inj"],
        "total_missing": totals["miss"],
        "total_sick": totals["sick"],
    }
