"""COD-AB population baseline for Solomon Islands.

Source: 2019 Population and Housing Census (Solomon Islands National Statistics
Office, published 30 October 2023).  Province-level totals from official census
reports; constituency/ward estimates are 2026 projections at 2.3% annual growth
(SPC Pacific Community medium variant).

COD-AB P-codes from HDX COD-AB SLB dataset (reviewed Oct 2024).
"""

# ── 2019 Census province populations ──
# Source: SINSO 2019 Census National Report Vol 1&2 (p. xxiii)
CENSUS_YEAR = 2019
GROWTH_RATE = 0.023  # 2.3% annual growth (SPC medium variant)
PROJECTION_YEAR = 2026

# Growth factor from 2019 to 2026 (7 years)
_GF = (1 + GROWTH_RATE) ** (PROJECTION_YEAR - CENSUS_YEAR)

# Province-level: 2019 Census + 2026 projection
ADM1_POPULATION = {
    "SB01": {"name": "Choiseul",     "pop_2019": 30775,  "pop_2026": round(30775 * _GF)},
    "SB02": {"name": "Western",      "pop_2019": 94106,  "pop_2026": round(94106 * _GF)},
    "SB03": {"name": "Isabel",       "pop_2019": 31420,  "pop_2026": round(31420 * _GF)},
    "SB04": {"name": "Central",      "pop_2019": 30318,  "pop_2026": round(30318 * _GF)},
    "SB05": {"name": "Rennell-Bell", "pop_2019": 4100,   "pop_2026": round(4100 * _GF)},
    "SB06": {"name": "Guadalcanal",  "pop_2019": 154022, "pop_2026": round(154022 * _GF)},
    "SB07": {"name": "Malaita",      "pop_2019": 172740, "pop_2026": round(172740 * _GF)},
    "SB08": {"name": "Makira-Ulawa", "pop_2019": 51587,  "pop_2026": round(51587 * _GF)},
    "SB09": {"name": "Temotu",       "pop_2019": 22319,  "pop_2026": round(22319 * _GF)},
    "SB10": {"name": "Honiara",      "pop_2019": 129569, "pop_2026": round(129569 * _GF)},
}

# Full COD-AB administrative hierarchy (all levels)
# ADM1 → Province, ADM2 → Constituency, ADM3 → Ward

ADM1_PCODES = {
    "Choiseul": "SB01",
    "Western": "SB02",
    "Isabel": "SB03",
    "Central": "SB04",
    "Rennell-Bell": "SB05",
    "Guadalcanal": "SB06",
    "Malaita": "SB07",
    "Makira-Ulawa": "SB08",
    "Temotu": "SB09",
    "Honiara": "SB10",
}

# Constituency-level P-codes (ADM2)
ADM2_PCODES = {
    # Choiseul (SB01) — 3 constituencies, 14 wards
    "South Choiseul":       "SB010101",
    "North West Choiseul":  "SB010102",
    "East Choiseul":        "SB010103",
    # Western (SB02) — 9 constituencies, 26 wards
    "Shortland Islands":         "SB020204",
    "North Vella la Vella":      "SB020205",
    "South Vella la Vella":      "SB020206",
    "Ranongga-Simbo":            "SB020207",
    "Gizo-Kolombangara":         "SB020208",
    "West New Georgia-Vonavona": "SB020209",
    "North New Georgia":         "SB020210",
    "South New Georgia-Rendova": "SB020211",
    "Marovo":                    "SB020212",
    # Isabel (SB03) — 3 constituencies, 16 wards
    "Hograno-Kia-Havulei": "SB030313",
    "Marigne-Kokota":      "SB030314",
    "Gao-Bugotu":          "SB030315",
    # Central (SB04) — 2 constituencies, 13 wards
    "Nggela":                "SB040430",
    "Savo-Russull Islands":  "SB040431",
    # Rennell-Bell (SB05) — 1 constituency, 10 wards
    "Rennell-Bellona": "SB050532",
    # Guadalcanal (SB06) — 8 constituencies, 22 wards
    "North West Guadalcanl":  "SB060633",
    "West Guadalcanal":       "SB060634",
    "South Guadalcanal":      "SB060635",
    "East Guadalcanal":       "SB060636",
    "East-Central":           "SB060637",
    "North-East":             "SB060638",
    "North Guadalcanal":      "SB060639",
    "Central Guadalcanal":    "SB060640",
    # Malaita (SB07) — 14 constituencies
    "North Malaita":       "SB070716",
    "Lau-Mbaelela":        "SB070717",
    "Baegu-Asifola":       "SB070718",
    "Fataleka":            "SB070719",
    "West Kwara'ae":       "SB070720",
    "Central Kwara'ae":    "SB070721",
    "East Malaita":        "SB070722",
    "Auki-Langalanga":     "SB070723",
    "East Kwaio":          "SB070724",
    "West Kwaio":          "SB070725",
    "East AreAre":         "SB070726",
    "West Areare":         "SB070727",
    "Small Malaita":       "SB070728",
    "Malaita Outer Island": "SB070729",
    # Makira-Ulawa (SB08) — 4 constituencies
    "West Makira":    "SB080844",
    "Central Makira": "SB080845",
    "East Makira":    "SB080846",
    "Ulawa-Ugi":      "SB080847",
    # Temotu (SB09) — 3 constituencies
    "Temotu Pele":  "SB090948",
    "Temotu-Nende": "SB090949",
    "Temotu Vatu":  "SB090950",
    # Honiara (SB10) — 3 constituencies
    "East Honiara":    "SB101041",
    "Central Honiara": "SB101042",
    "West Honiara":    "SB101043",
}

