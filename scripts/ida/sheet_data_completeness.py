"""Sheet: Data Completeness — comprehensive municipality × questionnaire theme matrix.

Maps every COD-AB municipality against each IDA questionnaire section to show
which themes have data (responded) vs gaps (blank/missing) per location.

Themes derived from the IDA questionnaire structure:
  General, Q1 Access, Q2 Communications, Q3 Demographics, Q4 WASH,
  Q5 Infrastructure, Q6 Shelter, Q7 Agriculture/Food, Q8 Education,
  Q9 Health, Q10 Environment, Q11 Security, Housing, Casualties/Displacement.
"""

import csv
from collections import defaultdict
from pathlib import Path

from openpyxl.chart import Reference
from openpyxl.styles import Alignment

from .core import (
    BASE, TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    HDR_FONT, HDR_FILL, BLU_FILL, GRY_FILL,
    RED_FILL, YEL_FILL, GRN_FILL, ORG_FILL, THIN, si,
    hdr_row, auto_w, add_pie,
)

POP_PATH = BASE / "data" / "boundaries" / "fsm" / "fsm_population_adm2.csv"

# ── Questionnaire theme definitions ──
# Each theme maps to the IDA record keys that indicate data was collected.
# A theme is "responded" for a record if ANY of its fields has a non-empty value.

THEMES = [
    ("General",
     ["state", "municipality", "village", "date", "reporter", "lat", "lon"]),
    ("Q1 Access",
     ["access_road", "access_boat", "access_air", "access_foot",
      "access_comment"]),
    ("Q2 Comms",
     ["comm_radio", "comm_phone", "comm_internet", "comm_satellite",
      "comm_other", "comm_comment"]),
    ("Q3 Demographics",
     ["hh", "pop", "female", "male",
      "f_child", "f_adolescent", "f_adult", "f_elderly",
      "m_child", "m_adolescent", "m_adult", "m_elderly",
      "wellbeing_concern", "pregnant_bf",
      "pwd_blind_deaf", "pwd_immobile", "pwd_other"]),
    ("Q4 WASH",
     ["water_safe", "water_cook", "soap",
      "ws_shallow", "ws_deep", "ws_river", "ws_piped", "ws_tank",
      "sw_ok", "sw_minor", "sw_major", "sw_destroyed",
      "dw_ok", "dw_minor", "dw_major", "dw_destroyed",
      "water_drink_enough", "water_cook_enough",
      "wt_boiling", "wt_no_treatment", "wash_comment"]),
    ("Q5 Infrastructure",
     ["school_ok", "school_minor", "school_major", "school_destroyed",
      "govt_ok", "govt_minor", "govt_major", "govt_destroyed",
      "health_ok", "health_minor", "health_major", "health_destroyed",
      "power_ok", "power_minor", "power_major", "power_destroyed",
      "community_ok", "community_minor", "community_major",
      "community_destroyed",
      "church_ok", "church_minor", "church_major", "church_destroyed",
      "infra_comment"]),
    ("Q6 Shelter",
     ["shelter_schools_n", "shelter_churches_n", "shelter_other_n",
      "shelter_comment"]),
    ("Q7 Agri/Food",
     ["ag_banana", "ag_breadfruit", "ag_coconut", "ag_taro",
      "ag_cassava", "ag_livestock", "ag_comment", "food_dur"]),
    ("Q8 Education",
     ["school_access", "edu_safe_resume", "edu_resume_details",
      "edu_comment"]),
    ("Q9 Health",
     ["health_access", "psycho", "medicines"]),
    ("Q10 Environment",
     ["env_aquaculture", "env_forest", "env_other", "env_comment"]),
    ("Q11 Security",
     ["security_concern", "pwd_access", "security_comment", "coping"]),
    ("Housing",
     ["h_ok", "h_minor", "h_major", "h_destroyed"]),
    ("Casualties",
     ["dead", "injured", "missing", "sick",
      "disp_hh", "disp_pop", "disp_f", "disp_m"]),
]

THEME_NAMES = [t[0] for t in THEMES]


