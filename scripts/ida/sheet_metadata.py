"""Sheet 13: Metadata & Methodology — data source, limitations, sheet descriptions."""

import os
from datetime import datetime
from pathlib import Path

from openpyxl.styles import Alignment

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, DOWNLOAD_TS,
)


def _download_ts_label():
    """Return a human-readable download timestamp string."""
    if DOWNLOAD_TS is not None:
        return DOWNLOAD_TS.strftime("%Y-%m-%d %H:%M %Z")
    # Fall back to .env tracking variable
    env_ts = os.getenv("KOBO_FSM_LAST_DOWNLOAD", "")
    if env_ts:
        return env_ts
    return "manual export (timestamp not tracked)"

_WRAP = Alignment(wrap_text=True, vertical="top")
_WRAP_LABEL = Alignment(wrap_text=True, vertical="top")
_ROW_HT_SINGLE = 30
_ROW_HT_MULTI = 60
_ROW_HT_LONG = 90


def _write_pair(ws, ri, label, text, *, merge=True, row_ht=_ROW_HT_MULTI):
    """Write a label/value pair with consistent wrap-text formatting."""
    c_label = ws.cell(ri, 1, label)
    c_label.font = D_BOLD
    c_label.alignment = _WRAP_LABEL
    c_val = ws.cell(ri, 2, text)
    c_val.font = D_FONT
    c_val.alignment = _WRAP
    if merge:
        ws.merge_cells(
            start_row=ri, start_column=2, end_row=ri, end_column=4)
    ws.row_dimensions[ri].height = row_ht


def _write_bullet(ws, ri, text, *, row_ht=_ROW_HT_MULTI):
    """Write a bullet-pointed line with wrap-text."""
    ws.cell(ri, 1, "\u2022").font = D_BOLD
    c = ws.cell(ri, 2, text)
    c.font = D_FONT
    c.alignment = _WRAP
    ws.merge_cells(
        start_row=ri, start_column=2, end_row=ri, end_column=4)
    ws.row_dimensions[ri].height = row_ht