# Ward-level P-codes (ADM3) — full list for affected provinces
# Format: ward_number name → pcode
ADM3_PCODES = {
    # ── Choiseul (14 wards) ──
    "101 Waghina":      "SB0101010101",
    "102 Katupika":     "SB0101010102",
    "103 Vasiduki":     "SB0101010103",
    "104 Viviru":       "SB0101010104",
    "105 Babatana":     "SB0101010105",
    "106 Tepakaza":     "SB0101020106",
    "107 Batava":       "SB0101020107",
    "108 Tavula":       "SB0101020108",
    "109 Polo":         "SB0101020109",
    "110 Bangara":      "SB0101020110",
    "111 Susuka":       "SB0101030111",
    "112 Senga":        "SB0101030112",
    "113 Kerepangara":  "SB0101030113",
    "114 Kirugela":     "SB0101030114",
    # ── Western (26 wards) ──
    "201 Outer Shortlands":  "SB0202040201",
    "202 Inner Shortlands":  "SB0202040202",
    "203 Simbo":             "SB0202070203",
    "204 North Ranongga":    "SB0202070204",
    "205 Central Ranongga":  "SB0202070205",
    "206 South Ranongga":    "SB0202070206",
    "207 Vonunu":            "SB0202060207",
    "208 Bilua":             "SB0202110208",
    "209 Dovele":            "SB0202050209",
    "210 Iringgila":         "SB0202050210",
    "211 Gizo":              "SB0202080211",
    "212 South Kolombangara": "SB0202080212",
    "213 Vonavona":          "SB0202090213",
    "214 Kusaghe":           "SB0202100214",
    "215 Munda":             "SB0202090215",
    "216 Nusa Roviana":      "SB0202090216",
    "217 Roviana Lagoon":    "SB0202110217",
    "218 South Rendova":     "SB0202110218",
    "219 North Rendova":     "SB0202110219",
    "220 Kolombaghea":       "SB0202100220",
    "221 Buini Tusu":        "SB0202120221",
    "222 Nono":              "SB0202120222",
    "223 Nggatokae":         "SB0202120223",
    "224 North Vangunu":     "SB0202120224",
    "225 Noro":              "SB0202090225",
    "226 North Kolombangara": "SB0202080226",
    # ── Isabel (16 wards) ──
    "301 Kia":        "SB0303130301",
    "302 Havulei":    "SB0303130302",
    "303 Kokota":     "SB0303140303",
    "304 Hovukoilo":  "SB0303140304",
    "305 Buala":      "SB0303140305",
    "306 Tirotonga":  "SB0303140306",
    "307 Koviloko":   "SB0303140307",
    "308 Kmaga":      "SB0303140308",
    "309 Kaloka":     "SB0303150309",
    "310 Tatamba":    "SB0303150310",
    "311 Sigana":     "SB0303150311",
    "312 Japuana":    "SB0303150312",
    "313 Kolomola":   "SB0303130313",
    "314 Kolotubi":   "SB0303130314",
    "315 Susubona":   "SB0303130315",
    "316 Samasodu":   "SB0303130316",
    # ── Central (13 wards) ──
    "401 Sandfly-Buenavista": "SB0404300401",
    "402 West Gela":          "SB0404300402",
    "403 East Gela":          "SB0404300403",
    "404 Tulagi":             "SB0404300404",
    "405 South West Gela":    "SB0404300405",
    "406 South East Gela":    "SB0404300406",
    "407 North East Gela":    "SB0404300407",
    "408 North West Gela":    "SB0404300408",
    "409 Mbanika":            "SB0404310409",
    "410 Pavuvu":             "SB0404310410",
    "411 Lovukol":            "SB0404310411",
    "412 North Savo":         "SB0404310412",
    "413 South Savo":         "SB0404310413",
    # ── Rennell-Bell (10 wards) ──
    "501 East Te Nggano":  "SB0505320501",
    "502 West Te Nggano":  "SB0505320502",
    "503 Lughu":           "SB0505320503",
    "504 Kangava":         "SB0505320504",
    "505 Tetau Nangoto":   "SB0505320505",
    "506 Mugihenua":       "SB0505320506",
    "507 Matangi":         "SB0505320507",
    "508 East Ghongau":    "SB0505320508",
    "509 West Ghongau":    "SB0505320509",
    "510 Sa'Aiho":         "SB0505320510",
    # ── Guadalcanal (22 wards) ──
    "601 Tandai":           "SB0606330601",
    "602 Saghalu":          "SB0606330602",
    "603 Savulei":          "SB0606340603",
    "604 Tangarare":        "SB0606340604",
    "605 Wanderer Bay":     "SB0606340605",
    "606 Duidui":           "SB0606350606",
    "607 Vatukulau":        "SB0606350607",
    "608 Talise":           "SB0606350608",
    "609 Avuavu":           "SB0606360609",
    "610 Moli":             "SB0606360610",
    "611 Tetekanji":        "SB0606360611",
    "612 Birao":            "SB0606360612",
    "613 Valasi":           "SB0606370613",
    "614 Kolokarako":       "SB0606370614",
    "615 Longgu":           "SB0606370615",
    "616 Aola":             "SB0606370616",
    "617 Paripao":          "SB0606380617",
    "618 East Tasimboko":   "SB0606380618",
    "619 Vulolo":           "SB0606400619",
    "620 Malango":          "SB0606400620",
    "621 West Ghaobata":    "SB0606390621",
    "622 East Ghaobata":    "SB0606390622",
}

