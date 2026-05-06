"""SDR-derived severity phase classifications for Solomon Islands provinces.

TC Maila — provinces WITHOUT IDA field data (Isabel, Guadalcanal, Central)
+ validation summary for IDA-covered provinces (Choiseul, Western, Rennell-Bell).

Sources extracted (all from data/SDR/maila-slb/slb/):
  [S1] NEOC Sitrep 06, 22 April 2026 (16 pp)
  [S2] PHT Sitrep No.2, 24 April 2026 (8 pp)
  [S3] Humanitarian Snapshot, 24 April 2026 (1 p)
  [S4] DREF MDRSB007, 22 April 2026 (22 pp)
  [S5] NEOC Sitrep 05, 15 April 2026 (17 pp)
  [S6] NEOC Sitrep 02, 9 April 2026
  [S7] PHT Flash Update No.1, 12 April 2026 (3 pp)
  [S8] PHT Sitrep No.1, 17 April 2026
  [S9] IFRC #4, 20 April 2026 (4 pp)

Severity Framework:
  Phase 5: Extreme (≥90% housing destroyed, widespread mortality, complete collapse)
  Phase 4: High (≥60% housing destroyed, elevated mortality, large displacement, emergency coping)
  Phase 3: Moderate (≥30% housing damaged, localized displacement, food gaps, health under pressure)
  Phase 2: Low (minor damage, limited displacement, stress coping, services partially disrupted)
  Phase 1: Minimal (no significant damage, services intact, sustainable coping)

Pillar Weights:
  Housing 25%, Displacement 20%, WASH 20%, Food Security 15%, Health 10%, Mortality 10%
"""

# =============================================================================
# STRUCTURED SDR EVIDENCE BY PROVINCE
# =============================================================================

