"""Question-by-question analysis for DOCX report.

Aggregates IDA record-level data by municipality, region, sub-group,
and inner/outer island for each IDA questionnaire section (Q1–Q11).
"""

from collections import Counter, defaultdict

from .core import si, sf, pct, fmt_num


# ── helpers ──

def _bool(v):
    return 1 if str(v).strip() in ("1", "True", "Yes") else 0


def _geo(rec, pcm):
    """Return (region, sub_group, main_outer) for a record."""
    return (
        rec.get("region", "") or "Unknown",
        rec.get("sub_group", "") or "Unknown",
        rec.get("main_outer", "") or "Unknown",
    )


def _agg_multi(sinlaku, pcm, fields, bool_fields=None, count_fields=None):
    """Generic aggregation: municipality, region, sub_group, inner/outer.

    For each grouping level returns list of dicts with counts.
    ``bool_fields`` are converted via _bool(); ``count_fields`` are summed as ints.
    """
    bool_fields = bool_fields or []
    count_fields = count_fields or []

    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg, sg, mo = _geo(x, pcm)

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {"n": 0}
                for f in bool_fields + count_fields:
                    grp[group_val][f] = 0
            grp[group_val]["n"] += 1
            for f in bool_fields:
                grp[group_val][f] += _bool(x.get(f))
            for f in count_fields:
                grp[group_val][f] += si(x.get(f)) or 0

    # Convert to sorted lists
    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, **d}
            # Add percentages for bool fields
            for f in bool_fields:
                row[f"pct_{f}"] = round(d[f] / d["n"] * 100, 1) if d["n"] else 0
            rows.append(row)
        result[level_key] = rows
    return result


# ── Q1: Means of Access ──

