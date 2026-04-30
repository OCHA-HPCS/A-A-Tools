# LLM Prompt – Typhoon Sinlaku: Chuuk State Humanitarian Situation Analysis

## Instructions

You are a humanitarian information analyst working for OCHA (United Nations Office for the Coordination of Humanitarian Affairs). Your task is to draft a **Humanitarian Situation Analysis** focused exclusively on **Chuuk State, Federated States of Micronesia (FSM)** following Typhoon Sinlaku.

**You MUST use the attached template (`sa-template.md`).** Follow the template's structure exactly — do not add, remove, or reorder sections. Fill in every section with substantive content based on the data sources listed below and any additional sources you can find.

### Data Hierarchy — READ THIS FIRST

**The IDA (Initial Damage Assessment) is now COMPLETE (40/40 municipalities) and is the PRIMARY data source for this analysis.** The IDA-derived intersectoral severity assessment (Section 5) is the AUTHORITATIVE severity reference. All severity phase assignments come from the IDA analysis and must not be overridden.

**Data priority order:**
1. **IDA Field Assessment data** (Section 4) — Primary quantitative source for damage, displacement, health, mortality, and food security across all 40 municipalities
2. **IDA-derived Severity Assessment** (Section 5) — Authoritative severity phase assignments (Phase 1–4) for all 40 municipalities, based on weighted pillar analysis
3. **Copernicus EMS Satellite Imagery** (Section 6) — Corroborative structural damage data for 5 lagoon municipalities; validates and triangulates IDA findings
4. **SDR / CDEOC SitReps / IFRC reports** (Sections 2–3) — SUPPLEMENTARY sources for triangulation, contextual narrative, response updates, and operational detail not captured by IDA
5. **Online sources / local media** (Section 7) — Additional triangulation, ground-truth, and real-time updates

**Key change from previous round:** The IDA was previously partial (29/40 municipalities). It is now complete with data from ALL 40 municipalities (39 via IDA field assessment + 1 via SDR triangulation). Weno, Tonoas, Tol, Polle, Ettal, Moch, Nema, Houk, Polowat, Ruo, and Murillo now have data. Several severity phases have been REVISED based on the complete IDA analysis — use the updated severity assignments in Section 5, NOT the previous round's ratings.

## Geographic Focus

This analysis covers **Chuuk State only** — one of the four states of the Federated States of Micronesia. Chuuk State comprises **40 municipalities** organized into:

- **Chuuk Lagoon (16 municipalities, pop. ~36,500 est. 2024; 36,158 Census 2010):**
  - **Namoneas** (8 municipalities, pop. ~25,100): Weno (state capital, pop. ~14,000), Piis-Penau, Fono, Tonoas, Fefen, Siis, Uman, Parem
  - **Faichuk** (8 municipalities, pop. ~11,400): Eot, Udot, Romanum, Fanapanges, Wonei, Paata, Tol, Polle
- **Outer Islands (24 municipalities, pop. ~12,600 est. 2024; 12,496 Census 2010):**
  - **Mortlocks** (11 municipalities, pop. ~5,700): Nema, Losap, Piis-Emwar, Namoluk, Ettal, Lekinoch, Oneop, Satowan, Kuttu, Moch, Ta
  - **Northwest** (13 municipalities, pop. ~6,900): Houk, Polowat, Pollap, Tamatam, Makur, Onoun, Onou, Unanu, Piherech, Nomwin, Fananu, Ruo, Murillo

**Total Chuuk State population:** ~49,100 (2024 est.); 48,654 (2010 Census)

*Population source: FSM Division of Statistics, 2010 Census of Population and Housing (via OCHA COD-PS FSM, HDX). 2024 state estimate derived from CIA World Factbook FSM total (99,603) × 49.3% Chuukese/Mortlockese ethnic share. Regional 2024 figures proportionally scaled (×1.009).*

## Data Sources

### 1. Primary Sources — READ THESE FIRST

The following are **verified, accessible primary source URLs**. Read each one and extract all relevant data:

**FSM Government:**
- FSM Presidential Emergency Declaration — President Simina declares national emergency, activates National Disaster Committee, deploys vessels: https://gov.fm/presidential-emergency-declaration-typhoon-sinlaku/

**IFRC / Micronesia Red Cross:**
- IFRC/Micronesia Red Cross — FSM Cyclone 04-2026 Typhoon Sinlaku operational report (15 Apr) — 34,000 affected, 1 death in Tonowas, 1 missing at sea, 100 displaced in 3 shelters, near-total blackout, hospitals on backup power, damage in Weno/Fananu/Piherarh/Tamatam/Onoun/Fanapanges/Parem/Uman, Ms. Chief Mailo fuel vessel overturned with 4,000 gallons posing environmental threat: https://reliefweb.int/attachments/0bb5dc9f-09ed-4571-ba64-5c5fd8957ec6/FSM%20Cyclone%20-%2004-2026%20-%20Typhoon%20Sinlaku.pdf

**CDEOC SitRep No. 7 (NEW — 25 April 2026):**
- CDEOC Situation Report No. 7 — Covers 19–24 April 2026. Key new information: FSM Government official request for international assistance to UN RC (food insecurity, water, information management); US released USD 250,000 to DECEM + USD 500,000 to IOM; under CoFA, US will lead full reconstruction via Joint Disaster Assessment (JDA) building on IDA; reverse osmosis and jerry cans prioritised; fuel situation stabilised but pricing remains concern; degraded port/wharf infrastructure risks future livelihood; damaged commercial vessels in Weno port risk oil pollution: https://reliefweb.int/node/4209XXX
  - **Priorities:** Emergency food/water provision, WASH capacity (reverse osmosis + rain catchment repair), restore services/utilities, fuel access for populations and responders

**ABC Australia:**
- ABC Australia Pacific Beat — Chuuk typhoon aftermath: fuel/water shortages preventing movement to Weno, government facilities without running water, contaminated catchments (16 Apr): https://www.abc.net.au/pacific/programs/pacificbeat/chuuk-typhoon/106574680
- ABC Australia Pacific Beat — "Chuuk: Typhoon Sinlaku aftermath and aid response" (19 Apr) — dock damaged, two local ships sunk and leaked oil, ~50% mainland power restored, outer islands still without electricity: https://www.abc.net.au/pacific/programs/pacificbeat/chuuk/106582464