SDR_EVIDENCE = {
    # ------------------------------------------------------------------
    # ISABEL PROVINCE — Red Alert issued; "significant damage recorded"
    # ------------------------------------------------------------------
    "Isabel": {
        "population": 26_158,  # 2009 census; est ~30,000 2024
        "alert_level": "Red",
        "sdr_sources": ["S1", "S4", "S5", "S6", "S7", "S8", "S9"],
        "key_findings": {
            "housing": {
                "indicators": [
                    "Buta Settlement (Hovikoilo): damage to dwelling houses due to strong winds [S5]",
                    "Gove Community: multiple community properties damaged due to coastal flooding [S5]",
                    "IFRC #4: 'significant damage also recorded in Isabel' [S9]",
                    "DREF: 'significant damage also recorded in Isabel' [S4]",
                    "PHT Sitrep 1: 'significant damage also recorded in Choiseul and Isabel' [S8]",
                ],
                "quantitative": "No % available; multiple communities reporting structural damage",
                "severity_estimate": "Localized severe damage, not province-wide catastrophic",
            },
            "displacement": {
                "indicators": [
                    "PEOC fully activated [S1]",
                    "IOM pre-positioned 270 WASH kits, 280 blankets, 270 jerrycans, 270 kitchen sets, "
                    "270 solar lamps, 60 tarp rolls, 270 small tarps, 28 partition tents in Isabel [S2]",
                    "No specific # displaced reported for Isabel",
                ],
                "quantitative": "Pre-positioned NFIs for ~270 HH suggest anticipated moderate displacement",
                "severity_estimate": "Moderate displacement anticipated but not mass-scale",
            },
            "wash": {
                "indicators": [
                    "Saltwater intrusion in Sura Village and Western coastal settlements — "
                    "contamination of food crops [S5]",
                    "Flooding in multiple communities (Garanga, Guguha, Gnulahage, Hograno, "
                    "Dedeu, Kolotubi, Khomuro, Galilee, Kilokaka) [S5]",
                    "Standing water in RASA flatlands, Ulubea, Kamaosi, Huali Bay — "
                    "damage to root crop gardens [S5]",
                ],
                "quantitative": "Widespread flooding/saltwater intrusion across ~15+ named communities",
                "severity_estimate": "Moderate WASH disruption from saltwater intrusion/flooding",
            },
            "food_security": {
                "indicators": [
                    "Food gardens and fruit trees washed away in 9+ communities (flooding) [S5]",
                    "Standing water damaging root crop gardens in RASA flatlands area [S5]",
                    "Landslides in Tausese Highlands, Koregu Highlands, Kia damaged food gardens [S5]",
                    "Strong winds: widespread loss of food gardens and fruit trees in "
                    "Susubona, Katova, Havulei, Hovukoilo, Kmaga, Kaloka, Sigana, Japuana [S5]",
                ],
                "quantitative": "Food garden damage reported in 17+ communities across 3 impact types "
                               "(flooding, saltwater, wind)",
                "severity_estimate": "Significant food security disruption — subsistence gardening heavily affected",
            },
            "health": {
                "indicators": [
                    "No specific health facility damage reported for Isabel in available SDRs",
                    "Province under Red Alert but no health-specific damage figures [S4, S6]",
                ],
                "quantitative": "No health facility damage data available",
                "severity_estimate": "Limited data; services presumably under pressure but not collapsed",
            },
            "mortality": {
                "indicators": [
                    "No deaths/missing reported specifically for Isabel",
                    "National: 1 death (Wagina/Choiseul), 7 missing (Marovo/Western) [S4, S6]",
                ],
                "quantitative": "0 reported deaths, 0 missing",
                "severity_estimate": "No mortality concerns in Isabel",
            },
        },
    },

    # ------------------------------------------------------------------
    # GUADALCANAL PROVINCE — Orange Alert; PEOC activated; "additional impacts"
    # ------------------------------------------------------------------
    "Guadalcanal": {
        "population": 93_613,  # 2009 census; Honiara separate
        "alert_level": "Orange",
        "sdr_sources": ["S1", "S2", "S4", "S6", "S7"],
        "key_findings": {
            "housing": {
                "indicators": [
                    "DREF: 'Additional impacts were reported in Guadalcanal and Central Provinces, "
                    "particularly in coastal and low-lying island communities' [S4]",
                    "No quantified housing damage figures for Guadalcanal specifically",
                ],
                "quantitative": "No specific housing numbers; characterized as 'additional impacts'",
                "severity_estimate": "Minor/localized coastal damage, not province-wide",
            },
            "displacement": {
                "indicators": [
                    "PEOC fully activated in Guadalcanal [S1]",
                    "No specific displacement figures reported for Guadalcanal",
                    "No evacuation centres reported specifically in Guadalcanal",
                ],
                "quantitative": "No quantified displacement",
                "severity_estimate": "Minimal displacement if any",
            },
            "wash": {
                "indicators": [
                    "Swell Advisory in effect for Guadalcanal coast (2.5-3.0m swells) [S1]",
                    "Coastal flooding risk in low-lying areas [S4]",
                    "No specific WASH infrastructure damage reported for Guadalcanal",
                ],
                "quantitative": "No quantified WASH damage",
                "severity_estimate": "Minimal — coastal flooding risk only",
            },
            "food_security": {
                "indicators": [
                    "No specific food security damage reported for Guadalcanal",
                    "Province received below-normal rainfall (S1 meteorological outlook)",
                ],
                "quantitative": "No quantified food impact",
                "severity_estimate": "Minimal food security impact",
            },
            "health": {
                "indicators": [
                    "No health facilities reported damaged in Guadalcanal",
                    "21 health facilities damaged nationally — all in Western/Choiseul [S2, S3]",
                ],
                "quantitative": "0 health facilities damaged",
                "severity_estimate": "Health services intact",
            },
            "mortality": {
                "indicators": [
                    "No deaths or missing persons reported for Guadalcanal",
                ],
                "quantitative": "0 reported",
                "severity_estimate": "No mortality impact",
            },
        },
    },

    # ------------------------------------------------------------------
    # CENTRAL PROVINCE — Orange Alert; PEOC activated; "additional impacts"
    # ------------------------------------------------------------------
    "Central": {
        "population": 26_051,  # 2009 census
        "alert_level": "Orange",
        "sdr_sources": ["S1", "S2", "S4", "S7"],
        "key_findings": {
            "housing": {
                "indicators": [
                    "DREF: 'Additional impacts were reported in Guadalcanal and Central Provinces, "
                    "particularly in coastal and low-lying island communities highly exposed to "
                    "storm surge and flooding' [S4]",
                    "No quantified housing damage for Central",
                ],
                "quantitative": "No specific housing numbers; 'additional impacts' only",
                "severity_estimate": "Minor coastal/island community damage",
            },
            "displacement": {
                "indicators": [
                    "PEOC fully activated in Central Province [S1]",
                    "No specific displacement figures reported",
                ],
                "quantitative": "No quantified displacement",
                "severity_estimate": "Minimal displacement",
            },
            "wash": {
                "indicators": [
                    "Coastal flooding risk from storm surge mentioned for low-lying islands [S4]",
                    "No specific WASH infrastructure damage reported for Central",
                ],
                "quantitative": "No quantified WASH damage",
                "severity_estimate": "Minimal — coastal flooding risk only for Russell Islands",
            },
            "food_security": {
                "indicators": [
                    "No specific food security data for Central Province",
                ],
                "quantitative": "No quantified food impact",
                "severity_estimate": "Minimal",
            },
            "health": {
                "indicators": [
                    "No health facilities reported damaged in Central Province",
                    "PHT Flash Update mentions 'additional reports from Central' for education only [S7]",
                ],
                "quantitative": "0 health facilities damaged",
                "severity_estimate": "Health services intact",
            },
            "mortality": {
                "indicators": [
                    "No deaths or missing persons reported for Central Province",
                ],
                "quantitative": "0 reported",
                "severity_estimate": "No mortality impact",
            },
        },
    },
}