def analyze_q1_access(sinlaku, pcm):
    """Analyse access modes by all geographic dimensions."""
    bool_fields = ["access_road", "access_boat", "access_air", "access_foot"]
    agg = _agg_multi(sinlaku, pcm, fields=[], bool_fields=bool_fields)

    narrative = []
    muni = agg["municipality"]
    foot_only = [r for r in muni
                 if r["access_road"] == 0 and r["access_boat"] == 0]
    if foot_only:
        names = ", ".join(r["name"] for r in foot_only[:5])
        narrative.append(
            f"**{len(foot_only)} municipalities** are accessible by foot only "
            f"(no road or boat): {names}."
        )
    total_n = sum(r["n"] for r in muni)
    total_road = sum(r["access_road"] for r in muni)
    if total_n:
        narrative.append(
            f"Road access reported in **{total_road}/{total_n}** assessments "
            f"({round(total_road/total_n*100)}%)."
        )

    return {
        "title": "Section 1: Means of Access",
        "description": (
            "Access modes (road, boat, air, foot) reported per assessment. "
            "Municipalities accessible only by foot face the greatest logistical "
            "challenges for humanitarian response."
        ),
        "levels": agg,
        "headers": {
            "municipality": ["Municipality", "Assessments", "Road", "Boat",
                             "Air", "Foot Only", "% Road", "% Boat"],
            "region": ["Region", "Assessments", "Road", "Boat",
                       "Air", "Foot Only", "% Road", "% Boat"],
            "sub_group": ["Sub-group", "Assessments", "Road", "Boat",
                          "Air", "Foot Only", "% Road", "% Boat"],
            "island_type": ["Inner/Outer", "Assessments", "Road", "Boat",
                            "Air", "Foot Only", "% Road", "% Boat"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["access_road"], r["access_boat"],
            r["access_air"], r["access_foot"],
            f"{r['pct_access_road']:.0f}%",
            f"{r['pct_access_boat']:.0f}%",
        ],
        "narrative": narrative,
    }


# ── Q2: Means of Communications ──

def analyze_q2_comms(sinlaku, pcm):
    bool_fields = ["comm_radio", "comm_phone", "comm_internet", "comm_satellite"]
    agg = _agg_multi(sinlaku, pcm, fields=[], bool_fields=bool_fields)

    narrative = []
    muni = agg["municipality"]
    no_phone_internet = [r for r in muni
                         if r["comm_phone"] == 0 and r["comm_internet"] == 0]
    if no_phone_internet:
        names = ", ".join(r["name"] for r in no_phone_internet[:5])
        narrative.append(
            f"**{len(no_phone_internet)} municipalities** report no phone or "
            f"internet access: {names}."
        )

    return {
        "title": "Section 2: Means of Communications",
        "description": (
            "Communication modes available in assessed areas. "
            "Municipalities without phone or internet connectivity are "
            "communication-isolated and harder to coordinate."
        ),
        "levels": agg,
        "headers": {
            "municipality": ["Municipality", "Assessments", "Radio", "Phone",
                             "Internet", "Satellite", "% Phone", "% Internet"],
            "region": ["Region", "Assessments", "Radio", "Phone",
                       "Internet", "Satellite", "% Phone", "% Internet"],
            "sub_group": ["Sub-group", "Assessments", "Radio", "Phone",
                          "Internet", "Satellite", "% Phone", "% Internet"],
            "island_type": ["Inner/Outer", "Assessments", "Radio", "Phone",
                            "Internet", "Satellite", "% Phone", "% Internet"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["comm_radio"], r["comm_phone"],
            r["comm_internet"], r["comm_satellite"],
            f"{r['pct_comm_phone']:.0f}%",
            f"{r['pct_comm_internet']:.0f}%",
        ],
        "narrative": narrative,
    }


# ── Q3: Demographics ──

def analyze_q3_demographics(sinlaku, pcm):
    count_fields = [
        "pop", "female", "male", "hh",
        "f_child", "f_adolescent", "f_adult", "f_elderly",
        "m_child", "m_adolescent", "m_adult", "m_elderly",
        "sick", "injured", "missing", "dead",
        "pregnant_bf", "pwd_blind_deaf", "pwd_immobile", "pwd_other",
        "disp_pop", "disp_hh",
    ]
    agg = _agg_multi(sinlaku, pcm, fields=[], count_fields=count_fields)

    narrative = []
    muni = agg["municipality"]
    total_pop = sum(r["pop"] for r in muni)
    total_dead = sum(r["dead"] for r in muni)
    total_disp = sum(r["disp_pop"] for r in muni)
    total_pwd = sum(r["pwd_blind_deaf"] + r["pwd_immobile"] + r["pwd_other"]
                    for r in muni)
    if total_pop:
        narrative.append(
            f"Total assessed population: **{fmt_num(total_pop)}** across "
            f"**{len(muni)} municipalities**."
        )
    if total_dead:
        narrative.append(f"Reported fatalities: **{total_dead}**.")
    if total_disp:
        narrative.append(
            f"Displaced population: **{fmt_num(total_disp)}** "
            f"({pct(total_disp, total_pop):.0f}% of assessed)."
        )
    if total_pwd:
        narrative.append(
            f"Persons with disabilities reported: **{fmt_num(total_pwd)}**."
        )

    return {
        "title": "Section 3: Demographics",
        "description": (
            "Population, age-sex disaggregation, well-being concerns, "
            "persons with disabilities, and displacement demographics."
        ),
        "levels": agg,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Pop", "Female", "Male",
                             "Dead", "Injured", "Missing", "Displaced", "PWD"],
            "region": ["Region", "Assess.", "Pop", "Female", "Male",
                       "Dead", "Injured", "Missing", "Displaced", "PWD"],
            "sub_group": ["Sub-group", "Assess.", "Pop", "Female", "Male",
                          "Dead", "Injured", "Missing", "Displaced", "PWD"],
            "island_type": ["Inner/Outer", "Assess.", "Pop", "Female", "Male",
                            "Dead", "Injured", "Missing", "Displaced", "PWD"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            fmt_num(r["pop"]), fmt_num(r["female"]), fmt_num(r["male"]),
            r["dead"], r["injured"], r["missing"],
            fmt_num(r["disp_pop"]),
            r["pwd_blind_deaf"] + r["pwd_immobile"] + r["pwd_other"],
        ],
        "narrative": narrative,
    }


# ── Q4: WASH Detail ──

def analyze_q4_wash(sinlaku, pcm):
    bool_fields = [
        "ws_shallow", "ws_deep", "ws_river", "ws_piped", "ws_tank", "ws_other",
    ]
    count_fields = [
        "sw_ok", "sw_minor", "sw_major", "sw_destroyed",
        "dw_ok", "dw_minor", "dw_major", "dw_destroyed",
        "rw_ok", "rw_minor", "rw_major", "rw_destroyed",
        "pw_ok", "pw_minor", "pw_major", "pw_destroyed",
        "tk_ok", "tk_minor", "tk_major", "tk_destroyed",
    ]
    agg = _agg_multi(sinlaku, pcm, fields=[],
                     bool_fields=bool_fields, count_fields=count_fields)

    # Water safety aggregation (categorical)
    water_safe = Counter()
    water_treatment = Counter()
    for x in sinlaku:
        ws = str(x.get("water_safe", "")).strip()
        if ws:
            water_safe[ws] += 1
        for t_field in ["wt_boiling", "wt_filtration", "wt_chlorination",
                        "wt_no_treatment"]:
            if _bool(x.get(t_field)):
                label = t_field.replace("wt_", "").replace("_", " ").title()
                water_treatment[label] += 1

    narrative = []
    total_n = sum(r["n"] for r in agg["municipality"])
    no_safe = water_safe.get("No", 0)
    if no_safe:
        narrative.append(
            f"**{no_safe}/{total_n}** assessments ({pct(no_safe, total_n):.0f}%) "
            f"report water is **not safe to drink**."
        )
    # Total destroyed water sources
    muni = agg["municipality"]
    total_destroyed = sum(
        r["sw_destroyed"] + r["dw_destroyed"] + r["rw_destroyed"]
        + r["pw_destroyed"] + r["tk_destroyed"]
        for r in muni
    )
    if total_destroyed:
        narrative.append(
            f"**{fmt_num(total_destroyed)}** water sources fully destroyed "
            f"across all municipalities."
        )

    return {
        "title": "Section 4: Water, Sanitation and Hygiene (Detail)",
        "description": (
            "Water source types, damage levels, water safety, and treatment "
            "practices by geographic breakdown."
        ),
        "levels": agg,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Shallow Well",
                             "Deep Well", "River", "Piped", "Tank",
                             "SW Destr.", "Tank Destr."],
            "region": ["Region", "Assess.", "Shallow Well",
                       "Deep Well", "River", "Piped", "Tank",
                       "SW Destr.", "Tank Destr."],
            "sub_group": ["Sub-group", "Assess.", "Shallow Well",
                          "Deep Well", "River", "Piped", "Tank",
                          "SW Destr.", "Tank Destr."],
            "island_type": ["Inner/Outer", "Assess.", "Shallow Well",
                            "Deep Well", "River", "Piped", "Tank",
                            "SW Destr.", "Tank Destr."],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["ws_shallow"], r["ws_deep"], r["ws_river"],
            r["ws_piped"], r["ws_tank"],
            r["sw_destroyed"], r["tk_destroyed"],
        ],
        "narrative": narrative,
        "extras": {
            "water_safety": dict(water_safe),
            "water_treatment": dict(water_treatment),
        },
    }