def write(wb, sinlaku, pcm, covered):
    ws = wb.create_sheet("Metadata & Methodology")
    ws.sheet_properties.tabColor = "808080"
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 40
    ws.column_dimensions["D"].width = 40

    ri = 1
    ws.cell(ri, 1, "Metadata & Methodology").font = TITLE_FONT
    ri += 2

    # ── DATA SOURCE ─────────────────────────────────────────────
    ws.cell(ri, 1, "DATA SOURCE").font = SUB_FONT
    ri += 1
    meta_items = [
        ("Tool",
         "IOM KoBo Toolbox — Initial Damage Assessment (IDA). "
         "This is the mobile data-collection platform used by field "
         "assessors to record damage observations in each municipality.",
         _ROW_HT_MULTI),
        ("Form",
         "IDA — Federated States of Micronesia. "
         "A standardised questionnaire covering housing damage, "
         "population, displacement, WASH, food security, and health.",
         _ROW_HT_MULTI),
        ("Data downloaded",
         _download_ts_label(),
         _ROW_HT_SINGLE),
        ("Analysis date", f"{datetime.now():%Y-%m-%d %H:%M}",
         _ROW_HT_SINGLE),
        ("Sinlaku records",
         f"{len(sinlaku)} records — Chuuk State, "
         f"assessment date on or after 2026-04-08. "
         "Each record represents one field assessment visit to "
         "a community or village within a municipality.",
         _ROW_HT_MULTI),
        ("P-code reference",
         "COD-AB FSM Admin Level 2 — 40 Chuuk municipalities. "
         "P-codes (place codes) are standard geographic identifiers "
         "assigned by OCHA so that every municipality has a unique, "
         "consistent code (e.g. FM205 = Fefen).",
         _ROW_HT_MULTI),
        ("Severity phases",
         "JIAF severity scale (1–5). 3-tier priority: "
         "(1) IDA field-verified (39 municipalities), "
         "(2) Satellite imagery where no IDA, "
         "(3) SDR secondary data as fallback (1 municipality: Nema). "
         "Phase 1 = Minimal, Phase 2 = Stressed, Phase 3 = Crisis, "
         "Phase 4 = Emergency, Phase 5 = Catastrophe.",
         _ROW_HT_MULTI),
    ]
    for label, text, ht in meta_items:
        _write_pair(ws, ri, label, text, row_ht=ht)
        ri += 1

    # ── METHODOLOGY ─────────────────────────────────────────────
    ri += 1
    ws.cell(ri, 1, "METHODOLOGY").font = SUB_FONT
    ri += 1
    method_items = [
        ("Categorisation",
         "Each IDA record is placed into one of three groups:\n"
         "  • 'Sinlaku' — the record is from Chuuk State and the "
         "assessment date is on or after 8 April 2026 (the date "
         "Typhoon Sinlaku made impact).\n"
         "  • 'Training/Test' — the date falls in 2025, meaning it "
         "was a practice submission before the real event.\n"
         "  • 'Other Event' — everything else (other locations or "
         "dates not related to Sinlaku).\n"
         "Only 'Sinlaku' records are used in the analysis sheets.",
         _ROW_HT_LONG),

        ("P-code matching",
         "Municipality names typed by field assessors are matched "
         "to the official list of 40 Chuuk municipality names "
         "(COD-AB). Matching is done in three steps:\n"
         "  1. Exact match — the typed name is identical.\n"
         "  2. Alias match — a known alternative spelling is used.\n"
         "  3. Fuzzy match — the beginning of the name matches "
         "(prefix). Fuzzy matches are flagged in the Data Quality "
         "sheet for an analyst to verify.",
         _ROW_HT_LONG),

        ("Quality flags",
         "The system runs over 15 automated checks on every record "
         "and flags potential issues. Examples include:\n"
         "  • Duplicate detection (same municipality + village + date)\n"
         "  • GPS coordinates outside Chuuk's geographic area\n"
         "  • Population numbers that don't add up (e.g. male + "
         "female ≠ total)\n"
         "  • Displaced people exceeding total population\n"
         "  • More houses reported than 3× the number of households\n"
         "  • Missing key fields (population, houses)\n"
         "  • Only one record for a municipality (less reliable)\n"
         "Flagged records are NOT removed — they appear in the "
         "Data Quality sheet for manual review.",
         _ROW_HT_LONG + 30),

        ("Deduplication\n(duplicate removal)",
         "Sometimes the same damage observation is submitted more "
         "than once (e.g. data entry error, re-submission). The "
         "system compares every pair of records within the same "
         "municipality using five signals:\n\n"
         "  1. GPS proximity (weight 30%) — are the two GPS points "
         "within 100 metres of each other?\n"
         "  2. Assessment date (10%) — were they submitted on the "
         "same day?\n"
         "  3. Village name (15%) — are the village names similar?\n"
         "  4. Numeric fields (25%) — do 10 key numbers (population, "
         "houses, displaced, etc.) match exactly?\n"
         "  5. Reporter identity (20%) — was the same person "
         "the submitter?\n\n"
         "Each signal contributes a weighted score from 0 to 1. "
         "If the combined score is 0.60 or higher the pair is "
         "considered a duplicate.\n\n"
         "HOW DUPLICATES ARE HANDLED:\n"
         "  • The FIRST record (the original) is KEPT.\n"
         "  • The SECOND record (the duplicate) is EXCLUDED from "
         "all summary totals — Dashboard, Housing Analysis, "
         "Satellite Comparison, Severity Derivation, and every "
         "other aggregated sheet.\n"
         "  • BOTH records remain visible in 'IDA All Data' and "
         "'Data Quality' so an analyst can review the decision "
         "and override it if needed.\n"
         "  • The duplicate's match score and the reasons it was "
         "flagged are preserved for full transparency.\n\n"
         "All weights and thresholds can be adjusted in "
         "config/ida_severity_policy.json.",
         _ROW_HT_LONG + 90),

        ("Temporal clustering",
         "If three or more IDA records for the same municipality "
         "were all submitted within a 24-hour window, they are "
         "flagged as a 'temporal cluster'. This is not necessarily "
         "an error — it may simply mean a team did a batch of "
         "assessments on the same day — but it is worth checking "
         "in case some are duplicates.",
         _ROW_HT_LONG),

        ("Cross-municipality GPS",
         "If two records are assigned to different municipalities "
         "but their GPS coordinates are less than 50 metres apart, "
         "a flag is raised. This usually means one of them was "
         "assigned to the wrong municipality. The flag appears in "
         "the Data Quality sheet.",
         _ROW_HT_LONG),

        ("Aggregation",
         "After duplicates are removed, the remaining records for "
         "each municipality are combined (summed) to produce the "
         "totals shown in the Dashboard, Housing Analysis, and "
         "other summary sheets. Totals include:\n"
         "  • Housing breakdown — OK, Minor damage, Major damage, "
         "Destroyed\n"
         "  • Population and household counts\n"
         "  • Displacement figures\n"
         "  • Casualty counts (dead, injured, missing)",
         _ROW_HT_LONG),

        ("Satellite triangulation",
         "Two satellite sources are used for triangulation:\n\n"
         "1. Copernicus EMS (EMSR872): Post-event damage assessment "
         "via photo-interpretation. Covers more islands in less detail. "
         "Classification: Destroyed, Damaged, Possibly Damaged.\n\n"
         "2. WFP / Vantor AI (30cm): Zero-shot AI damage classification. "
         "More detail but fewer islands. Damage Score 0-1; "
         "Likely Damaged >=0.70, Possibly Damaged 0.50-0.70, "
         "Undamaged <0.50. WFP data closely maps to OpenStreetMap "
         "building footprints.\n\n"
         "Both sources are spatially joined to ADM2 boundaries and "
         "compared with IDA field reports in the Satellite Comparison "
         "and Satellite Tri-Comparison sheets.",
         _ROW_HT_LONG + 60),

        ("Divergence flag",
         "In the Satellite Comparison sheet, a municipality is "
         "marked 'DIVERGENT' when the number of destroyed structures "
         "reported by IDA and the number reported by satellite "
         "imagery differ by more than 3 times (e.g. IDA says 5 "
         "destroyed but satellite says 20, or vice versa).\n\n"
         "This does NOT mean either source is wrong. Common reasons "
         "for differences include:\n"
         "  a) IDA counts damage per household, satellite counts "
         "individual buildings — one household may have several "
         "structures.\n"
         "  b) Satellite may miss damage hidden under trees or "
         "cloud cover.\n"
         "  c) The satellite image and the field visit may have "
         "been taken on different dates.\n"
         "  d) IDA may include damage that occurred before or after "
         "the satellite image was captured.\n\n"
         "Divergent municipalities should be prioritised for "
         "follow-up field verification.",
         _ROW_HT_LONG + 60),
    ]
    for label, text, ht in method_items:
        _write_pair(ws, ri, label, text, row_ht=ht)
        ri += 1

    # ── LIMITATIONS ─────────────────────────────────────────────
    ri += 1
    ws.cell(ri, 1, "LIMITATIONS").font = SUB_FONT
    ri += 1
    limitations = [
        ("This data comes from an Initial Damage Assessment (IDA). "
         "It captures early observations only and is NOT a complete "
         "picture of all damage caused by Typhoon Sinlaku.",
         _ROW_HT_MULTI),
        (f"Only {len(covered)} of {len(pcm)} Chuuk municipalities "
         "have IDA records. Municipalities without records were not "
         "visited by field assessors — this does not mean they were "
         "unaffected.",
         _ROW_HT_MULTI),
        ("Duplicate records are detected automatically and excluded "
         "from totals (see 'Deduplication' above). The original "
         "record is kept; the duplicate is excluded. Both remain "
         "visible in 'IDA All Data' and 'Data Quality' for review.",
         _ROW_HT_MULTI),
        ("Population and household figures are self-reported by "
         "local officials during the assessment. They may differ "
         "from official census numbers.",
         _ROW_HT_MULTI),
        ("Data entry errors may be present. The system flags "
         "detectable issues (see 'Quality flags' above) but cannot "
         "catch every mistake.",
         _ROW_HT_MULTI),
        ("This assessment was conducted in the immediate aftermath "
         "of Typhoon Sinlaku. Conditions on the ground may have "
         "changed since the data was collected.",
         _ROW_HT_MULTI),
        ("Agricultural damage categories (e.g. 'partially destroyed') "
         "are qualitative judgements by field reporters, not formal "
         "crop surveys.",
         _ROW_HT_MULTI),
        ("Not all municipalities provided data for every sector "
         "(WASH, food security, health). Missing data is shown as "
         "blank or zero in the relevant sheets.",
         _ROW_HT_MULTI),
        ("Satellite damage grading is based on expert interpretation "
         "of aerial photographs. It may under-count damage hidden "
         "by trees, clouds, or building features not visible from "
         "above. Approximately 7 coastal/reef structures fall "
         "outside municipality polygon boundaries and are not "
         "assigned to any municipality.",
         _ROW_HT_LONG),
        ("IDA and satellite data measure damage differently. IDA "
         "counts self-reported household-level damage; satellite "
         "counts individual structures visible in imagery. A direct "
         "one-to-one numeric comparison is not appropriate — the "
         "'Satellite Comparison' sheet is designed for side-by-side "
         "review, not arithmetic subtraction.",
         _ROW_HT_LONG),
    ]
    for text, ht in limitations:
        _write_bullet(ws, ri, text, row_ht=ht)
        ri += 1

    # ── SHEET DESCRIPTIONS ──────────────────────────────────────
    ri += 1
    ws.cell(ri, 1, "SHEET DESCRIPTIONS").font = SUB_FONT
    ri += 1
    sheets_desc = [
        ("Dashboard",
         "High-level overview: key numbers (population affected, "
         "houses destroyed, etc.), summary charts, and a municipality "
         "table showing IDA records and satellite imagery coverage."),
        ("IDA All Data - Sinlaku",
         "Every individual Sinlaku IDA record with all original "
         "fields. Includes both kept and duplicate-flagged records "
         "so analysts can see the full raw dataset."),
        ("Sinlaku Detail",
         "Same records as 'IDA All Data' but formatted with colour-"
         "coded severity phases for quick visual scanning."),
        ("Coverage",
         "Shows which of the 40 Chuuk municipalities have IDA data "
         "and which do not. Useful for identifying coverage gaps."),
        ("Data Quality",
         "Lists every automated quality flag raised across all "
         "records. Use this sheet to review flagged issues and "
         "decide whether corrections are needed."),
        ("Housing Analysis",
         "Housing damage totals by municipality: OK, Minor, Major, "
         "and Destroyed, with charts."),
        ("WASH Analysis",
         "Water, sanitation, and hygiene indicators by municipality "
         "(e.g. safe drinking water access)."),
        ("Food Security",
         "Food supply duration and agricultural disruption by "
         "municipality."),
        ("Displacement",
         "Number of displaced people by municipality with "
         "displacement rate calculations."),
        ("Health & Wellbeing",
         "Health facility access, medicine availability, casualties "
         "(dead, injured, missing)."),
        ("Cross Tabulations",
         "Pivot-style breakdowns by region and municipality for "
         "multi-dimensional analysis."),
        ("Severity Derivation",
         "Shows how each municipality's severity phase was derived "
         "from IDA field data using six weighted pillars (Housing, "
         "Displacement, WASH, Food, Health, Mortality). Presented "
         "as an analytical cross-check."),
        ("Metadata & Methodology",
         "This sheet — explains where the data comes from, how it "
         "was processed, and what the limitations are."),
        ("Satellite Comparison",
         "Side-by-side comparison of IDA field reports, "
         "Copernicus EMS, and WFP/Vantor AI satellite data per "
         "municipality. Shows IDA housing categories alongside "
         "Copernicus damage grades and WFP damage scores. "
         "Municipalities where sources disagree significantly are "
         "flagged DIVERGENT."),
        ("Sat Imagery All Data",
         "Complete list of all 413 Copernicus EMS satellite damage "
         "points: damage grade, object type, detection method, "
         "coordinates, and which municipality each point falls in."),
        ("Satellite Tri-Comparison",
         "Three-way comparison of IDA vs Copernicus vs WFP satellite "
         "data by municipality. Includes environmental damage summary "
         "(landslides, tree cover loss, transport damage). "
         "Municipalities with all three sources highlighted."),
        ("WFP Sat All Data",
         "Complete list of all 6,352 WFP/Vantor AI building-level "
         "damage points with admin hierarchy (ADM0/ADM1/ADM2), "
         "damage scores, cloud flags, coordinates, and building IDs. "
         "Colour-coded by damage grade."),
        ("Field Definitions",
         "Data dictionary. Lists every column used in this workbook "
         "with its definition, data source, and the period during "
         "which the data was collected."),
        ("Q1 Means of Access",
         "Section 1 of the IDA questionnaire — means of access to "
         "each assessed community (road, boat, air, foot). Breakdown "
         "by municipality, region, and inner/outer island with "
         "stacked bar and pie charts."),
        ("Q2 Communications",
         "Section 2 — communications channels available (radio, "
         "phone, internet, satellite). Highlights communities with "
         "no connectivity. Breakdown by municipality, region, and "
         "inner/outer island."),
        ("Q3 Demographics",
         "Section 3 — detailed demographic disaggregation: age-sex "
         "pyramid (children 0-5, adolescents 6-17, adults 18-54, "
         "elderly 55+), pregnant/breastfeeding, persons with "
         "disabilities, wellbeing concerns, displaced settlement "
         "types. Regional and inner/outer rollups."),
        ("Q4 WASH Detail",
         "Section 4 — detailed water source types (shallow well, "
         "deep well, river, piped, tank), damage per source type, "
         "water safety and duration, treatment practices. Extends "
         "the summary WASH Analysis sheet."),
        ("Q5 Infrastructure",
         "Section 5 — damage to 6 infrastructure types: schools, "
         "government buildings, health facilities, power systems, "
         "community buildings, churches. OK/minor/major/destroyed "
         "per type, by municipality and region."),
        ("Q6 Shelter",
         "Section 6 — shelter facilities used by displaced "
         "populations: schools, churches, other. Counts and named "
         "shelter locations by municipality."),
        ("Q8 Education",
         "Section 8 — school access status (Yes/Limited/No), safe "
         "to resume classes, by municipality and region."),
        ("Q10 Environment",
         "Section 10 — environmental impact: aquaculture damage, "
         "forest degradation, named affected facilities. By "
         "municipality and region."),
        ("Q11 Security",
         "Section 11 — safety and security concerns (4-level scale), "
         "access for persons with disabilities. Regional breakdown."),
    ]
    for sheet, desc in sheets_desc:
        _write_pair(ws, ri, sheet, desc, row_ht=_ROW_HT_MULTI)
        ri += 1