**Local and Regional Media:**
- Pacific Island Times — "Sinlaku leaves one dead, one missing and trails of destruction in Chuuk" (14 Apr) — 15–20 inches of rain, flooding, landslides, Weno hit hardest, roads blocked by uprooted trees, hospital on backup power, pier damaged/destroyed: https://www.pacificislandtimes.com/post/sinlaku-leaves-one-dead-one-missing-and-trails-of-destruction-in-chuuk
- Vital FSMPC — Progress update on typhoon impact and service restoration in Chuuk (17 Apr) — safe discharge of ~13,000 barrels fuel, some assets ready for operations; by 22 Apr resumed diesel deliveries to CPUC: https://vitalenergy.fm/vital-fsm-petroleum-corporation-provides-progress-update-on-typhoon-impact-and-service-restoration-in-chuuk/

**International Organizations:**
- IOM Regional — "Back-to-Back Extreme Weather Events Batter Pacific" (22 Apr) — IOM distributing tarpaulins, blankets, kitchen sets, hygiene kits, jerry cans, water purification units; operations supported by Govts of Australia, Japan, US, and KOICA: https://reliefweb.int/report/solomon-islands/back-back-extreme-weather-events-batter-pacific-iom-urges-greater-preparedness
- Direct Relief — "Direct Relief Responds to Typhoon in the North Pacific" (18 Apr): https://www.directrelief.org/2026/04/direct-relief-responds-to-typhoon-in-the-north-pacific/
- U.S. Embassy FSM — "United States Provides Emergency Disaster Assistance for Victims of Super Typhoon Sinlaku" (23 Apr) — Ambassador Johnson, DECEM, IOM, UN RC joint relief packaging; Trump Administration delivering shelter, water, relief supplies via Compact of Free Association: https://fm.usembassy.gov/united-states-provides-emergency-disaster-assistance-for-victims-of-super-typhoon-sinlaku/

**SDR Folder Documents (Google Drive — key Chuuk items):**
- UNDAC Debrief Chuuk State (24 Apr) — national emergency declaration triggered international assistance; funding: $250K to DECEM, $500K to IOM, $400K from ADB to DECEM; 31/40 municipalities completed IDA; fuel dock and airport storage repaired but Vital rejecting price cap; two damaged cargo vessels out of service; JMAS divers inspecting; port rehabilitation needed: in SDR folder
- UNDAC Debrief Chuuk State (23 Apr) — UNICEF field mission to 5 Faichuk schools: heavy damage; Copernicus satellite imagery grading completed for 4 main islands; IDA infographics; Ms. Chief Mailo: defueling urgently needed; fuel $3M/month to maintain price cap; US committing to infrastructure repair: in SDR folder
- IOM Asia Pacific (24 Apr) — 3 large generators and fuel delivered to Weno powering EOC and local radio; significant infrastructure damage; rebuilding materials must go via barges/skiffs: in SDR folder
- WHO WPRO (24 Apr) — early recovery support; WHO staff deploying to Chuuk for field assessments; rapid delivery of medical supplies; Chinese Medical Team deployed 19 Apr: in SDR folder
- UNICEF Pacific (20 Apr) — emergency supplies: school-in-a-box kits, tents, WASH dignity kits, water filters; 6 drums gasoline for MRCS/NDMO operations; 200 Sawyer portable water filtration systems: in SDR folder
- IFRC Instagram (23 Apr) — DREF funds released to support Typhoon Sinlaku operation in FSM: in SDR folder

**Reference:**
- NASA Applied Sciences — Typhoon Sinlaku April 2026 disaster activation — satellite-derived damage products shared with FEMA and Red Cross: https://appliedsciences.nasa.gov/what-we-do/disasters/disasters-activations/typhoon-sinlaku-april-2026
- Global Disaster Alert and Coordination System (GDACS) — Virtual OSOCC discussion for FSM Typhoon Sinlaku from 14 Apr: https://vosocc.unocha.org/vousers.aspx

**Meteorological:**
- NWS Guam forecast discussions for storm track affecting Chuuk
- Joint Typhoon Warning Center (JTWC) advisories

### 2. Automated SDR Downloads (ReliefWeb)