# =============================================================================
# SEVERITY PHASE DERIVATION
# =============================================================================

# Scoring logic: pillar score 1-5 based on SDR evidence, then weighted composite

SDR_SEVERITY = {
    # ------------------------------------------------------------------
    # ISABEL — Phase 2 (Low impact) overall
    # ------------------------------------------------------------------
    "Isabel": {
        "pillar_scores": {
            "Housing":        2,  # Localized damage in multiple communities, not catastrophic
            "Displacement":   2,  # NFIs pre-positioned for ~270 HH; moderate anticipated
            "WASH":           2,  # Saltwater intrusion, flooding in 15+ communities — moderate
            "Food Security":  3,  # Widespread food garden damage across 17+ communities (3 types)
            "Health":         1,  # No facilities damaged; services presumably functional
            "Mortality":      1,  # Zero deaths/missing in Isabel
        },
        "pillar_weights": {
            "Housing": 0.25, "Displacement": 0.20, "WASH": 0.20,
            "Food Security": 0.15, "Health": 0.10, "Mortality": 0.10,
        },
        "weighted_score": None,  # calculated below
        "derived_phase": 2,
        "confidence": "low",
        "confidence_justification": (
            "Isabel Province has not yet submitted updates [S1]. Province-specific data "
            "limited to NEOC Sitrep 05 livelihoods/infrastructure section + DREF general mentions. "
            "No quantified housing %, no displacement count, no health facility data. "
            "Food security signal is clearest (17+ communities with garden damage)."
        ),
        "key_justification": (
            "Red-alert province with confirmed structural damage and widespread food garden "
            "losses from flooding/saltwater/wind, but no quantified housing destruction rates, "
            "no health facility damage, no deaths. Impact clearly below Western/Choiseul but "
            "above Guadalcanal/Central. Food security pillar pushes toward Phase 2-3 border, "
            "but overall composite remains Phase 2 given lack of large-scale displacement or "
            "service collapse."
        ),
        "data_sources": [
            "NEOC Sitrep 05 (15 Apr) — Isabel Province livelihoods/infrastructure section",
            "DREF MDRSB007 (22 Apr) — 'significant damage also recorded in Isabel'",
            "PHT Sitrep No.1 (17 Apr) — 'significant damage recorded in Choiseul and Isabel'",
            "IFRC #4 (20 Apr) — same language",
            "PHT Sitrep No.2 (24 Apr) — IOM pre-positioned NFIs for Isabel",
        ],
    },

    # ------------------------------------------------------------------
    # GUADALCANAL — Phase 1 (Minimal impact)
    # ------------------------------------------------------------------
    "Guadalcanal": {
        "pillar_scores": {
            "Housing":        1,  # No quantified damage; 'additional impacts' in passing
            "Displacement":   1,  # No displacement reported; PEOC activation precautionary
            "WASH":           1,  # Swell advisory only; no infrastructure damage
            "Food Security":  1,  # No food security impact reported
            "Health":         1,  # No facilities damaged
            "Mortality":      1,  # Zero
        },
        "pillar_weights": {
            "Housing": 0.25, "Displacement": 0.20, "WASH": 0.20,
            "Food Security": 0.15, "Health": 0.10, "Mortality": 0.10,
        },
        "weighted_score": None,
        "derived_phase": 1,
        "confidence": "low",
        "confidence_justification": (
            "Very limited data for Guadalcanal beyond PEOC activation and generic mention of "
            "'additional impacts' for coastal communities. No province-specific damage reports "
            "in any of the 9 SDR documents reviewed. Education sector reports school damage "
            "'across 3 provinces' (Western, Choiseul, Guadalcanal) but with no Guadalcanal "
            "quantification. Impact may be Phase 2 in specific coastal areas but province-wide "
            "remains Phase 1."
        ),
        "key_justification": (
            "Orange-alert province. PEOC activated as precaution. DREF characterizes impacts as "
            "'additional' and 'particularly in coastal and low-lying island communities'. "
            "No specific housing numbers, no displaced persons counted, no health facilities "
            "damaged, no food security disruption reported, no mortality. 79 schools affected "
            "nationally 'across 3 provinces' includes Guadalcanal but majority are in "
            "Western/Choiseul. Province-wide Phase 1 with possible localized Phase 2 pockets."
        ),
        "data_sources": [
            "NEOC Sitrep 06 (22 Apr) — PEOC activation mention",
            "DREF MDRSB007 (22 Apr) — 'additional impacts in Guadalcanal and Central'",
            "PHT Flash Update (12 Apr) — education: 'additional reports from Central and Guadalcanal'",
            "PHT Sitrep No.2 (24 Apr) — '79 schools across Western, Choiseul, and Guadalcanal'",
        ],
    },

    # ------------------------------------------------------------------
    # CENTRAL — Phase 1 (Minimal impact)
    # ------------------------------------------------------------------
    "Central": {
        "pillar_scores": {
            "Housing":        1,  # No quantified damage
            "Displacement":   1,  # No displacement
            "WASH":           1,  # No WASH damage reported
            "Food Security":  1,  # No food impact
            "Health":         1,  # No facilities damaged
            "Mortality":      1,  # Zero
        },
        "pillar_weights": {
            "Housing": 0.25, "Displacement": 0.20, "WASH": 0.20,
            "Food Security": 0.15, "Health": 0.10, "Mortality": 0.10,
        },
        "weighted_score": None,
        "derived_phase": 1,
        "confidence": "low",
        "confidence_justification": (
            "Minimal data for Central Province. Only mentioned in: DREF 'additional impacts "
            "in Guadalcanal and Central', PHT Flash Update 'additional reports from Central' "
            "(education only), and NEOC Sitrep 06 PEOC activation. No province-specific damage "
            "of any type quantified. Russell Islands potentially affected by storm surge but "
            "no reports."
        ),
        "key_justification": (
            "Orange-alert province with PEOC activated. Mentioned only in passing across all "
            "SDR documents. No housing, displacement, WASH, food, health, or mortality data. "
            "Education sector mentions 'additional reports' but without quantification. "
            "Province-wide Phase 1."
        ),
        "data_sources": [
            "NEOC Sitrep 06 (22 Apr) — PEOC activation",
            "DREF MDRSB007 (22 Apr) — 'additional impacts in Central'",
            "PHT Flash Update (12 Apr) — 'additional reports from Central' (education)",
        ],
    },
}