# ── Q5: Infrastructure ──

def analyze_q5_infrastructure(sinlaku, pcm):
    count_fields = [
        "school_ok", "school_minor", "school_major", "school_destroyed",
        "govt_ok", "govt_minor", "govt_major", "govt_destroyed",
        "health_ok", "health_minor", "health_major", "health_destroyed",
        "power_ok", "power_minor", "power_major", "power_destroyed",
        "community_ok", "community_minor", "community_major", "community_destroyed",
        "church_ok", "church_minor", "church_major", "church_destroyed",
    ]
    agg = _agg_multi(sinlaku, pcm, fields=[], count_fields=count_fields)

    narrative = []
    muni = agg["municipality"]
    total_school_d = sum(r["school_major"] + r["school_destroyed"] for r in muni)
    total_health_d = sum(r["health_major"] + r["health_destroyed"] for r in muni)
    if total_school_d:
        narrative.append(
            f"**{total_school_d}** school buildings with major damage or destroyed."
        )
    if total_health_d:
        narrative.append(
            f"**{total_health_d}** health facilities with major damage or destroyed."
        )

    return {
        "title": "Section 5: Infrastructure Damage",
        "description": (
            "Damage to schools, government buildings, health facilities, "
            "power supply, community halls, and churches by damage level."
        ),
        "levels": agg,
        "headers": {
            "municipality": ["Municipality", "Assess.",
                             "Schools OK", "Schools Destr.",
                             "Health OK", "Health Destr.",
                             "Power OK", "Power Destr."],
            "region": ["Region", "Assess.",
                       "Schools OK", "Schools Destr.",
                       "Health OK", "Health Destr.",
                       "Power OK", "Power Destr."],
            "sub_group": ["Sub-group", "Assess.",
                          "Schools OK", "Schools Destr.",
                          "Health OK", "Health Destr.",
                          "Power OK", "Power Destr."],
            "island_type": ["Inner/Outer", "Assess.",
                            "Schools OK", "Schools Destr.",
                            "Health OK", "Health Destr.",
                            "Power OK", "Power Destr."],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["school_ok"], r["school_destroyed"],
            r["health_ok"], r["health_destroyed"],
            r["power_ok"], r["power_destroyed"],
        ],
        "narrative": narrative,
    }