**24 reports** have been downloaded from the ReliefWeb disaster page [TC-2026-000050-FSM](https://reliefweb.int/disaster/tc-2026-000050-fsm). Key Chuuk-relevant reports with their original ReliefWeb links:

**CDEOC Situation Reports (Government of FSM):**
- CDEOC SitRep No. 1 (10 Apr 2026): https://reliefweb.int/node/4207218
- CDEOC SitRep No. 2 (11 Apr 2026): https://reliefweb.int/node/4207219
- CDEOC SitRep No. 3 (12 Apr 2026): https://reliefweb.int/node/4207222
- CDEOC SitRep No. 4 (15 Apr 2026): https://reliefweb.int/node/4208939
- CDEOC SitRep No. 5 (16 Apr 2026): https://reliefweb.int/node/4208940
- CDEOC SitRep No. 6 (16 Apr 2026): https://reliefweb.int/node/4208942
- CDEOC SitRep No. 7 (25 Apr 2026): https://reliefweb.int/report/micronesia-federated-states/federated-states-micronesia-cdeoc-situation-report-no-7-tropical-storm-sinlaku-chuuk-state-april-25-2026

**IFRC / Micronesia Red Cross Society:**
- FSM Cyclone 04-2026 Typhoon Sinlaku — Field Report #1 (16 Apr 2026): https://reliefweb.int/node/4207970
- FSM Cyclone 04-2026 Cyclone Sinlaku #2 — Field Report #2 (19 Apr 2026): https://reliefweb.int/node/4208254
  - **Updated figures:** 4 dead (Government), 34,000 affected, Cat 5 (185 mph), 75% power distribution damage, hospital on backup, DREF requested, both Government and NS request international assistance

**MapAction:**
- FSM Population per Municipality map (18 Apr 2026): https://reliefweb.int/node/4208265
- FSM Country Overview with Elevation (16 Apr 2026): https://reliefweb.int/node/4207961

**USA / CNMI / Guam (context):**
- USA Super Typhoon Sinlaku #2 — American Red Cross (17 Apr 2026): https://reliefweb.int/node/4208253
- FEMA Emergency Declaration for CNMI (12 Apr 2026): https://reliefweb.int/node/4207446

> **Note:** The full ReliefWeb disaster page lists 36 reports total (25 with PDF attachments, 11 news articles without PDFs). Last checked: 27 April 2026.

### 3. Google Drive — Additional Situational Awareness Documents

A shared Google Drive folder contains additional PDF documents:

📁 **Link:** https://drive.google.com/drive/folders/1-s_BJpOuTwXDBqN-1N8uXvnMbAQ9sFTl?usp=sharing

> **NOTE ON SDR ROLE:** The Google Drive folder and ReliefWeb SDR downloads (Sections 2–3) are now **SUPPLEMENTARY** to the IDA data. The IDA (Section 4) is complete with 40/40 municipalities and is the primary quantitative source. SDR reports (CDEOC SitReps, IFRC Field Reports) provide:
> - **Contextual narrative** and operational detail not captured by IDA forms
> - **Response tracking** — aid deliveries, actor activities, coordination updates
> - **Triangulation** — cross-checking IDA findings against independent field reports
> - **Timeline context** — sequence of events, milestones, and evolving situation
>
> **You MUST also actively search and source additional information from:**
> - **Local and regional media** (see Section 7 for specific outlets)
> - **Government sources** (FSM gov.fm, CDEOC, state government channels)
> - **Social media** (Facebook community groups, government social media posts)
> - **Pacific regional news** (RNZ Pacific, ABC Australia Pacific, Pacific Island Times, etc.)
>
> **Triangulate across all sources.** The IDA+severity data is the analytical backbone. Cross-reference IDA findings against SDR reports, satellite data, local media, and social media. Where IDA data and SDR figures differ, note the discrepancy and explain the likely reason (e.g., different time periods, different geographic scope, self-reported vs. third-party observation). Favour IDA for municipality-level impact data and SDR for narrative context.

### 4. IOM/DECEM Initial Damage Assessment (IDA) — COMPLETE (40/40 Municipalities)

The Initial Damage Assessment (IDA) using KoboToolbox is **complete** across all 40 municipalities of Chuuk State, led by IOM and the Government of FSM (DECEM — Department of Environment, Climate Change and Emergency Management), with IFRC oversight. As of 27 April 2026, data covers **all 40 municipalities** (39 via IDA field assessment + 1 via SDR triangulation for Nema).

**IDA Coverage: 40/40 municipalities assessed — FULL COVERAGE**

**IDA-Derived Severity Summary by Municipality (all 40, dated 27 April 2026):**

| Municipality | P-Code | Region | Sub-group | Severity | Weighted Score | Housing | Disp | WASH | Food | Health | Mort | Confidence | Satellite |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Phase 4 — High impact (10 municipalities):** |
| Tamatam | FM231 | NW | Pattiw | **4** | 4.05 | 5 | 2 | 5 | 4 | 5 | 3 | indicative | — |
| Udot | FM210 | Faichuk | Nomwisofo | **4** | 3.95 | 5 | 2 | 5 | 4 | 5 | 2 | indicative | — |
| Fananu | FM238 | NW | Hall | **4** | 3.85 | 5 | 2 | 5 | 4 | 5 | 1 | indicative | — |
| Uman | FM207 | Namoneas | S. Namoneas | **4** | 3.75 | 3 | 4 | 5 | 4 | 5 | 1 | indicative | ✓ Copernicus (45/54) + WFP (300/644) |
| Wonei | FM213 | Faichuk | Faichuk | **4** | 3.65 | 5 | 2 | 5 | 4 | 3 | 1 | indicative | — |
| Unanu | FM235 | NW | Namonuito | **4** | 3.65 | 4 | 4 | 5 | 3 | 3 | 1 | indicative | — |
| Fono | FM203 | Namoneas | N. Namoneas | **4** | 3.60 | 4 | 2 | 5 | 4 | 5 | 1 | indicative | — |
| Siis | FM206 | Namoneas | S. Namoneas | **4** | 3.60 | 4 | 2 | 5 | 4 | 5 | 1 | indicative | — |
| Parem | FM208 | Namoneas | S. Namoneas | **4** | 3.55 | 3 | 3 | 5 | 4 | 3 | 3 | indicative | ✓ Copernicus (10/10) |
| Tonoas | FM204 | Namoneas | S. Namoneas | **4** | 3.50 | 4 | 3 | 5 | 4 | 1 | 2 | indicative | ✓ Copernicus (16/77) + WFP (480/1066) |
| **Phase 3 — Moderate impact (16 municipalities):** |
| Paata | FM214 | Faichuk | Faichuk | **3** | 3.40 | 4 | 2 | 5 | 4 | 3 | 1 | indicative | — |
| Makur | FM232 | NW | Namonuito | **3** | 3.40 | 4 | 3 | 5 | 4 | 1 | 1 | indicative | — |
| Onou | FM234 | NW | Namonuito | **3** | 3.40 | 4 | 3 | 5 | 4 | 1 | 1 | indicative | — |
| Romanum | FM211 | Faichuk | Nomwisofo | **3** | 3.35 | 3 | 3 | 5 | 4 | 3 | 1 | indicative | — |
| Tol | FM215 | Faichuk | Faichuk | **3** | 3.35 | 4 | 4 | 5 | 1 | 3 | 1 | indicative | — |
| Losap | FM218 | Mortlocks | Upper Mort. | **3** | 3.15 | 2 | 4 | 5 | 3 | 3 | 1 | indicative | — |
| Onoun | FM233 | NW | Namonuito | **3** | 3.10 | 2 | 2 | 5 | 4 | 5 | 1 | indicative | — |
| Fefen | FM205 | Namoneas | S. Namoneas | **3** | 3.05 | 4 | 2 | 5 | 1 | 3 | 2 | indicative | ✓ Copernicus (100/149) + WFP (240/755) |
| Polle | FM216 | Faichuk | Faichuk | **3** | 3.05 | 5 | 2 | 1 | 4 | 5 | 1 | indicative | — |
| Eot | FM209 | Faichuk | Nomwisofo | **3** | 2.95 | 3 | 2 | 5 | 4 | 1 | 1 | indicative | — |
| Fanapanges | FM212 | Faichuk | Nomwisofo | **3** | 2.95 | 3 | 2 | 5 | 4 | 1 | 1 | indicative | — |
| Piis-Penau | FM202 | Namoneas | N. Namoneas | **3** | 2.90 | 3 | 3 | 5 | 1 | 3 | 1 | indicative | — |
| Piherech | FM236 | NW | Namonuito | **3** | 2.90 | 2 | 3 | 5 | 4 | 1 | 1 | indicative | — |
| Weno | FM201 | Namoneas | N. Namoneas | **3** | 2.70 | 4 | 3 | 1 | 4 | 1 | 2 | indicative | ✓ Copernicus (81/116) + WFP (1543/3775) |
| Nomwin | FM237 | NW | Hall | **3** | 2.55 | 2 | 2 | 5 | 3 | 1 | 1 | indicative | — |
| Nema | FM217 | Mortlocks | Upper Mort. | **3** | — | — | — | — | — | — | — | SDR-based | — |
| **Phase 2 — Low impact (11 municipalities):** |
| Ettal | FM221 | Mortlocks | Mid Mort. | **2** | 2.35 | 1 | 1 | 5 | 4 | 2 | 1 | high | — |
| Oneop | FM223 | Mortlocks | Lower Mort. | **2** | 2.35 | 1 | 1 | 5 | 2 | 3 | 3 | indicative | — |
| Murillo | FM240 | NW | Hall | **2** | 2.30 | 1 | 1 | 5 | 3 | 3 | 1 | indicative | — |
| Kuttu | FM225 | Mortlocks | Mid Mort. | **2** | 2.25 | 1 | 1 | 5 | 4 | 1 | 1 | indicative | — |
| Lekinoch | FM222 | Mortlocks | Lower Mort. | **2** | 2.20 | 1 | 3 | 5 | 1 | 1 | 1 | indicative | — |
| Piis-Emwar | FM219 | Mortlocks | Upper Mort. | **2** | 2.15 | 2 | 2 | 3 | 3 | 1 | 1 | high | — |
| Ta | FM227 | Mortlocks | Lower Mort. | **2** | 2.10 | 1 | 1 | 5 | 3 | 1 | 1 | indicative | — |
| Moch | FM226 | Mortlocks | Mid Mort. | **2** | 2.00 | 1 | 2 | 5 | 1 | 1 | 1 | indicative | — |
| Namoluk | FM220 | Mortlocks | Mid Mort. | **2** | 1.95 | 1 | 1 | 5 | 2 | 1 | 1 | indicative | — |
| Ruo | FM239 | NW | Hall | **2** | 1.80 | 1 | 1 | 5 | 1 | 1 | 1 | indicative | — |
| Pollap | FM230 | NW | Pattiw | **2** | 1.70 | 1 | 3 | 1 | 3 | 1 | 1 | indicative | — |
| **Phase 1 — Minimal impact (3 municipalities):** |
| Satowan | FM224 | Mortlocks | Lower Mort. | **1** | 1.20 | 1 | 2 | 1 | 1 | 1 | 1 | indicative | — |
| Polowat | FM229 | NW | Pattiw | **1** | 1.20 | 1 | 1 | 1 | 1 | 3 | 1 | indicative | — |
| Houk | FM228 | NW | Pattiw | **1** | 1.00 | 1 | 1 | 1 | 1 | 1 | 1 | indicative | — |

**Key analytical observations:**
- **No Phase 5 municipalities.** The highest weighted score is Tamatam (4.05) and Udot (3.95), both Phase 4. Udot was previously Phase 5 based on 100% housing destruction — the IDA-derived pillar analysis moderated this to Phase 4 based on the full intersectoral assessment.
- **Weno (state capital, pop. ~14,000) is Phase 3** (weighted=2.70). Despite Housing=4 and Food=4, the WASH=1 and Health=1 pillar scores lower the overall weighted severity. Satellite data corroborates damage (81/116 structures damaged).
- **WASH is the dominant driver** — 33 of 40 municipalities have WASH=5 (catastrophic), reflecting near-universal contamination of rainwater catchments.
- **10 municipalities at Phase 4** are concentrated in Namoneas (Fono, Tonoas, Siis, Uman, Parem), Faichuk (Udot, Wonei), and Northwest (Tamatam, Unanu, Fananu).
- **Mortlocks are least affected** — 8 of 11 Mortlock municipalities are Phase 1–2, with only Nema (Phase 3, SDR-based) and Losap (Phase 3) at higher severity.

**Coverage by region (COMPLETE):**
- Chuuk Lagoon — Namoneas: **8 of 8** municipalities (all IDA)
- Chuuk Lagoon — Faichuk: **8 of 8** municipalities (all IDA)
- Mortlocks: **11 of 11** municipalities (10 IDA + 1 SDR for Nema)
- Northwest: **13 of 13** municipalities (all IDA)

### 5. Severity Assessment — IDA-Derived (Authoritative)

The intersectoral severity assessment for all 40 municipalities has been derived from the complete IDA data using a weighted pillar methodology. **This is the authoritative severity reference — use these phases as fixed inputs throughout the report.**

📄 **Severity CSV:** `data/events/sinlaku-fsm/severity/chuuk_severity.csv` (40 rows, dated 27 April 2026)

> **IMPORTANT:** The severity phase assignments below are final. **Do NOT modify, re-derive, or override** any severity rating. Use the severity data as fixed analytical inputs throughout the report.

**Severity Distribution (27 April 2026, 40/40 municipalities):**

| Phase | Classification | Municipalities | % of Total | Population | % of Pop |
|---|---|---|---|---|---|
| **4** | Phase 4 — Emergency | **10** | 25% | **10,831** | 22% |
| **3** | Phase 3 — Moderate impact | **16** | 40% | **29,832** | 61% |
| **2** | Phase 2 — Low impact | **11** | 28% | **5,856** | 12% |
| **1** | Phase 1 — Minimal impact | **3** | 8% | **2,576** | 5% |

**Key changes from previous severity assessment (24 April, 29/40 munis):**
- **No Phase 5 municipalities.** Udot was previously Phase 5 (Catastrophe) based on 100% housing destruction alone. The complete IDA-derived pillar analysis assigns Udot Phase 4 (weighted=3.95) — the intersectoral score accounts for all 6 pillars, not just housing.
- **Weno (state capital) is Phase 3** (weighted=2.70), not Phase 4 as previously estimated from SDR alone. IDA data shows Housing=4 and Food=4 but WASH=1 and Health=1.
- **Several municipalities downgraded** from previous SDR-based estimates: Fefen P4→P3, Fanapanges P4→P3, Romanum P4→P3, Makur P4→P3, Onou P4→P3, Piherech P4→P3, Onoun P4→P3, Paata P4→P3, Piis-Penau P3→P3 (same).
- **Chuuk State overall is now Phase 3** (majority of municipalities and 61% of population at Phase 3), though 10 Phase 4 municipalities (22% of population) require emergency response.

**Severity by Region (updated 27 April 2026, complete IDA):**

| Region | Munis | Pop | Avg Severity | Worst Pillar | Phase Distribution |
|---|---|---|---|---|---|
| Namoneas | 8 | 25,076 | **3.6** | WASH (4.5) | Ph4: 5, Ph3: 3 |
| Faichuk | 8 | 11,406 | **3.2** | WASH (4.5) | Ph4: 2, Ph3: 6 |
| Northwest | 13 | 6,880 | **2.7** | WASH (4.1) | Ph4: 3, Ph3: 5, Ph2: 3, Ph1: 2 |
| Mortlocks | 11 | 5,733 | **2.1** | WASH (4.0) | Ph3: 2, Ph2: 8, Ph1: 1 |

> **Important analytical note:** WASH is the dominant severity driver across all regions — 33 of 40 municipalities have WASH scores of 4–5/5, reflecting near-universal contamination of rainwater catchments. This is consistent with typical post-cyclone freshwater contamination patterns in Pacific island settings.

### 6. Copernicus EMS Satellite Imagery Analysis

Copernicus Emergency Management Service (EMS) has completed a post-event damage assessment for Chuuk Lagoon. The analysis covers **5 municipalities** in the Chuuk Lagoon — including **Weno** and **Tonoas**, the two most populous municipalities. IDA data is now available for all 5 of these municipalities, so satellite data serves as **corroborative triangulation** rather than gap-filling.

**Data location:** `data/events/sinlaku-fsm/sat-imagery/processed/`

**Coverage:** Bounding box lat 7.287°–7.463°N, lon 151.785°–151.901°E — covering the main Chuuk Lagoon islands (Weno, Tonoas, Fefen, Uman, Parem). Does NOT cover outer islands (Mortlocks, Northwest) or other lagoon islands (Udot, Faichuk group).

**Builtup Damage Assessment — 413 structures assessed:**

| Municipality | Total Points | Destroyed | Damaged | Possibly Damaged |
|---|---|---|---|---|
| Fefen | 149 | 19 | 81 | 49 |
| Weno | 116 | 24 | 57 | 35 |
| Tonoas | 77 | 0 | 16 | 61 |
| Uman | 54 | 22 | 23 | 9 |
| Parem | 10 | 6 | 4 | 0 |
| Unmatched (coastal/lagoon) | 7 | 1 | 4 | 2 |
| **TOTAL** | **413** | **72** | **185** | **156** |

**By structure type:**
- Residential: 211 (30 destroyed, 86 damaged, 95 possibly damaged)
- Unclassified: 153 (28 destroyed, 87 damaged, 38 possibly damaged)
- Not Applicable: 47 (14 destroyed, 12 damaged, 21 possibly damaged)
- Non-residential: 2 (0 destroyed, 0 damaged, 2 possibly damaged)

**Observed Area Analysis:**
- Total observed area: 1,145.2 hectares across 1,206 polygons
- **Landslide areas identified:** 45 polygons (10.0 ha)
- **Tree cover loss:** 1,161 polygons (1,135.2 ha) — indicates severe vegetation destruction across lagoon islands

**Transport Infrastructure:**
- 354 road/transport segments assessed, totaling **103.1 km**

**Key analytical notes for the LLM:**
- **Weno satellite corroborates IDA:** Weno (pop. ~14,000) now has IDA data (3,050 houses assessed, 900 destroyed). Satellite shows 116 structures assessed (24 destroyed) — satellite significantly underestimates lightweight Pacific island structures but confirms widespread damage patterns. Both sources support Phase 3 severity for Weno.
- **Tonoas satellite corroborates IDA:** Tonoas now has IDA data (850 houses assessed, 342 destroyed). Satellite shows 77 points (0 destroyed, 16 damaged, 61 possibly damaged). Satellite underestimates are expected. Both sources confirm Phase 4 severity for Tonoas.
- **IDA vs satellite comparison for all 5 municipalities:** For all 5 satellite-covered municipalities (Weno, Tonoas, Fefen, Uman, Parem), both IDA and satellite data now exist. The satellite consistently detects fewer "destroyed" structures than IDA self-reports (e.g., Fefen: satellite 19 vs IDA 150 destroyed; Weno: satellite 24 vs IDA 900 destroyed). This is expected — satellite photo-interpretation underestimates destruction compared to ground survey, especially for lightweight Pacific island structures.
- **Tree cover loss (1,135 ha) is a proxy for agricultural damage:** The massive vegetation destruction visible from satellite validates the food security concerns. Breadfruit, banana, coconut, and taro plantations have been severely impacted.
- **Landslide risk:** 45 landslide polygons detected, predominantly on Weno and Tonoas hillsides. This is relevant for access constraints (road blockages) and secondary hazard risk.

> **IMPORTANT:** Satellite data is a complement to, not a replacement for, IDA. Satellite detects structural damage visible from above but misses interior damage, displacement, health impacts, and service disruption. The IDA self-reported data captures a broader picture. Use both sources together for triangulation, noting where they converge (high damage in Weno, Tonoas, Fefen, Uman) and where they diverge in scale (satellite consistently underestimates destruction of lightweight structures).

### 7. Additional Online Searches — CRITICAL FOR COMPREHENSIVE ANALYSIS

> **The formal sources (Sections 1–5) provide only a limited baseline.** The bulk of the operational detail, ground-truth information, and updated figures MUST come from the searches below. Treat this section as equally important to the formal sources — not as an afterthought.

After reading the verified sources above, **actively and thoroughly search** for newer and more detailed content:
- **ReliefWeb** (reliefweb.int) — search "Typhoon Sinlaku FSM" or "Chuuk typhoon"
- **OCHA** (unocha.org) — any Pacific flash appeal or situation update
- **IOM** (iom.int) — displacement tracking in FSM
- **UNICEF, WHO** — Pacific emergency updates
- **Pacific Islands Emergency Management Alliance (PIEMA)**, Pacific Community (SPC)
- **FSM Information Services** (fsmis.fm) — government updates
- **Chuuk State government** — any CDEOC situation reports
- **Radio New Zealand** (rnz.co.nz) — Pacific news coverage
- **Pacific Islands Forum**, Pacific Disaster Center (PDC Global)

**Search strategy:** Search for "Typhoon Sinlaku Chuuk," "FSM cyclone 2026," "Chuuk typhoon," "Chuuk disaster." Check for content published between **8 April 2026** (storm formation) and the **current date**. Prioritise the most recent reports.

**Priority search focus — specifics needed to replace generic reporting:**

Existing sources provide high-level damage summaries but lack operational specifics. **Actively search local and regional media** for granular detail on the following:

1. **Access constraints (critical gap):**
   - Current status of Weno port/dock — is it operational? Can cargo vessels offload? What is the underwater debris situation?
   - Which specific roads on Weno are cleared vs. still impassable? Has road-clearing progressed since 12 April?
   - Boat access to outer islands — which routes are running? Are government patrol boats operational? What is the fuel situation for inter-island boats?
   - Air access — is Chuuk International Airport (Weno) operational? Are any charter or military flights reaching outer islands?

2. **Power and water restoration timeline:**
   - Has CPUC (Chuuk Public Utilities Corporation) restored power beyond Feeders 3 & 4? What percentage of Weno now has power?
   - Is the hospital still on backup generators? How long can fuel reserves sustain them?
   - Status of water supply — are catchments being decontaminated? Are Sawyer filters being distributed?

3. **Outer island contact:**
   - Has communication been re-established with any outer islands since the Starlink deployment on 19 April?
   - Have patrol boats or assessment teams reached the Mortlock Islands, Northwest Islands?
   - Are there updated damage/casualty figures from outer islands?

4. **Environmental hazard update:**
   - Ms. Chief Mailo and Ballina vessels — has EPA placed containment booms? Any fuel leakage confirmed?
   - Status of contaminated water catchments — any water quality testing underway?

5. **Relief logistics:**
   - Did the ship from Pohnpei (3,000 bottles water, 1,000 sacks rice, MRCS supplies) arrive? When?
   - Any additional supply shipments planned or en route?
   - Status of the DREF application — has it been approved?

6. **Civil unrest and protection:**
   - CDEOC SitRep No. 3 mentioned "community stress" and civil unrest over supply shortages — any updates on this?
   - Any reports of looting, security incidents, or gender-based violence in shelters?

**Local/regional media sources to check:**
- **The Kaselehlie Press** (kaselehliepress.com) — FSM's main newspaper
- **Marianas Variety** (mvariety.com) — covers Micronesia region
- **Pacific Daily News** (guampdn.com) — Guam-based, covers FSM
- **Pacific Island Times** (pacificislandtimes.com)
- **Islands Business** (islandsbusiness.com)
- **ABC Australia Pacific** (abc.net.au/pacific) — already cited; check for follow-up stories
- **RNZ Pacific** (rnz.co.nz/international/pacific-news)
- **Chuuk community Facebook groups** — CDEOC and community members have been posting updates via social media (noted in SitReps)
- **FSM Government social media** (gov.fm, FSM Information Services)
- **FEMA** (fema.gov) — any updates on CNMI/Guam that mention FSM coordination

## Critical Information to Include (from IDA Analytical Report + SDR — do NOT omit)

### IDA Analytical Report Key Narratives (27 April 2026)

The attached IDA Analytical Report (`Analytical_Report_Chuuk_27042026-10h30CET.docx`) provides the complete quantitative analysis. Integrate these key narratives into the SA:

**Overall Scale:**
- **40/40 municipalities assessed** (39 IDA + 1 SDR-based)
- **8,106 houses assessed**, of which **7,552 (93%) sustained damage** — including **2,817 destroyed (35%)**
- **13,158 people displaced** (24% of assessed population)
- **9 deaths, 5 injured, 1 missing** reported across all municipalities
- **34,000 people affected** across Chuuk State (CDEOC/IFRC)

**Housing Damage (IDA, updated totals — 40 municipalities):**
- Municipalities with **≥80% housing damage**: Fono (100%), Tonoas (98%), Siis (100%), Udot (100%), Wonei (100%), Tamatam (100%), Unanu (100%), Fananu (100%)
- **Weno**: 3,050 houses assessed — 900 destroyed, 1,500 major, 650 minor, 0 OK (100% damaged)
- **Tonoas**: 850 houses assessed — 342 destroyed, 344 major, 150 minor, 14 OK (98% damaged)
- **Tol**: 809 houses assessed — 216 destroyed, 324 major, 161 minor, 108 OK (87% damaged)
- **Udot**: ALL 655 houses destroyed (100%)

**Displacement:**
- **13,158 displaced** (24% of assessed population across 40 munis)
- Highest displacement: **Weno 3,990** (22%), **Tol 3,240** (63%), **Uman 1,779** (68%), **Tonoas 1,507** (35%)
- Municipalities with ≥50% displacement: Uman (68%), Unanu (64%), Tol (63%), Losap (52%)

**WASH Crisis:**
- **33 of 40 municipalities** have WASH scores 4–5/5 (critical/catastrophic)
- Near-universal contamination of rainwater catchments consistent with post-cyclone freshwater contamination
- WASH is the dominant severity driver across ALL four regions

**Food Security:**
- **22 IDA records** report food supply ≤1 week, indicating acute food insecurity requiring immediate response
- Critical food insecurity (score 4–5/5) in: Fono, Tonoas, Siis, Uman, Parem, Udot, Wonei, Tamatam, Fananu, Weno, Eot, Fanapanges, Paata, Polle, Makur, Onoun, Onou, Piherech
- Municipalities with <1 week food: Fono, Tonoas, Siis, Uman, Udot, Wonei, Fananu, Eot, Fanapanges, Paata, Onoun, Onou, Piherech

**Health & Casualties:**
- **9 deaths** total: Tonoas (2), Udot (2), Weno (1), Fefen (1), Parem (1), Tamatam (1), Oneop (1)
- **5 injured** (Tonoas)
- **1 missing** (Fefen)
- **1,332 sick** — predominantly Udot (1,000), Uman (127), Tonoas (115)
- **17 municipalities** report no access to health services
- Critical health scores (4–5/5): Fono, Siis, Uman, Udot, Tamatam, Fananu, Polle, Onoun, Polowat

**Geographic Patterns:**
- **Main islands more affected** (avg severity 3.4) than outer islands (2.4)
- **Southern Namoneas** is the most affected sub-group (avg severity 3.8, 5 municipalities, pop. 10,325)
- 3 outer island municipalities at Phase 4 — remoteness compounds response challenges
- WASH conditions are critical on outer islands (avg 4.0/5) due to limited freshwater infrastructure and saltwater intrusion

**Satellite Triangulation (Copernicus EMS + WFP/Vantor AI):**
- Satellite data available for 5 lagoon municipalities (Weno, Tonoas, Fefen, Uman, Parem)
- Copernicus detects fewer destroyed structures than IDA (expected — satellite underestimates lightweight Pacific structures)
- WFP/Vantor AI: Weno 40.9% damaged (1,543/3,775 structures), Uman 46.6% (300/644), Tonoas 45.0% (480/1,066)

### CDEOC SitRep No. 7 Key Updates (25 April 2026)

- FSM Government made **official request for international assistance** to UN RC — food insecurity, water, information management
- **US released USD 250,000 to DECEM** + **USD 500,000 to IOM**
- Under **Compact of Free Association (CoFA)**, US will lead full reconstruction via **Joint Disaster Assessment (JDA)** building on IDA
- **Reverse osmosis and jerry cans** prioritised for emergency response
- **Fuel situation stabilised** but pricing remains concern — government intervention unlikely to cover full cost increase
- Catastrophic damage to life support systems (food, water, shelter) particularly on remote islands
- **Degraded port and wharf infrastructure** risks threatening future livelihood and economic activity
- **Damaged commercial vessels in Weno port** risk oil pollution if fuel tanks breached
- Vast distances between islands make transportation extremely costly, compounded by global energy crisis

### Earlier SDR-Sourced Information (retain as triangulation context)

**Casualties and missing (SDR sources — cross-reference with updated IDA above):**
- **9 dead + 1 missing** (IDA data, 40/40 municipalities): Tonoas (2), Udot (2), Weno (1), Fefen (1), Parem (1), Tamatam (1), Oneop (1); 1 missing at sea (Fefen)
- Earlier SDR reports cited 4 dead (IFRC Field Report #2, 19 Apr; CDEOC SitRep No. 4, 15 Apr) — IDA data confirms higher toll
- **1,332 sick** (IDA) — predominantly Udot (1,000), Uman (127), Tonoas (115), likely waterborne illness from contaminated catchments
- Verify whether any additional casualty reports have emerged since 27 April

**Scale indicators:**
- **34,000 people affected** across Chuuk State (CDEOC/IFRC)
- **13,158 displaced** across 40 IDA-assessed municipalities; highest: Weno (3,990), Tol (3,240), Uman (1,779), Tonoas (1,507)
- **2,817 houses destroyed + 7,552 total damaged** (IDA, 40/40 munis, 8,106 houses assessed); 93% damage rate
- **Near-total power blackout** — 75% power distribution damage on Weno, 100% on Tonoas
- All schools suspended until further notice

**Environmental hazard:**
- **Ms. Chief Mailo** — vessel carrying 4,000 gallons of fuel lying on its side due to Sinlaku, posing environmental contamination threat (IFRC report). This is a significant secondary hazard requiring environmental mitigation.

**Specific municipalities with documented damage (CDEOC SitReps):**
- **Weno** — roads impassable, hospitals on backup power, government services suspended, water shortages, communications disruption
- **Tonoas (Tonowas)** — death reported, 100% power distribution damage
- **Fananu** — significant home/infrastructure damage (Northwest outer islands)
- **Piherech** — significant damage (Northwest/Namonuito outer islands)
- **Tamatam** — significant damage (Northwest/Pattiw outer islands)
- **Onoun** — significant damage (Northwest/Namonuito outer islands)
- **Fanapanges** — damage reported (Faichuk/lagoon)
- **Parem** — damage reported (Southern Namoneas/lagoon)
- **Uman** — damage reported (Southern Namoneas/lagoon)

**Service disruption:**
- Hospitals operating on backup power only
- Government facilities without running water
- Contaminated rainwater catchments
- Fuel shortages preventing boat movement to Weno
- Communications severed to lagoon and outer islands

**Response actors:**
- FSM National Disaster Committee activated
- Chuuk Disaster Emergency Operations Centre (CDEOC) coordinating
- Micronesia Red Cross Society (MRCS) conducting assessments, DREF requested
- IFRC supporting MRCS — coordination, technical support, DREF application support
- American Red Cross — USD 25,000 Quick Action Fund released to MRCS
- IOM — USD 500,000 allocated; jerry cans for water storage; IDA assessment COMPLETE; 2 generators provided
- UNICEF — 200 Sawyer water filtration units provided
- CRS — committed cleaning, hygiene, and household kits
- US Government — USD 250,000 to DECEM; JDA reconstruction program under CoFA
- Government vessels deployed to outer islands
- Government mobilised relief from Pohnpei (3,000 bottles water, 1,000 sacks rice)
- Starlink unit procured in Guam, delivered to Chuuk 19 April for communications
- FSM Government made official request for international assistance to UN RC (food insecurity, water, IM support)
- Reverse osmosis and jerry cans prioritised for emergency WASH response

**IDA Assessment Status:**
- IOM/Government-led Initial Damage Assessment via KoboToolbox (IFRC oversight); **assessment COMPLETE**
- **40 of 40 municipalities** have IDA data as of 27 April 2026 (39 IDA field assessment + 1 SDR-based for Nema)
- All previously missing municipalities now covered: Weno, Tonoas, Tol, Polle, Ettal, Moch, Nema, Houk, Polowat, Ruo, Murillo
- IDA totals (40 munis): 2,817 houses destroyed out of 8,106 assessed (93% overall damage rate); 9 dead, 1 missing, 1,332 sick; 13,158 displaced

---

## Information Gaps in the Template — Narrative Sections to Fill from External Sources

The sa-template has **complete pre-filled IDA data** (40/40 municipalities, 27 April 2026) in all tables — Executive Summary, Housing Damage (Section 4.2), Displacement (Section 4.1), Regional Summaries, Copernicus Satellite (Section 4.2), and Severity (Annex C). **Do NOT modify the pre-filled data tables.** Use the data exactly as provided.

The following **narrative sections** still need substantive content from SDR documents, CDEOC SitReps, and online sources:

### GAP 1 (STILL OPEN): Section 2 — Crisis Overview (Background, Timeline, Current Situation)

**What's still missing:** Narrative content for the full section. Needs:
- Detailed meteorological timeline
- Peak intensity: 287 km/h (Cat 5) — now confirmed in analytical report
- Current operational phase update (response → early recovery)
- CDEOC SitRep No. 7 context: JDA process, US CoFA reconstruction program

### GAP 2 (PARTIALLY FILLED): Section 4.1 — Displacement

**What's now available:** IDA displacement data for all 40 municipalities (13,158 total displaced). Still needs:
- Shelter/evacuation centre status updates (from SitRep No. 7 or later sources)
- Host community arrangements narrative
- Inter-island movement constraints — updated for 19–27 April period

### GAP 3 (PARTIALLY FILLED): Section 4.3 — Infrastructure

**What's new from SitRep No. 7:**
- Degraded port/wharf infrastructure identified as risk
- Damaged commercial vessels in Weno port — oil pollution risk
- Fuel situation stabilised but pricing concern
- Still need: power restoration updates, Weno road clearing status, outer island access

### GAP 4 (NOW DATA-RICH): Section 4.5 — Livelihoods and Economic

**What's now available:** IDA food security data for all 40 municipalities (22 records with ≤1 week food supply). New from SitRep No. 7:
- Global energy crisis impact on response costs
- Government fuel intervention unlikely to cover full cost increase
- Still need: market access updates, agricultural recovery estimates

### GAP 5 (STILL OPEN): Section 4.6 — Cross-Cutting Protection Concerns

Same as before — needs protection-specific detail from local media and community sources.

### GAP 6 (PARTIALLY FILLED): Section 7 — Access and Operational Constraints

**New from SitRep No. 7:** Vast distances, fuel costs, degraded port/wharf. Still need operational logistics updates.

### GAP 7 (DATA NOW AVAILABLE): Section 8 — Priority Needs and Gaps

SitRep No. 7 provides priority list: food/water provision, WASH capacity (reverse osmosis + rain catchment repair), restore services/utilities, fuel access. Synthesize with IDA sectoral findings.

### GAP 8 (PARTIALLY FILLED): Section 9 — Humanitarian Outlook

**New:** JDA process timeline under CoFA; US reconstruction program. Still need: weather forecast, disease outbreak risk assessment, agricultural recovery timeline.

---

## Output Instructions

1. **Follow the template (`sa-template.md`) strictly.** Every section, subsection, table, and annex in the template must appear in your output.
2. **Preserve ALL pre-filled data.** The template contains pre-filled IDA data tables (Executive Summary, Sections 4.1–4.2, Regional Summaries), Copernicus satellite tables, severity tables (Annex C), and reference annexes (Annex A, Annex B). **Do NOT modify, remove, or recalculate any pre-filled data.** Carry all tables and data through exactly as they appear in the template. Fill in narrative "[LLM to fill]" placeholders with substantive content from sources.
3. **Target length: 15–25 pages** (excluding annexes). Write in clear, factual humanitarian reporting style.
4. **Preserve the annexes as-is.** Annex A (Administrative Divisions), Annex B (Population Data), and Annex C (Intersectoral Severity Scale Reference with all severity-by-municipality tables) are already complete in the template. Do not modify them — carry them through unchanged.
5. **DO NOT modify the severity assignments.** The severity data in the template (Annex C severity tables, Executive Summary "Severity ranking" rows, and "Situation at a Glance" tables) has been pre-filled based on validated analytical judgement. **You MUST use these severity ratings exactly as provided — do not change, downgrade, upgrade, or reinterpret them.** Reference the severity data throughout your narrative to support sectoral analysis and priority-setting, but treat the phase assignments as fixed inputs, not outputs for you to determine.
6. **Attribute all data.** Cite sources and dates for every reported figure.
7. **Municipality-level analysis.** Structure your narrative around the regions and municipalities of Chuuk State:
   - **Regional comparison:** Compare severity across Chuuk Lagoon (Namoneas, Faichuk) vs. Mortlocks vs. Northwest outer islands.
   - **Municipality hotspot identification:** Identify the most severely affected municipalities and explain why they are priority areas (population density, documented damage, access constraints).
8. **Distinguish lagoon vs. outer island dynamics.** The operational and humanitarian profile differs sharply between Chuuk Lagoon (relatively accessible, higher population density, service hub) and the Outer Islands (extreme remoteness, limited services, subsistence-dependent, difficult inter-island access).
9. **Use the pre-filled severity data as your analytical baseline.** The severity assignments in the template reflect the validated intersectoral severity analysis based on the COMPLETE IDA (40/40 municipalities). Chuuk State overall is Phase 3 — Crisis (61% of population in Phase 3 areas); 10 municipalities at Phase 4 — Emergency (22% of population). When writing sectoral narratives, reference these severity phases to contextualize the impact. Do not re-derive or propose alternative severity ratings. Phase 5 (Catastrophe) is reserved for extreme cases such as famine or mass mortality and is not applicable here — the complete IDA confirmed no municipality meets Phase 5 criteria.

## Event Summary for Context

- **Event:** Typhoon Sinlaku (tropical cyclone), April 2026
- **Affected territory:** Chuuk State, Federated States of Micronesia
- **Population:** ~49,100 (2024 est.; source: 2010 Census ×1.009 growth factor) across 40 municipalities
- **Key characteristics:**
  - Remote Pacific island state with extreme inter-island distances
  - 16 lagoon municipalities (accessible by boat within lagoon) + 24 outer island municipalities (require multi-hour to multi-day boat travel)
  - Limited local response capacity; no FEMA eligibility (FSM is sovereign, not US territory)
  - Compact of Free Association with the US provides some federal program access
  - Subsistence economy dependent on breadfruit, taro, coconut, and fishing
  - Single hospital complex on Weno; outer islands have minimal health infrastructure
  - Pre-existing vulnerabilities: infrastructure decay, outmigration, limited fiscal capacity

## Output Format

Return the completed situation analysis as a single Markdown document that exactly follows the template structure. Begin with the document title and header fields, proceed through all 12 sections, then the Sources section, and end with the annexes.