# Calculate weighted scores
for prov, data in SDR_SEVERITY.items():
    scores = data["pillar_scores"]
    weights = data["pillar_weights"]
    weighted = sum(scores[p] * weights[p] for p in scores)
    data["weighted_score"] = round(weighted, 2)

# =============================================================================
# IDA VALIDATION SUMMARY (provinces with field data)
# =============================================================================

IDA_VALIDATION = {
    "Choiseul": {
        "source": "IDA Field Assessment (maila_severity.csv)",
        "n_wards": 7,
        "phase_range": "2–3",
        "dominant_phase": 3,
        "population_assessed": 18_567,
        "confidence": "high (n=3 to n=16 per ward)",
        "key_findings": (
            "Phase 3 in 6/7 wards. Services Access pillar consistently Phase 5. "
            "Food Security Phase 3-5. Housing Phase 1-2 (low destruction, mostly minor damage). "
            "State of Disaster declared. Hospital (Sasamunga) 95% damaged [S1]."
        ),
        "sdr_corroboration": (
            "SDR confirms: Sasamunga Hospital 95% damage [S1], clinics water-constrained [S1], "
            "malaria/pneumonia/ILI/conjunctivitis cases [S1], school damage. "
            "IDA Phase 3 aligns with SDR evidence of moderate-to-high service disruption "
            "but limited housing destruction."
        ),
    },
    "Western": {
        "source": "IDA Field Assessment (maila_severity.csv)",
        "n_wards": 6,  # Simbo, N Ranongga, S Ranongga, Vonunu, Iringgila, Shortlands x2
        "phase_range": "2–4",
        "dominant_phase": "3-4 (Ranongga/Simbo Phase 4; others Phase 2-3)",
        "population_assessed": 11_886,
        "confidence": "high (n=4 to n=237 per ward)",
        "key_findings": (
            "Phase 4 in Simbo (n=237), North Ranongga, South Ranongga. "
            "Housing Phase 3-4, Infrastructure Phase 5 in worst-hit areas. "
            "State of Disaster declared. 9 health clinics damaged. "
            "Tumbi Clinic destroyed. Diarrheal outbreak in Simbo."
        ),
        "sdr_corroboration": (
            "SDR confirms: 9 health clinics damaged [S1], Tumbi Clinic destroyed [S2], "
            "diarrheal outbreak Simbo [S1, S2], 161 communities impacted [S2], "
            "260 evac centres [S2], 31,000 require shelter [S2], "
            "~1,500 HH toilets damaged (Vella Lavella, Kolombangara, Simbo, Ranongga) [S2], "
            "groundwater contamination Simbo [S4], 8 houses fully destroyed Nusa Baruku [S1], "
            "building damage assessments show extensive damage Simbo/Ranongga [satellite maps]. "
            "IDA Phase 4 for Simbo/Ranongga strongly corroborated."
        ),
    },
    "Rennell-Bell": {
        "source": "IDA Field Assessment (maila_severity.csv)",
        "n_wards": 1,
        "phase_range": "3",
        "dominant_phase": 3,
        "population_assessed": 3_234,
        "confidence": "low (n=1 single community record)",
        "key_findings": (
            "Single record: Phase 3. Health pillar Phase 5, Food Phase 4, "
            "Services Access Phase 5. Housing Phase 1."
        ),
        "sdr_corroboration": (
            "Swell Advisory issued for Rennell & Bellona [S1]. "
            "Orange alert issued [S4]. Limited SDR data — province mentioned only in "
            "meteorological/alert context. IDA confidence is low (single record). "
            "SDR neither confirms nor contradicts Phase 3."
        ),
    },
}