# ── Q6: Shelter ──

def analyze_q6_shelter(sinlaku, pcm):
    count_fields = [
        "shelter_schools_n", "shelter_churches_n", "shelter_other_n",
    ]
    agg = _agg_multi(sinlaku, pcm, fields=[], count_fields=count_fields)

    narrative = []
    muni = agg["municipality"]
    total_school_shelters = sum(r["shelter_schools_n"] for r in muni)
    total_church_shelters = sum(r["shelter_churches_n"] for r in muni)
    total = total_school_shelters + total_church_shelters
    if total:
        narrative.append(
            f"**{total}** shelters in use — **{total_school_shelters}** schools, "
            f"**{total_church_shelters}** churches."
        )

    return {
        "title": "Section 6: Shelter",
        "description": (
            "Shelter facilities in use including schools, churches, and "
            "other facilities used for displaced populations."
        ),
        "levels": agg,
        "headers": {
            "municipality": ["Municipality", "Assess.", "School Shelters",
                             "Church Shelters", "Other Shelters", "Total"],
            "region": ["Region", "Assess.", "School Shelters",
                       "Church Shelters", "Other Shelters", "Total"],
            "sub_group": ["Sub-group", "Assess.", "School Shelters",
                          "Church Shelters", "Other Shelters", "Total"],
            "island_type": ["Inner/Outer", "Assess.", "School Shelters",
                            "Church Shelters", "Other Shelters", "Total"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["shelter_schools_n"], r["shelter_churches_n"],
            r["shelter_other_n"],
            r["shelter_schools_n"] + r["shelter_churches_n"] + r["shelter_other_n"],
        ],
        "narrative": narrative,
    }


# ── Q7: Agricultural Damage ──

def analyze_q7_agriculture(sinlaku, pcm):
    """Agriculture disruption by crop type and food supply duration."""
    crop_fields = [
        "ag_banana", "ag_breadfruit", "ag_coconut", "ag_taro",
        "ag_cassava", "ag_livestock",
    ]
    # These are categorical — map disruption levels to numeric
    DISRUPTION = {
        "No Damage": 0, "Minor Damage": 1, "Major Damage": 2,
        "Full Damage/Destroyed": 3,
    }
    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    food_duration_counts = Counter()

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg = x.get("region", "") or "Unknown"
        sg = x.get("sub_group", "") or "Unknown"
        mo = x.get("main_outer", "") or "Unknown"

        fd = str(x.get("food_dur", "")).strip()
        if fd:
            food_duration_counts[fd] += 1

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {"n": 0}
                for cf in crop_fields:
                    grp[group_val][f"{cf}_damage"] = 0
                    grp[group_val][f"{cf}_n"] = 0
            grp[group_val]["n"] += 1
            for cf in crop_fields:
                val = str(x.get(cf, "")).strip()
                if val in DISRUPTION:
                    grp[group_val][f"{cf}_damage"] += DISRUPTION[val]
                    grp[group_val][f"{cf}_n"] += 1

    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, "n": d["n"]}
            for cf in crop_fields:
                cn = d.get(f"{cf}_n", 0)
                row[cf] = round(d[f"{cf}_damage"] / cn, 1) if cn else 0
            rows.append(row)
        result[level_key] = rows

    narrative = []
    # Worst crops
    muni_rows = result["municipality"]
    for cf in crop_fields:
        label = cf.replace("ag_", "").replace("_", " ").title()
        high_damage = [r for r in muni_rows if r[cf] >= 2.5]
        if high_damage:
            narrative.append(
                f"**{label}**: {len(high_damage)} municipalities report "
                f"major or full damage."
            )

    critical_food = sum(v for k, v in food_duration_counts.items()
                        if "less" in k.lower() or "week" in k.lower()
                        and "four" not in k.lower() and "three" not in k.lower())

    return {
        "title": "Section 7: Agricultural Damage",
        "description": (
            "Crop and livestock disruption levels and food supply duration. "
            "Damage scores: 0=None, 1=Minor, 2=Major, 3=Full Destruction."
        ),
        "levels": result,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Banana", "Breadfruit",
                             "Coconut", "Taro/Yam", "Cassava", "Livestock"],
            "region": ["Region", "Assess.", "Banana", "Breadfruit",
                       "Coconut", "Taro/Yam", "Cassava", "Livestock"],
            "sub_group": ["Sub-group", "Assess.", "Banana", "Breadfruit",
                          "Coconut", "Taro/Yam", "Cassava", "Livestock"],
            "island_type": ["Inner/Outer", "Assess.", "Banana", "Breadfruit",
                            "Coconut", "Taro/Yam", "Cassava", "Livestock"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["ag_banana"], r["ag_breadfruit"], r["ag_coconut"],
            r["ag_taro"], r["ag_cassava"], r["ag_livestock"],
        ],
        "narrative": narrative,
        "extras": {"food_duration": dict(food_duration_counts)},
    }