# Ward → Constituency mapping (for all affected provinces)
WARD_CONSTITUENCY = {
    # Choiseul
    "101 Waghina": "South Choiseul", "102 Katupika": "South Choiseul",
    "103 Vasiduki": "South Choiseul", "104 Viviru": "South Choiseul",
    "105 Babatana": "South Choiseul",
    "106 Tepakaza": "North West Choiseul", "107 Batava": "North West Choiseul",
    "108 Tavula": "North West Choiseul", "109 Polo": "North West Choiseul",
    "110 Bangara": "North West Choiseul",
    "111 Susuka": "East Choiseul", "112 Senga": "East Choiseul",
    "113 Kerepangara": "East Choiseul", "114 Kirugela": "East Choiseul",
    # Western
    "201 Outer Shortlands": "Shortland Islands", "202 Inner Shortlands": "Shortland Islands",
    "203 Simbo": "Ranongga-Simbo", "204 North Ranongga": "Ranongga-Simbo",
    "205 Central Ranongga": "Ranongga-Simbo", "206 South Ranongga": "Ranongga-Simbo",
    "207 Vonunu": "South Vella la Vella",
    "208 Bilua": "South New Georgia-Rendova",
    "209 Dovele": "North Vella la Vella", "210 Iringgila": "North Vella la Vella",
    "211 Gizo": "Gizo-Kolombangara", "212 South Kolombangara": "Gizo-Kolombangara",
    "213 Vonavona": "West New Georgia-Vonavona", "214 Kusaghe": "North New Georgia",
    "215 Munda": "West New Georgia-Vonavona", "216 Nusa Roviana": "West New Georgia-Vonavona",
    "217 Roviana Lagoon": "South New Georgia-Rendova",
    "218 South Rendova": "South New Georgia-Rendova",
    "219 North Rendova": "South New Georgia-Rendova",
    "220 Kolombaghea": "North New Georgia",
    "221 Buini Tusu": "Marovo", "222 Nono": "Marovo",
    "223 Nggatokae": "Marovo", "224 North Vangunu": "Marovo",
    "225 Noro": "West New Georgia-Vonavona", "226 North Kolombangara": "Gizo-Kolombangara",
    # Isabel
    "301 Kia": "Hograno-Kia-Havulei", "302 Havulei": "Hograno-Kia-Havulei",
    "303 Kokota": "Marigne-Kokota", "304 Hovukoilo": "Marigne-Kokota",
    "305 Buala": "Marigne-Kokota", "306 Tirotonga": "Marigne-Kokota",
    "307 Koviloko": "Marigne-Kokota", "308 Kmaga": "Marigne-Kokota",
    "309 Kaloka": "Gao-Bugotu", "310 Tatamba": "Gao-Bugotu",
    "311 Sigana": "Gao-Bugotu", "312 Japuana": "Gao-Bugotu",
    "313 Kolomola": "Hograno-Kia-Havulei", "314 Kolotubi": "Hograno-Kia-Havulei",
    "315 Susubona": "Hograno-Kia-Havulei", "316 Samasodu": "Hograno-Kia-Havulei",
    # Central
    "401 Sandfly-Buenavista": "Nggela", "402 West Gela": "Nggela",
    "403 East Gela": "Nggela", "404 Tulagi": "Nggela",
    "405 South West Gela": "Nggela", "406 South East Gela": "Nggela",
    "407 North East Gela": "Nggela", "408 North West Gela": "Nggela",
    "409 Mbanika": "Savo-Russull Islands", "410 Pavuvu": "Savo-Russull Islands",
    "411 Lovukol": "Savo-Russull Islands", "412 North Savo": "Savo-Russull Islands",
    "413 South Savo": "Savo-Russull Islands",
    # Rennell-Bell
    "501 East Te Nggano": "Rennell-Bellona", "502 West Te Nggano": "Rennell-Bellona",
    "503 Lughu": "Rennell-Bellona", "504 Kangava": "Rennell-Bellona",
    "505 Tetau Nangoto": "Rennell-Bellona", "506 Mugihenua": "Rennell-Bellona",
    "507 Matangi": "Rennell-Bellona", "508 East Ghongau": "Rennell-Bellona",
    "509 West Ghongau": "Rennell-Bellona", "510 Sa'Aiho": "Rennell-Bellona",
    # Guadalcanal
    "601 Tandai": "North West Guadalcanl", "602 Saghalu": "North West Guadalcanl",
    "603 Savulei": "West Guadalcanal", "604 Tangarare": "West Guadalcanal",
    "605 Wanderer Bay": "West Guadalcanal",
    "606 Duidui": "South Guadalcanal", "607 Vatukulau": "South Guadalcanal",
    "608 Talise": "South Guadalcanal",
    "609 Avuavu": "East Guadalcanal", "610 Moli": "East Guadalcanal",
    "611 Tetekanji": "East Guadalcanal", "612 Birao": "East Guadalcanal",
    "613 Valasi": "East-Central", "614 Kolokarako": "East-Central",
    "615 Longgu": "East-Central", "616 Aola": "East-Central",
    "617 Paripao": "North-East", "618 East Tasimboko": "North-East",
    "619 Vulolo": "Central Guadalcanal", "620 Malango": "Central Guadalcanal",
    "621 West Ghaobata": "North Guadalcanal", "622 East Ghaobata": "North Guadalcanal",
}