# =============================================================================
# FINAL COMPOSITE TABLE — All 6 provinces
# =============================================================================

SEVERITY_TABLE = [
    {
        "province": "Choiseul",
        "adm1_pcode": "SB01",
        "source_type": "IDA",
        "overall_phase": 3,
        "phase_label": "Phase 3 – Moderate impact",
        "confidence": "high",
        "pillar_summary": "Hous=1-2, Svcs=5, Food=3-5, Hlth=2-5, Infra=1-3, Mort=1",
        "population_affected_est": 50_000,  # Province population under State of Disaster
        "key_indicator": "Sasamunga Hospital 95% damaged; widespread service disruption",
    },
    {
        "province": "Western",
        "adm1_pcode": "SB02",
        "source_type": "IDA",
        "overall_phase": 4,
        "phase_label": "Phase 4 – High impact",
        "confidence": "high",
        "pillar_summary": "Hous=3-4, Svcs=5, Food=3-5, Hlth=2, Infra=5, Mort=1",
        "population_affected_est": 100_000,  # Province population under State of Disaster
        "key_indicator": "Simbo/Ranongga Phase 4; 9 clinics damaged; 260 evac centres; diarrheal outbreak",
    },
    {
        "province": "Rennell-Bell",
        "adm1_pcode": "SB05",
        "source_type": "IDA",
        "overall_phase": 3,
        "phase_label": "Phase 3 – Moderate impact",
        "confidence": "low",
        "pillar_summary": "Hous=1, Svcs=5, Food=4, Hlth=5, Infra=1, Mort=1",
        "population_affected_est": 3_234,
        "key_indicator": "Single-community IDA; health/food highly disrupted",
    },
    {
        "province": "Isabel",
        "adm1_pcode": "SB04",
        "source_type": "SDR",
        "overall_phase": 2,
        "phase_label": "Phase 2 – Low impact",
        "confidence": "low",
        "pillar_summary": "Hous=2, Disp=2, WASH=2, Food=3, Hlth=1, Mort=1",
        "population_affected_est": 26_158,
        "key_indicator": "Widespread food garden losses (17+ communities); structural damage confirmed; no mortality",
    },
    {
        "province": "Guadalcanal",
        "adm1_pcode": "SB03",
        "source_type": "SDR",
        "overall_phase": 1,
        "phase_label": "Phase 1 – Minimal impact",
        "confidence": "low",
        "pillar_summary": "Hous=1, Disp=1, WASH=1, Food=1, Hlth=1, Mort=1",
        "population_affected_est": 93_613,
        "key_indicator": "PEOC activated precautionarily; no quantified damage in any sector",
    },
    {
        "province": "Central",
        "adm1_pcode": "SB06",
        "source_type": "SDR",
        "overall_phase": 1,
        "phase_label": "Phase 1 – Minimal impact",
        "confidence": "low",
        "pillar_summary": "Hous=1, Disp=1, WASH=1, Food=1, Hlth=1, Mort=1",
        "population_affected_est": 26_051,
        "key_indicator": "PEOC activated precautionarily; mentioned only in passing",
    },
]