# ── Q8: Education ──

def analyze_q8_education(sinlaku, pcm):
    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg = x.get("region", "") or "Unknown"
        sg = x.get("sub_group", "") or "Unknown"
        mo = x.get("main_outer", "") or "Unknown"

        sa = str(x.get("school_access", "")).strip()
        sr = str(x.get("edu_safe_resume", "")).strip()

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {"n": 0, "access_yes": 0, "access_no": 0,
                                  "safe_yes": 0, "safe_no": 0}
            grp[group_val]["n"] += 1
            if sa.lower() == "yes":
                grp[group_val]["access_yes"] += 1
            elif sa.lower() in ("no", "limited"):
                grp[group_val]["access_no"] += 1
            if sr.lower() == "yes":
                grp[group_val]["safe_yes"] += 1
            elif sr.lower() == "no":
                grp[group_val]["safe_no"] += 1

    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, **d}
            row["pct_no_access"] = round(
                d["access_no"] / d["n"] * 100, 1) if d["n"] else 0
            row["pct_not_safe"] = round(
                d["safe_no"] / d["n"] * 100, 1) if d["n"] else 0
            rows.append(row)
        result[level_key] = rows

    narrative = []
    muni = result["municipality"]
    no_access = [r for r in muni if r["access_no"] > 0]
    if no_access:
        narrative.append(
            f"**{len(no_access)} municipalities** report children lack "
            f"access to schools."
        )
    not_safe = [r for r in muni if r["safe_no"] > 0]
    if not_safe:
        narrative.append(
            f"In **{len(not_safe)} municipalities**, it is not safe to "
            f"resume education activities."
        )

    return {
        "title": "Section 8: Education",
        "description": (
            "School access and safety for resuming education activities."
        ),
        "levels": result,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Access Yes",
                             "Access No", "Safe Yes", "Safe No",
                             "% No Access", "% Not Safe"],
            "region": ["Region", "Assess.", "Access Yes",
                       "Access No", "Safe Yes", "Safe No",
                       "% No Access", "% Not Safe"],
            "sub_group": ["Sub-group", "Assess.", "Access Yes",
                          "Access No", "Safe Yes", "Safe No",
                          "% No Access", "% Not Safe"],
            "island_type": ["Inner/Outer", "Assess.", "Access Yes",
                            "Access No", "Safe Yes", "Safe No",
                            "% No Access", "% Not Safe"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["access_yes"], r["access_no"],
            r["safe_yes"], r["safe_no"],
            f"{r['pct_no_access']:.0f}%",
            f"{r['pct_not_safe']:.0f}%",
        ],
        "narrative": narrative,
    }