# Ward → Province mapping
WARD_PROVINCE = {}
for ward, pcode in ADM3_PCODES.items():
    if pcode.startswith("SB01"): WARD_PROVINCE[ward] = "Choiseul"
    elif pcode.startswith("SB02"): WARD_PROVINCE[ward] = "Western"
    elif pcode.startswith("SB03"): WARD_PROVINCE[ward] = "Isabel"
    elif pcode.startswith("SB04"): WARD_PROVINCE[ward] = "Central"
    elif pcode.startswith("SB05"): WARD_PROVINCE[ward] = "Rennell-Bell"
    elif pcode.startswith("SB06"): WARD_PROVINCE[ward] = "Guadalcanal"

# Constituency ward counts for population distribution
_ADM2_WARD_COUNTS = {}
for ward, const in WARD_CONSTITUENCY.items():
    _ADM2_WARD_COUNTS.setdefault(const, 0)
    _ADM2_WARD_COUNTS[const] += 1

# Province constituency counts
_ADM1_CONST_COUNTS = {}
for const, pcode in ADM2_PCODES.items():
    prov_code = pcode[:4]
    _ADM1_CONST_COUNTS.setdefault(prov_code, set())
    _ADM1_CONST_COUNTS[prov_code].add(const)


def get_province_pop(province_name, year=2026):
    """Get population for a province (2019 census or 2026 projection)."""
    pcode = ADM1_PCODES.get(province_name)
    if not pcode or pcode not in ADM1_POPULATION:
        return 0
    data = ADM1_POPULATION[pcode]
    if year == 2019:
        return data["pop_2019"]
    return data["pop_2026"]


def get_ward_pop_estimate(ward_name, province_name=None):
    """Estimate ward population by equal distribution within province.

    Since no ward-level census data is published, we distribute the province
    2026 projected population equally across wards. This is an approximation
    — actual ward populations vary significantly.
    """
    if province_name is None:
        province_name = WARD_PROVINCE.get(ward_name)
    if not province_name:
        return 0
    pcode = ADM1_PCODES.get(province_name)
    if not pcode or pcode not in ADM1_POPULATION:
        return 0

    # Count wards in this province
    n_wards = sum(1 for w, p in WARD_PROVINCE.items() if p == province_name)
    if n_wards == 0:
        return 0
    return round(ADM1_POPULATION[pcode]["pop_2026"] / n_wards)