def _load_codab():
    """Load all FSM municipalities from COD-AB population CSV."""
    munis = []
    with open(POP_PATH, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            munis.append({
                "pcode": row["adm2_Pcode"].strip(),
                "name": row["adm2_Name"].strip(),
                "state_pcode": row["adm1_Pcode"].strip(),
                "state": row["adm1Name"].strip(),
                "main_outer": row["Main_Outer"].strip(),
                "region": row.get("Region", "").strip(),
                "pop": si(row["T_TL"]),
            })
    return munis


def _has_value(v):
    """True if field has a non-empty, non-zero meaningful response."""
    if v is None:
        return False
    s = str(v).strip()
    return s != "" and s != "0" and s.lower() not in ("n/a", "na", "none", "-")


def _theme_responded(rec, fields):
    """Check if a record has meaningful data for at least one field in a theme."""
    return any(_has_value(rec.get(f)) for f in fields)


def _theme_field_count(rec, fields):
    """Count how many fields in a theme have meaningful data."""
    return sum(1 for f in fields if _has_value(rec.get(f)))


def _match_muni(ida_name, codab_name):
    """Fuzzy match IDA municipality name to COD-AB name."""
    a = ida_name.lower().strip()
    b = codab_name.lower().strip()
    return a == b or a in b or b in a


def completeness_data(sinlaku, pcm):
    """Compute completeness data for reuse by GIS and report modules.

    Returns dict with keys: codab, codab_ida, theme_summary, field_summary.
    """
    codab = _load_codab()

    # Group sinlaku records by municipality
    muni_recs = defaultdict(list)
    for r in sinlaku:
        muni = (r.get("official") or r["municipality"]).strip()
        muni_recs[muni].append(r)

    # Map COD-AB municipalities to IDA record lists
    codab_ida = {}
    for m in codab:
        matched = []
        for ida_name, rec_list in muni_recs.items():
            if _match_muni(ida_name, m["name"]):
                matched.extend(rec_list)
        codab_ida[m["pcode"]] = matched

    # Theme summary (across all sinlaku)
    theme_summary = []
    for theme_name, fields in THEMES:
        n_fields = len(fields)
        n_responded = sum(1 for r in sinlaku
                          if _theme_responded(r, fields))
        resp_pct = (n_responded / len(sinlaku) * 100) if sinlaku else 0
        field_counts = [_theme_field_count(r, fields) for r in sinlaku]
        avg_fields = (sum(field_counts) / len(field_counts)
                      if field_counts else 0)
        avg_fill_pct = (avg_fields / n_fields * 100) if n_fields else 0
        theme_summary.append({
            "theme": theme_name,
            "n_fields": n_fields,
            "n_responded": n_responded,
            "n_total": len(sinlaku),
            "response_pct": resp_pct,
            "avg_fields": avg_fields,
            "avg_fill_pct": avg_fill_pct,
        })

    # Per-field summary
    field_summary = []
    for theme_name, fields in THEMES:
        for field in fields:
            n_with = sum(1 for r in sinlaku if _has_value(r.get(field)))
            pct = (n_with / len(sinlaku) * 100) if sinlaku else 0
            field_summary.append({
                "theme": theme_name,
                "field": field,
                "n_with": n_with,
                "n_total": len(sinlaku),
                "pct": pct,
            })

    # Per-municipality theme scores
    muni_theme_scores = {}
    for m in codab:
        rec_list = codab_ida.get(m["pcode"], [])
        n = len(rec_list)
        scores = {}
        for theme_name, fields in THEMES:
            if n == 0:
                scores[theme_name] = None
            else:
                responded = sum(1 for r in rec_list
                                if _theme_responded(r, fields))
                scores[theme_name] = responded / n * 100
        valid = [v for v in scores.values() if v is not None]
        scores["_overall"] = (sum(valid) / len(valid)) if valid else None
        scores["_n"] = n
        muni_theme_scores[m["pcode"]] = scores

    return {
        "codab": codab,
        "codab_ida": codab_ida,
        "theme_summary": theme_summary,
        "field_summary": field_summary,
        "muni_theme_scores": muni_theme_scores,
        "themes": THEMES,
        "theme_names": THEME_NAMES,
    }


def write(wb, recs, sinlaku):
    """Write comprehensive Data Completeness sheet.

    Four sections:
      1. State-level coverage summary
      2. Municipality × Theme completeness matrix
      3. Theme-level field completeness summary
      4. Individual field completeness detail
    """
    ws = wb.create_sheet("Data Completeness")
    ws.sheet_properties.tabColor = "4472C4"

    cd = completeness_data(sinlaku, None)
    codab = cd["codab"]
    codab_ida = cd["codab_ida"]
    muni_scores = cd["muni_theme_scores"]

    # ══════════════════════════════════════════════════════════════
    # SECTION 1: State-level coverage summary
    # ══════════════════════════════════════════════════════════════
    ws.cell(1, 1,
            "Data Completeness & Coverage — IDA Questionnaire Themes"
            ).font = TITLE_FONT

    ws.cell(3, 1, "1. State-Level Coverage Summary").font = SUB_FONT
    state_headers = [
        "State", "COD-AB Municipalities", "With IDA Data",
        "Without IDA Data", "Coverage %", "Sinlaku Records",
        "COD-AB Population",
    ]
    hdr_row(ws, state_headers, row=4)

    ri = 5
    for state in ["Chuuk", "Yap", "Pohnpei", "Kosrae"]:
        state_munis = [m for m in codab if m["state"] == state]
        total = len(state_munis)
        covered = sum(1 for m in state_munis if codab_ida.get(m["pcode"]))
        gap = total - covered
        pct = (covered / total * 100) if total else 0
        n_recs = sum(len(codab_ida.get(m["pcode"], []))
                     for m in state_munis)
        pop = sum(m["pop"] or 0 for m in state_munis)

        vals = [state, total, covered, gap, f"{pct:.0f}%", n_recs, pop]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
        ws.cell(ri, 5).fill = GRN_FILL if pct >= 50 else (
            YEL_FILL if pct > 0 else RED_FILL)
        ri += 1

    # Totals
    all_total = len(codab)
    all_covered = sum(1 for m in codab if codab_ida.get(m["pcode"]))
    all_gap = all_total - all_covered
    all_pct = (all_covered / all_total * 100) if all_total else 0
    all_recs = len(sinlaku)
    all_pop = sum(m["pop"] or 0 for m in codab)
    for ci, v in enumerate(["TOTAL (FSM)", all_total, all_covered, all_gap,
                             f"{all_pct:.0f}%", all_recs, all_pop], 1):
        c = ws.cell(ri, ci, v)
        c.font = D_BOLD
        c.border = THIN
    ri += 1

    # Pie chart
    pie_r = ri + 1
    ws.cell(pie_r, 1, "Coverage").font = HDR_FONT
    ws.cell(pie_r, 1).fill = HDR_FILL
    ws.cell(pie_r, 2, "Municipalities").font = HDR_FONT
    ws.cell(pie_r, 2).fill = HDR_FILL
    ws.cell(pie_r + 1, 1, "With IDA Data")
    ws.cell(pie_r + 1, 2, all_covered)
    ws.cell(pie_r + 2, 1, "No IDA Data")
    ws.cell(pie_r + 2, 2, all_gap)
    add_pie(ws, f"D{pie_r}",
            "IDA Coverage — All FSM Municipalities",
            Reference(ws, min_col=1, min_row=pie_r + 1, max_row=pie_r + 2),
            Reference(ws, min_col=2, min_row=pie_r, max_row=pie_r + 2))
    ri = pie_r + 5

    # ══════════════════════════════════════════════════════════════
    # SECTION 2: Municipality × Theme completeness matrix
    # ══════════════════════════════════════════════════════════════
    ri += 1
    ws.cell(ri, 1,
            "2. Municipality × Questionnaire Theme Completeness"
            ).font = SUB_FONT
    ri += 1
    ws.cell(ri, 1,
            "Each cell shows: records with data / total records. "
            "Green = 100%, Yellow = partial, Red = 0%, Grey = no IDA records."
            ).font = D_FONT
    ri += 1

    # Header row
    matrix_headers = [
        "State", "P-code", "Municipality", "Main/Outer",
        "Pop (2024)", "IDA Recs",
    ] + THEME_NAMES + ["Overall %"]
    hdr_row(ws, matrix_headers, row=ri)
    # Rotate theme headers
    for ci in range(7, 7 + len(THEME_NAMES)):
        ws.cell(ri, ci).alignment = Alignment(
            text_rotation=90, horizontal="center", wrap_text=False)
    ri += 1

    for m in codab:
        rec_list = codab_ida.get(m["pcode"], [])
        n = len(rec_list)
        scores = muni_scores[m["pcode"]]

        vals = [m["state"], m["pcode"], m["name"], m["main_outer"],
                m["pop"], n]

        for theme_name, fields in THEMES:
            if n == 0:
                vals.append("–")
            else:
                responded = sum(1 for r in rec_list
                                if _theme_responded(r, fields))
                vals.append(f"{responded}/{n}")

        overall = scores["_overall"]
        vals.append(f"{overall:.0f}%" if overall is not None else "–")

        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(horizontal="center")

        # Colour theme cells
        for ti, tn in enumerate(THEME_NAMES):
            ci = 7 + ti
            score = scores.get(tn)
            if score is None:
                ws.cell(ri, ci).fill = GRY_FILL
            elif score >= 100:
                ws.cell(ri, ci).fill = GRN_FILL
            elif score > 0:
                ws.cell(ri, ci).fill = YEL_FILL
            else:
                ws.cell(ri, ci).fill = RED_FILL

        # Colour overall
        ov_ci = 7 + len(THEME_NAMES)
        if overall is None:
            ws.cell(ri, ov_ci).fill = GRY_FILL
        elif overall >= 80:
            ws.cell(ri, ov_ci).fill = GRN_FILL
        elif overall >= 40:
            ws.cell(ri, ov_ci).fill = YEL_FILL
        else:
            ws.cell(ri, ov_ci).fill = RED_FILL

        ri += 1

    # ══════════════════════════════════════════════════════════════
    # SECTION 3: Theme-level field completeness
    # ══════════════════════════════════════════════════════════════
    ri += 2
    ws.cell(ri, 1,
            "3. Theme-Level Field Completeness (all Sinlaku records)"
            ).font = SUB_FONT
    ri += 1
    ws.cell(ri, 1,
            f"Shows response rates across all {len(sinlaku)} "
            "Sinlaku records by questionnaire theme."
            ).font = D_FONT
    ri += 1

    field_headers = [
        "Theme", "Fields in Theme", "Records with ≥1 Field",
        "Response Rate %", "Avg Fields Completed / Record",
        "Avg Field Fill %",
    ]
    hdr_row(ws, field_headers, row=ri)
    ri += 1

    for ts in cd["theme_summary"]:
        vals = [
            ts["theme"], ts["n_fields"], ts["n_responded"],
            f"{ts['response_pct']:.0f}%",
            f"{ts['avg_fields']:.1f} / {ts['n_fields']}",
            f"{ts['avg_fill_pct']:.0f}%",
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
        if ts["response_pct"] >= 80:
            ws.cell(ri, 4).fill = GRN_FILL
        elif ts["response_pct"] >= 40:
            ws.cell(ri, 4).fill = YEL_FILL
        else:
            ws.cell(ri, 4).fill = RED_FILL
        if ts["avg_fill_pct"] >= 60:
            ws.cell(ri, 6).fill = GRN_FILL
        elif ts["avg_fill_pct"] >= 30:
            ws.cell(ri, 6).fill = YEL_FILL
        else:
            ws.cell(ri, 6).fill = RED_FILL
        ri += 1

    # ══════════════════════════════════════════════════════════════
    # SECTION 4: Individual field completeness detail
    # ══════════════════════════════════════════════════════════════
    ri += 2
    ws.cell(ri, 1, "4. Individual Field Completeness").font = SUB_FONT
    ri += 1

    det_headers = ["Theme", "Field Name", "Records with Data",
                   "Total Records", "Completeness %"]
    hdr_row(ws, det_headers, row=ri)
    ri += 1

    for fs in cd["field_summary"]:
        vals = [fs["theme"], fs["field"], fs["n_with"],
                fs["n_total"], f"{fs['pct']:.0f}%"]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
        if fs["pct"] >= 80:
            ws.cell(ri, 5).fill = GRN_FILL
        elif fs["pct"] >= 40:
            ws.cell(ri, 5).fill = YEL_FILL
        elif fs["pct"] > 0:
            ws.cell(ri, 5).fill = ORG_FILL
        else:
            ws.cell(ri, 5).fill = RED_FILL
        ri += 1

    # ══════════════════════════════════════════════════════════════
    # SECTION 5: Notes
    # ══════════════════════════════════════════════════════════════
    ri += 2
    ws.cell(ri, 1, "Notes:").font = D_BOLD
    ri += 1
    notes = [
        "• Coverage based on IDA records tagged as 'Sinlaku' disaster.",
        "• COD-AB source: fsm_population_adm2.csv (2024 est from COD-PS; 2023 Census from stats.gov.fm).",
        "• Theme mapping follows IDA questionnaire sections Q1–Q11 plus "
        "Housing and Casualties.",
        "• Green = ≥80% completeness, Yellow = 40–79%, "
        "Orange = 1–39%, Red = 0%.",
        "• Grey = no IDA records for that municipality.",
        "• Yap Sinlaku records (2) are from outer islands only "
        "(Lamotrek, Satawal).",
        "• Chuuk is the primary affected state with greatest IDA coverage.",
        "• 'Responded' means at least one field in the theme "
        "has a non-empty value.",
    ]
    for note in notes:
        ws.cell(ri, 1, note).font = D_FONT
        ri += 1

    auto_w(ws, len(matrix_headers))