# ── Q9: Health ──

def analyze_q9_health(sinlaku, pcm):
    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg = x.get("region", "") or "Unknown"
        sg = x.get("sub_group", "") or "Unknown"
        mo = x.get("main_outer", "") or "Unknown"

        ha = str(x.get("health_access", "")).strip().lower()
        ps = str(x.get("psycho", "")).strip().lower()
        med = str(x.get("medicines", "")).strip().lower()

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {
                    "n": 0, "health_yes": 0, "health_no": 0,
                    "psycho_yes": 0, "psycho_no": 0,
                    "meds_available": 0, "meds_limited": 0, "meds_not": 0,
                }
            grp[group_val]["n"] += 1
            if ha == "yes":
                grp[group_val]["health_yes"] += 1
            elif ha == "no":
                grp[group_val]["health_no"] += 1
            if ps == "yes":
                grp[group_val]["psycho_yes"] += 1
            elif ps == "no":
                grp[group_val]["psycho_no"] += 1
            if med == "not available":
                grp[group_val]["meds_not"] += 1
            elif "limited" in med:
                grp[group_val]["meds_limited"] += 1
            elif med in ("yes", "available"):
                grp[group_val]["meds_available"] += 1

    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, **d}
            row["pct_no_health"] = round(
                d["health_no"] / d["n"] * 100, 1) if d["n"] else 0
            row["pct_no_meds"] = round(
                d["meds_not"] / d["n"] * 100, 1) if d["n"] else 0
            rows.append(row)
        result[level_key] = rows

    narrative = []
    muni = result["municipality"]
    no_health = [r for r in muni if r["health_no"] > 0]
    if no_health:
        narrative.append(
            f"**{len(no_health)} municipalities** report no access to "
            f"health services."
        )
    no_meds = [r for r in muni if r["meds_not"] > 0]
    if no_meds:
        narrative.append(
            f"Medicines unavailable in **{len(no_meds)} municipalities**."
        )

    return {
        "title": "Section 9: Health Services",
        "description": (
            "Access to health services, psycho-social support, and "
            "medicine availability."
        ),
        "levels": result,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Health Yes",
                             "Health No", "Psycho Yes", "Psycho No",
                             "Meds Avail.", "Meds Not", "% No Health"],
            "region": ["Region", "Assess.", "Health Yes",
                       "Health No", "Psycho Yes", "Psycho No",
                       "Meds Avail.", "Meds Not", "% No Health"],
            "sub_group": ["Sub-group", "Assess.", "Health Yes",
                          "Health No", "Psycho Yes", "Psycho No",
                          "Meds Avail.", "Meds Not", "% No Health"],
            "island_type": ["Inner/Outer", "Assess.", "Health Yes",
                            "Health No", "Psycho Yes", "Psycho No",
                            "Meds Avail.", "Meds Not", "% No Health"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["health_yes"], r["health_no"],
            r["psycho_yes"], r["psycho_no"],
            r["meds_available"], r["meds_not"],
            f"{r['pct_no_health']:.0f}%",
        ],
        "narrative": narrative,
    }


# ── Q10: Environmental Damage ──