def get_total_national_pop(year=2026):
    """Get total national population."""
    key = "pop_2026" if year == 2026 else "pop_2019"
    return sum(d[key] for d in ADM1_POPULATION.values())


# ── SDR (Secondary Data Review) affected population figures ──
# Sources: ReliefWeb situation reports, OCHA, UNFPA, IFRC
# Primary source: PHT Sitrep 02 (24 April 2026) — most recent/comprehensive

SDR_FIGURES = {
    "OCHA PHT Sitrep 02 (24 Apr)": {
        "source": "OCHA Pacific Humanitarian Team",
        "date": "2026-04-24",
        "total_affected": 150000,
        "shelter_need": 31000,
        "evacuation_centers": 260,
        "health_facilities_damaged": 21,
        "schools_damaged": 79,
        "schools_severely_damaged": 13,
        "learners_affected": 15800,
        "learners_out_of_school": 13330,
        "pregnant_women_affected": 3640,
        "emergency_csections_needed": 180,
        "hh_toilets_damaged": 1500,
        "communities_impacted_western": 161,
        "displaced_iom_recorded": 844,
        "provinces_state_of_disaster": "Western, Choiseul",
        "notes": (
            "Over 150,000 people affected. 260 evacuation centres across "
            "affected provinces. 79 schools affected across Western, Choiseul, "
            "and Guadalcanal. 21 health facilities damaged. Sasamunga Hospital "
            "95% damaged. MHMS reports severe impacts in Western/Choiseul, "
            "moderate impacts in other provinces."
        ),
    },
    "OCHA PHT Sitrep 01 (17 Apr)": {
        "source": "OCHA Pacific Humanitarian Team",
        "date": "2026-04-17",
        "total_affected": 120000,
        "notes": "Approximately 120,000 people across Solomon Islands",
    },
    "UNFPA Response Plan (16 Apr)": {
        "source": "UNFPA",
        "date": "2026-04-16",
        "total_affected": 150000,
        "shelter_need": 31945,
        "pregnant_women": 3640,
        "notes": "Category 5 impact; 31,945 needing emergency shelter",
    },
    "NEOC Sitrep 05 (15 Apr)": {
        "source": "Solomon Islands NEOC",
        "date": "2026-04-15",
        "total_affected": 73000,
        "notes": "National Emergency Operations Centre conservative estimate",
    },
    "IFRC DREF (22 Apr)": {
        "source": "IFRC",
        "date": "2026-04-22",
        "total_affected": 120000,
        "shelter_need": 31000,
        "evacuation_centers": 260,
        "notes": "DREF Operation MDRSB007; targeting 4,500 households",
    },
}

# Provinces reported as affected in SDR sources
SDR_AFFECTED_PROVINCES = [
    "Western",      # Disaster declared; most severely affected
    "Choiseul",     # Disaster declared
    "Isabel",       # Significant impacts reported
    "Guadalcanal",  # Impacts in coastal areas
    "Central",      # Some impacts reported
]

# ══════════════════════════════════════════════════════════════════════════════
# SEVERITY FRAMEWORK — Phase Scale & Pillar Definitions
# ══════════════════════════════════════════════════════════════════════════════
# Same JIAF-aligned 5-phase scale used in IDA severity derivation (Chuuk/FSM).
# Pillar scoring: Housing 25%, Displacement 20%, WASH 20%, Food 15%, Health 10%,
# Mortality 10%.  Composite = weighted average of pillar scores, rounded.