# =============================================================================
# DATA QUALITY NOTES
# =============================================================================

DATA_QUALITY_NOTES = """
CRITICAL LIMITATIONS:
1. Isabel Province had NOT submitted updates as of NEOC Sitrep 06 (22 April).
   Only source of province-specific data is NEOC Sitrep 05 livelihoods section.
   Severity score for Isabel may be UNDERSTATED.

2. Guadalcanal and Central have almost zero province-specific data in SDR docs.
   All SDR reports focus on Western and Choiseul (State of Disaster provinces).
   Localized pockets of Phase 2 impact are possible but not documented.

3. ReliefWeb URLs were blocked by WAF — all extraction was from locally-downloaded
   PDFs already in data/SDR/maila-slb/slb/ directory.

4. Some PDFs (IFRC #3) rendered as empty (likely scanned images without OCR text layer).

5. The 79 schools damaged "across 3 provinces" (Western, Choiseul, Guadalcanal)
   suggests some Guadalcanal education sector impact, but:
   - 59 of 79 are confirmed in Western/Choiseul
   - Guadalcanal share is estimated at ~20 schools (minor/moderate damage)
   - This alone does not change overall Phase 1 classification

RECOMMENDATIONS:
- Isabel should be resurveyed when updates are received; may warrant Phase 2→3 upgrade
- Consider additional SDR from post-24 April reports if available
- Guadalcanal: request PEOC situation report for Russell Islands specifically
"""


if __name__ == "__main__":
    print("=" * 80)
    print("TC MAILA — SDR-DERIVED SEVERITY CLASSIFICATIONS")
    print("=" * 80)
    print()

    for entry in SEVERITY_TABLE:
        print(f"  {entry['province']:15s} | {entry['phase_label']:35s} | "
              f"Source: {entry['source_type']:3s} | Conf: {entry['confidence']}")
    print()
    print("SDR Weighted Scores (non-IDA provinces):")
    for prov, data in SDR_SEVERITY.items():
        print(f"  {prov:15s} | weighted={data['weighted_score']:.2f} → Phase {data['derived_phase']}")
    print()
    print(DATA_QUALITY_NOTES)