def analyze_q10_environment(sinlaku, pcm):
    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg = x.get("region", "") or "Unknown"
        sg = x.get("sub_group", "") or "Unknown"
        mo = x.get("main_outer", "") or "Unknown"

        aq = str(x.get("env_aquaculture", "")).strip().lower()
        fr = str(x.get("env_forest", "")).strip().lower()

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {
                    "n": 0, "aqua_yes": 0, "aqua_no": 0,
                    "forest_yes": 0, "forest_no": 0,
                }
            grp[group_val]["n"] += 1
            if aq == "yes":
                grp[group_val]["aqua_yes"] += 1
            elif aq == "no":
                grp[group_val]["aqua_no"] += 1
            if fr == "yes":
                grp[group_val]["forest_yes"] += 1
            elif fr == "no":
                grp[group_val]["forest_no"] += 1

    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, **d}
            row["pct_aqua"] = round(
                d["aqua_yes"] / d["n"] * 100, 1) if d["n"] else 0
            row["pct_forest"] = round(
                d["forest_yes"] / d["n"] * 100, 1) if d["n"] else 0
            rows.append(row)
        result[level_key] = rows

    narrative = []
    muni = result["municipality"]
    aqua = [r for r in muni if r["aqua_yes"] > 0]
    forest = [r for r in muni if r["forest_yes"] > 0]
    if aqua:
        narrative.append(
            f"Aquaculture damage reported in **{len(aqua)} municipalities**."
        )
    if forest:
        narrative.append(
            f"Forest degradation reported in **{len(forest)} municipalities**."
        )

    return {
        "title": "Section 10: Environmental Damage",
        "description": (
            "Aquaculture facility damage and forest degradation or landslides."
        ),
        "levels": result,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Aquaculture Yes",
                             "Aquaculture No", "Forest Yes", "Forest No",
                             "% Aquaculture", "% Forest"],
            "region": ["Region", "Assess.", "Aquaculture Yes",
                       "Aquaculture No", "Forest Yes", "Forest No",
                       "% Aquaculture", "% Forest"],
            "sub_group": ["Sub-group", "Assess.", "Aquaculture Yes",
                          "Aquaculture No", "Forest Yes", "Forest No",
                          "% Aquaculture", "% Forest"],
            "island_type": ["Inner/Outer", "Assess.", "Aquaculture Yes",
                            "Aquaculture No", "Forest Yes", "Forest No",
                            "% Aquaculture", "% Forest"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["aqua_yes"], r["aqua_no"],
            r["forest_yes"], r["forest_no"],
            f"{r['pct_aqua']:.0f}%",
            f"{r['pct_forest']:.0f}%",
        ],
        "narrative": narrative,
    }


# ── Q11: Security ──