SEVERITY_SCALE = {
    5: {
        "label": "Extreme impact / critical conditions",
        "color": "#E65100",
        "font_color": "FFFFFF",
        "definition": (
            "Widespread mortality or risk of death. Collapse of basic services "
            "and total inability to meet needs for survival, protection, and "
            "dignity. Near-complete destruction of housing and infrastructure; "
            "mass displacement with no prospect of return. Acute food and water "
            "deprivation; health system non-functional. Livelihood systems have "
            "collapsed; households face destitution with no remaining coping "
            "capacity."
        ),
        "thresholds": {
            "housing": "≥90% destroyed/major damage",
            "displacement": "≥80% population displaced",
            "wash": "≥95% without safe water",
            "food": "<1 week supply, 2+ records",
            "health": "≥90% no access / medicines unavailable",
            "mortality": "≥10 per 1,000 assessed",
        },
    },
    4: {
        "label": "High impact",
        "color": "#FF8A65",
        "font_color": "000000",
        "definition": (
            "Elevated mortality or risk of death. High strain on basic services "
            "and extreme inability to meet needs for survival, protection, and "
            "dignity. Severe housing destruction and large-scale displacement; "
            "significant disruption to water, sanitation, and health services. "
            "Large food consumption gaps; households resort to emergency coping "
            "strategies including asset liquidation. Livelihoods face near-"
            "complete collapse."
        ),
        "thresholds": {
            "housing": "≥60% destroyed/major damage",
            "displacement": "≥50% population displaced",
            "wash": "≥70% without safe water",
            "food": "<1 week or =1 week supply",
            "health": "≥70% no access / medicines unavailable",
            "mortality": "≥3 per 1,000 assessed",
        },
    },
    3: {
        "label": "Moderate impact",
        "color": "#FFB74D",
        "font_color": "000000",
        "definition": (
            "Elevated deterioration of living conditions and human wellbeing. "
            "Moderate strain on basic services and moderate inability to meet "
            "needs for survival, protection, and dignity. Notable housing damage "
            "and localised displacement; water and sanitation access degraded. "
            "Food consumption gaps or minimum needs met only through accelerated "
            "depletion of livelihood assets. Health services under pressure; "
            "increased morbidity."
        ),
        "thresholds": {
            "housing": "≥30% destroyed/major damage",
            "displacement": "≥20% population displaced",
            "wash": "≥40% without safe water",
            "food": "2 weeks supply",
            "health": "≥40% no access / medicines unavailable",
            "mortality": "≥1 per 1,000 assessed",
        },
    },
    2: {
        "label": "Low impact",
        "color": "#FFF9C4",
        "font_color": "000000",
        "definition": (
            "Deterioration of living conditions with stressed basic services "
            "and borderline inability to meet basic sectoral needs. Minor "
            "housing damage; limited displacement. Households meet minimum food "
            "needs but cannot afford essential non-food expenditures without "
            "stress-level coping strategies. Basic services partially disrupted; "
            "livelihoods under stress but still functioning."
        ),
        "thresholds": {
            "housing": ">0% but <30% damage",
            "displacement": ">0% but <20% displaced",
            "wash": ">0% but <40% without safe water",
            "food": "3 weeks supply",
            "health": ">0% but <40% no access",
            "mortality": ">0 but <1 per 1,000",
        },
    },
    1: {
        "label": "Minimal impact / adequate conditions",
        "color": "#C8E6C9",
        "font_color": "000000",
        "definition": (
            "Essential basic services and ability to meet needs for survival, "
            "protection, and dignity are intact. No significant housing damage "
            "or displacement. Households meet basic food and non-food needs "
            "without atypical coping strategies. Health services functional; "
            "no excess mortality. Livelihood systems adequate; coping mechanisms "
            "are sustainable."
        ),
        "thresholds": {
            "housing": "0% or no data",
            "displacement": "0% or no data",
            "wash": "0% or no data",
            "food": "≥4 weeks supply",
            "health": "0% or no data",
            "mortality": "0 or no data",
        },
    },
}

# Pillar weights for severity composite
SEVERITY_PILLAR_WEIGHTS = {
    "housing": 0.25,
    "displacement": 0.20,
    "wash": 0.20,
    "food_security": 0.15,
    "health": 0.10,
    "mortality": 0.10,
}

# ══════════════════════════════════════════════════════════════════════════════
# COMPLETE SEVERITY DATA — All 5 affected provinces
# ══════════════════════════════════════════════════════════════════════════════
# Combines IDA field-derived severity with SDR-derived estimates.
# Source priority: IDA field > Satellite imagery > SDR secondary data.
# When IDA becomes available for gap provinces, SDR phases will be replaced.