def analyze_q11_security(sinlaku, pcm):
    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    CONCERN_MAP = {
        "not secure": "Not Secure",
        "few issues": "Few Issues",
        "major issues": "Major Issues",
        "none": "None",
    }

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg = x.get("region", "") or "Unknown"
        sg = x.get("sub_group", "") or "Unknown"
        mo = x.get("main_outer", "") or "Unknown"

        sc = str(x.get("security_concern", "")).strip().lower()
        pa = str(x.get("pwd_access", "")).strip().lower()

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {
                    "n": 0,
                    "secure": 0, "few_issues": 0, "major_issues": 0,
                    "not_secure": 0,
                    "pwd_yes": 0, "pwd_no": 0, "pwd_limited": 0,
                }
            grp[group_val]["n"] += 1
            if sc == "not secure":
                grp[group_val]["not_secure"] += 1
            elif sc == "major issues":
                grp[group_val]["major_issues"] += 1
            elif sc == "few issues":
                grp[group_val]["few_issues"] += 1
            elif sc == "none":
                grp[group_val]["secure"] += 1

            if pa == "yes":
                grp[group_val]["pwd_yes"] += 1
            elif pa == "no":
                grp[group_val]["pwd_no"] += 1
            elif pa == "limited":
                grp[group_val]["pwd_limited"] += 1

    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, **d}
            row["pct_major"] = round(
                (d["major_issues"] + d["not_secure"]) / d["n"] * 100, 1
            ) if d["n"] else 0
            row["pct_pwd_no"] = round(
                d["pwd_no"] / d["n"] * 100, 1) if d["n"] else 0
            rows.append(row)
        result[level_key] = rows

    narrative = []
    muni = result["municipality"]
    major = [r for r in muni if r["major_issues"] + r["not_secure"] > 0]
    if major:
        narrative.append(
            f"**{len(major)} municipalities** report major security issues "
            f"or not secure conditions."
        )
    pwd_no = [r for r in muni if r["pwd_no"] > 0]
    if pwd_no:
        narrative.append(
            f"PWD lack safe access to services in **{len(pwd_no)} municipalities**."
        )

    return {
        "title": "Section 11: Security Concerns",
        "description": (
            "Safety and security concerns, and whether persons with "
            "disabilities have safe access to services."
        ),
        "levels": result,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Secure", "Few Issues",
                             "Major Issues", "Not Secure",
                             "PWD Yes", "PWD No", "% Major+"],
            "region": ["Region", "Assess.", "Secure", "Few Issues",
                       "Major Issues", "Not Secure",
                       "PWD Yes", "PWD No", "% Major+"],
            "sub_group": ["Sub-group", "Assess.", "Secure", "Few Issues",
                          "Major Issues", "Not Secure",
                          "PWD Yes", "PWD No", "% Major+"],
            "island_type": ["Inner/Outer", "Assess.", "Secure", "Few Issues",
                            "Major Issues", "Not Secure",
                            "PWD Yes", "PWD No", "% Major+"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["secure"], r["few_issues"],
            r["major_issues"], r["not_secure"],
            r["pwd_yes"], r["pwd_no"],
            f"{r['pct_major']:.0f}%",
        ],
        "narrative": narrative,
    }


# ── Q12: Overall Coping ──

def analyze_q12_coping(sinlaku, pcm):
    levels = {
        "municipality": {},
        "region": {},
        "sub_group": {},
        "island_type": {},
    }

    COPING_MAP = {"strong": 1, "moderate": 2, "weak": 3}

    for x in sinlaku:
        m = x.get("official") or x.get("municipality", "")
        rg = x.get("region", "") or "Unknown"
        sg = x.get("sub_group", "") or "Unknown"
        mo = x.get("main_outer", "") or "Unknown"

        cop = str(x.get("coping", "")).strip().lower()

        for level_key, group_val in [
            ("municipality", m), ("region", rg),
            ("sub_group", sg), ("island_type", mo),
        ]:
            grp = levels[level_key]
            if group_val not in grp:
                grp[group_val] = {
                    "n": 0, "strong": 0, "moderate": 0, "weak": 0,
                }
            grp[group_val]["n"] += 1
            if cop in COPING_MAP:
                grp[group_val][cop] += 1

    result = {}
    for level_key, grp in levels.items():
        rows = []
        for name, d in sorted(grp.items()):
            row = {"name": name, **d}
            row["pct_weak"] = round(
                d["weak"] / d["n"] * 100, 1) if d["n"] else 0
            rows.append(row)
        result[level_key] = rows

    narrative = []
    muni = result["municipality"]
    weak = [r for r in muni if r["weak"] > 0]
    if weak:
        narrative.append(
            f"**{len(weak)} municipalities** report weak coping capacity."
        )

    return {
        "title": "Section 12: Overall Coping",
        "description": (
            "Self-assessed overall coping capacity of affected communities."
        ),
        "levels": result,
        "headers": {
            "municipality": ["Municipality", "Assess.", "Strong",
                             "Moderate", "Weak", "% Weak"],
            "region": ["Region", "Assess.", "Strong",
                       "Moderate", "Weak", "% Weak"],
            "sub_group": ["Sub-group", "Assess.", "Strong",
                          "Moderate", "Weak", "% Weak"],
            "island_type": ["Inner/Outer", "Assess.", "Strong",
                            "Moderate", "Weak", "% Weak"],
        },
        "row_fn": lambda r: [
            r["name"], r["n"],
            r["strong"], r["moderate"], r["weak"],
            f"{r['pct_weak']:.0f}%",
        ],
        "narrative": narrative,
    }