# IDA-derived severity (from field assessment)
IDA_PROVINCE_SEVERITY = {
    "Western": {
        "overall_phase": 4,
        "severity_label": "Phase 4 – High impact",
        "confidence": "high",
        "source": "IDA field assessment (1,323 records, 562 villages)",
        "justification": (
            "State of Disaster declared. 161 communities impacted. Simbo and "
            "Ranongga islands assessed at Phase 4 severity. 260 evacuation "
            "centres established. 9 health clinics damaged or non-functional. "
            "Widespread housing destruction across Vella Lavella, Kolombangara, "
            "Simbo, Ranongga. WASH systems heavily damaged: groundwater "
            "contamination, saltwater intrusion, ~1,500 HH toilets destroyed."
        ),
        "pillar_scores": {
            "housing": 4, "displacement": 4, "wash": 4,
            "food_security": 3, "health": 4, "mortality": 2,
        },
        "ward_phases": {
            "Simbo": 4, "Ranongga": 4, "North Vella la Vella": 4,
            "South Vella la Vella": 3, "Kolombangara": 3,
            "Gizo-Kolombangara": 3, "North New Georgia": 3,
            "Marovo": 3, "Roviana-Vonavona": 3,
        },
        "sdr_corroboration": [
            "PHT Sitrep 02: 161 communities impacted in Western",
            "NEOC Sitrep 06: State of Disaster declared",
            "IFRC DREF: 260 evac centres across Western",
            "UNOSAT: Simbo Island building damage assessment confirms severe damage",
        ],
    },
    "Choiseul": {
        "overall_phase": 3,
        "severity_label": "Phase 3 – Moderate impact",
        "confidence": "high",
        "source": "IDA field assessment",
        "justification": (
            "State of Disaster declared. Sasamunga Hospital ~95% damaged (PHT "
            "Sitrep 02). Health system severely disrupted. Widespread housing "
            "damage but less extreme than Western Province. Food gardens and "
            "water sources damaged. IDA wards classified Phase 2–3."
        ),
        "pillar_scores": {
            "housing": 3, "displacement": 3, "wash": 3,
            "food_security": 3, "health": 4, "mortality": 1,
        },
        "ward_phases": {
            "Tepazaka": 3, "Katupika": 3, "Vagena": 3,
            "Boeboe": 2, "Susuka": 2,
        },
        "sdr_corroboration": [
            "PHT Sitrep 02: Sasamunga Hospital 95% damaged",
            "NEOC Sitrep 06: State of Disaster declared",
            "MEHRD: Schools in Choiseul among 79 damaged",
        ],
    },
    "Rennell-Bell": {
        "overall_phase": 3,
        "severity_label": "Phase 3 – Moderate impact",
        "confidence": "low",
        "source": "IDA field assessment (limited records)",
        "justification": (
            "Single-community IDA record but showing significant impact on "
            "food security and health access. Remote atoll communities highly "
            "vulnerable. Limited coping capacity. Phase 3 assigned despite "
            "low sample size due to demonstrated food and health disruption."
        ),
        "pillar_scores": {
            "housing": 2, "displacement": 2, "wash": 3,
            "food_security": 4, "health": 4, "mortality": 1,
        },
        "ward_phases": {
            "West Rennell": 3,
        },
        "sdr_corroboration": [
            "Limited SDR data for Rennell-Bell",
            "Remote atoll communities with known vulnerability",
        ],
    },
}

# ── SDR-derived severity estimates for gap provinces ──
# Based on comprehensive review of ALL SDR sources:
#   - PHT Sitrep 02 (24 Apr 2026) — primary
#   - NEOC Sitreps 01–06 (7 Apr – 22 Apr)
#   - MEHRD Education Sitreps 1–4
#   - IFRC DREF MDRSB007 (22 Apr)
#   - UNFPA Response Plan (16 Apr)
#   - PHT Flash Update (12 Apr)
#
# Methodology: Each pillar scored 1–5 based on SDR indicators, then weighted
# composite computed. Where data is insufficient for a pillar, scored as 1
# (no evidence of impact) with reduced confidence.
#
# NOTE: When IDA field assessment becomes available for these provinces,
# SDR-derived severity will be substituted with IDA field-derived phases.

SDR_SEVERITY_ESTIMATES = {
    "Isabel": {
        "overall_phase": 2,
        "severity_label": "Phase 2 – Low impact",
        "confidence": "low",
        "source": "NEOC Sitrep 05 (15 Apr); PHT Sitrep 02 (24 Apr); IOM NFI pre-positioning",
        "justification": (
            "NEOC Sitrep 05 reported food garden losses in 17+ communities in "
            "Isabel Province. IOM pre-positioned NFIs (270 WASH kits, 280 blankets, "
            "270 tarpaulins) indicating anticipated impacts. MHMS reported "
            "'moderate impacts in other provinces' beyond Western/Choiseul. "
            "Isabel had NOT submitted formal damage updates to NEOC as of 22 Apr. "
            "Phase 2 assigned: confirmed food/livelihood impacts but no evidence "
            "of mass displacement or health system failure. May warrant Phase 3 "
            "once IDA field data arrives."
        ),
        "pillar_scores": {
            "housing": 2, "displacement": 1, "wash": 2,
            "food_security": 3, "health": 2, "mortality": 1,
        },
        "sector_indicators": {
            "shelter": "NFIs pre-positioned (270 WASH kits, 280 blankets, 270 tarps); structural damage confirmed in coastal communities",
            "health": "No specific facility damage reported; moderate impacts mentioned by MHMS",
            "education": "Not among 79 schools with detailed damage assessment",
            "wash": "Groundwater contamination risk from storm surge in coastal areas; no quantified data",
            "food_security": "Food garden losses in 17+ communities (NEOC Sitrep 05); subsistence agriculture disrupted",
            "protection": "No displacement formally recorded; pre-emptive evacuation not confirmed",
        },
        "estimated_affected_pct": 0.25,  # 25% of province population
        "sdr_sources_reviewed": [
            "NEOC Sitrep 05 (15 Apr): '17+ communities report food garden damage in Isabel'",
            "PHT Sitrep 02 (24 Apr): 'moderate impacts in other provinces'",
            "IOM NFI distribution: Isabel included in pre-positioning",
        ],
    },
    "Guadalcanal": {
        "overall_phase": 1,
        "severity_label": "Phase 1 – Minimal impact",
        "confidence": "low",
        "source": "PHT Sitrep 02 (24 Apr); MEHRD Sitrep 4 (17 Apr); NEOC Sitrep 06 (22 Apr)",
        "justification": (
            "Guadalcanal mentioned alongside Western/Choiseul in MEHRD school "
            "damage reports (79 schools across 3 provinces). However, PEOC "
            "(Provincial Emergency Operations Centre) activation was precautionary "
            "only. No State of Disaster declared. No displacement data, no shelter "
            "need quantified, no health facility damage reported for Guadalcanal "
            "specifically. School damage contribution not disaggregated but likely "
            "minor (majority in Western/Choiseul). Phase 1 assigned: impacts "
            "limited to minor infrastructure damage without humanitarian "
            "consequences requiring emergency response."
        ),
        "pillar_scores": {
            "housing": 1, "displacement": 1, "wash": 1,
            "food_security": 1, "health": 1, "mortality": 1,
        },
        "sector_indicators": {
            "shelter": "No shelter damage quantified for Guadalcanal province",
            "health": "No facility damage reported; services remain functional",
            "education": "Minor school damage (part of 79 schools across 3 provinces); not disaggregated",
            "wash": "No WASH damage reported for Guadalcanal",
            "food_security": "No food supply disruption reported",
            "protection": "PEOC precautionary activation only; no displacement recorded",
        },
        "estimated_affected_pct": 0.05,  # 5% of province population (minimal/precautionary)
        "sdr_sources_reviewed": [
            "MEHRD Sitrep 4 (17 Apr): Guadalcanal in list of affected provinces for schools",
            "NEOC Sitrep 06 (22 Apr): PEOC activation mentioned",
            "PHT Sitrep 02 (24 Apr): No Guadalcanal-specific damage data",
        ],
    },
    "Central": {
        "overall_phase": 1,
        "severity_label": "Phase 1 – Minimal impact",
        "confidence": "very low",
        "source": "PHT Sitrep 02 (24 Apr); NEOC Sitrep 06 (22 Apr)",
        "justification": (
            "Central Province mentioned only in passing across all SDR reports "
            "reviewed. MHMS general reference to 'moderate impacts in other "
            "provinces' (WASH section) does not provide any quantified data for "
            "Central specifically. No damage assessments, no displacement data, "
            "no school/health/shelter reports for Central. TC Maila's track "
            "primarily affected Western and Choiseul with the eye passing north; "
            "Central Province is geographically distant from the most intense "
            "winds. Phase 1 assigned: insufficient evidence of humanitarian "
            "impact requiring emergency response."
        ),
        "pillar_scores": {
            "housing": 1, "displacement": 1, "wash": 1,
            "food_security": 1, "health": 1, "mortality": 1,
        },
        "sector_indicators": {
            "shelter": "No damage data available",
            "health": "No facility damage reported",
            "education": "Not among provinces with school damage reported",
            "wash": "'Moderate impacts' mentioned generally; no quantified data",
            "food_security": "No food supply disruption reported for Central",
            "protection": "No displacement recorded or evacuation centres",
        },
        "estimated_affected_pct": 0.05,  # 5% of province population (precautionary)
        "sdr_sources_reviewed": [
            "PHT Sitrep 02 (24 Apr): No Central-specific data",
            "NEOC Sitrep 06 (22 Apr): Mentioned in passing only",
            "All MEHRD reports: Central not listed",
        ],
    },
}

# ── SDR vs IDA comparison data ──
SDR_IDA_COMPARISON = {
    "sdr_estimates": {
        "PHT Sitrep 02 (24 Apr)": {"total_affected": 150000, "shelter_need": 31000},
        "WASH Sector (PHT Sitrep 02)": {"total_affected": 120000, "shelter_need": 31900},
        "NEOC (15 Apr)": {"total_affected": 73000},
        "IFRC DREF (22 Apr)": {"total_affected": 120000, "shelter_need": 31000},
    },
    "key_sdr_indicators": {
        "evacuation_centers": 260,
        "communities_impacted_western": 161,
        "schools_damaged": 79,
        "schools_severely_damaged": 13,
        "health_facilities_damaged": 21,
        "hh_toilets_damaged": 1500,
        "displaced_recorded_iom": 844,
        "pregnant_women_affected": 3640,
        "students_affected": 15800,
        "learners_out_of_school": 13330,
    },
    "provinces_under_state_of_disaster": ["Western", "Choiseul"],
}
