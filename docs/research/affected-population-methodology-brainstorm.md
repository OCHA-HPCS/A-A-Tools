# Affected Population Methodology – Brainstorm (27 Apr 2026)

## Context

The official affected figure of **34,000** (CDEOC / IFRC Field Report #2, 19 Apr) was adopted as-is in the SA because no bottom-up alternative existed. Now, with IDA severity classifications for **all 40 Chuuk municipalities**, we can test whether 34K still holds and, if warranted, propose a data-driven replacement.

---

## 1. Current State of the Numbers

| Phase | Municipalities | Pop (2024 est) | % of Total |
|-------|---------------|----------------|------------|
| 4 – High impact | 10 | 10,831 | 22% |
| 3 – Moderate impact | 16 | 29,832 | 61% |
| 2 – Low impact | 11 | 5,856 | 12% |
| 1 – Minimal / adequate | 3 | 2,576 | 5% |
| **Total** | **40** | **49,095** | **100%** |

### Simple threshold counts

| Definition of "affected" | Population | % of Total | vs 34K |
|--------------------------|-----------|------------|--------|
| Phase 3 + 4 (moderate + high) | 40,663 | 83% | +20% |
| Phase 2 + 3 + 4 (any impact) | 46,519 | 95% | +37% |
| Official CDEOC/IFRC figure | 34,000 | 69% | baseline |

**Key finding:** If "affected" = Phase 3+, the IDA data suggests **~40,700** – roughly 20% higher than the official 34K. Even conservatively, the 34K figure appears to **undercount** the population living in areas with moderate-to-high humanitarian impact.

---

## 2. Why 34K May Be Low

1. **Source timing**: The 34K figure dates from 19 Apr (IFRC Field Report #2), only 2 days after landfall, when outer-island communication was still blacked out.
2. **IDA coverage is now complete**: 40/40 municipalities assessed (39 via IDA field assessment, 1 via SDR triangulation).
3. **Outer islands underreported**: Several outer islands (Namonuito, Hall, Pattiw) show Phase 3–4 severity but were unreachable at the time of the 34K estimate.
4. **Phase 3 is large and heterogeneous**: Weighted scores within Phase 3 range from 2.55 (Nomwin) to 3.40 (Paata/Makur/Onou), spanning nearly a full phase band. Weno alone (score 2.70, pop 13,980) dominates the Phase 3 count.

---

## 3. Candidate Methodologies

### 3A. Phase-Threshold Count (simplest)

**Rule**: Affected = total population in municipalities classified Phase ≥ N.

| Threshold | Affected | Note |
|-----------|----------|------|
| ≥ Phase 3 | 40,663 | Standard humanitarian practice ("moderate impact or worse") |
| ≥ Phase 2 | 46,519 | Very inclusive; most agencies would not use this as headline |

**Pros**: Transparent, replicable, directly tied to IDA classification.  
**Cons**: Binary (all-or-nothing per municipality); ignores within-phase variation; overstates Weno's 14K at score 2.70 the same as Onou at 3.40.

### 3B. Phase-Weighted Affected Fraction

**Rule**: Each phase gets an "impact fraction" representing the share of population considered affected.

| Scenario | P4 | P3 | P2 | P1 | Estimated Affected |
|----------|-----|-----|-----|-----|--------------------|
| Severity – Lower Bound | 100% | 70% | 20% | 0% | **32,885** |
| Severity – Central | 100% | 80% | 30% | 5% | **36,582** |
| Severity – Upper Bound | 100% | 90% | 50% | 10% | **40,865** |
| Worst Case | 100% | 100% | 75% | 25% | **~45,700** |

**Calibration check**: To reproduce the 34K official figure, Phase 3 fraction ≈ 74% (with P4=100%, P2=20%, P1=0%). This is plausible — it implies ~3 in 4 people in Phase 3 areas are "affected" in the humanitarian sense. The Worst Case scenario (~93% of total pop) provides the maximum planning envelope.

**Pros**: Reflects graduated impact; can be calibrated against official figure; easy to explain; range from Lower Bound to Worst Case covers all planning needs.  
**Cons**: Impact fractions are assumed, not empirically measured; still treats all Phase 3 municipalities the same.

### 3C. Severity-Score Proportional (continuous)

**Rule**: Use the IDA weighted severity score (1.00–5.00) directly. Normalize to 0–100% impact fraction:

$$\text{affected}_i = \text{pop}_i \times \frac{(\text{score}_i - 1.0)}{4.0}$$

**Result**: **~23,400** affected.

This is **lower** than 34K because many municipalities have moderate scores (2.5–3.5) that map to 37–63% fractions.

**Pros**: Uses the most granular IDA data; no arbitrary thresholds; differentiates within-phase variation.  
**Cons**: Produces a lower figure that conflicts with official estimate; the linear mapping is arbitrary; harder to communicate.

**Variant – quadratic/exponential mapping**: Use a convex function to weight higher-severity scores more heavily:

$$\text{affected}_i = \text{pop}_i \times \left(\frac{\text{score}_i - 1.0}{4.0}\right)^{0.6}$$

This would push the estimate upward toward 30K–35K range.

### 3D. Severity + Damage (Phase 2+3+4 with IDA + Satellite Triangulation)

**Rule**: Include all Phase 2, 3, and 4 populations, then adjust each municipality's affected fraction using observed damage data:

1. **Baseline**: All Phase ≥2 municipalities are included (Phase 1 excluded).
2. **Damage adjustment**: Each municipality gets a damage factor from:
   - IDA Housing pillar score (mapped: 5→100%, 4→85%, 3→60%, 2→35%, 1→15%)
   - Satellite damage rates where available (Copernicus EMS, WFP/Vantor AI)
   - When satellite data exists, the factor is the average of IDA-derived and satellite rates
3. **Affected = population × damage factor** for each municipality

**Result**: Computed dynamically from current severity data — see `scripts/affected_pop/` module.

**Pros**: Grounded in physical damage observations; triangulates field (IDA) and remote (satellite) data; differentiates municipalities by actual damage level rather than assumed phase fractions.
**Cons**: Satellite coverage is incomplete (only lagoon-area municipalities); damage-to-affected mapping is indirect (housing damage ≠ total humanitarian impact); more complex to explain.

### 3E. Pillar-Specific Affected Counts

**Rule**: Instead of a single "affected" number, produce sector-specific estimates using the pillar scores from IDA.

| Sector | Pillar | Count pop where pillar ≥ 3 | Interpretation |
|--------|--------|---------------------------|----------------|
| Shelter | Housing | _compute_ | People in areas with significant housing damage |
| WASH | WASH | _compute_ | People with compromised water/sanitation |
| Food Security | Food | _compute_ | People facing food supply disruption |
| Health | Health | _compute_ | People with health access concerns |
| Displacement | Displacement | _compute_ | People displaced or at risk |

**Pros**: Actionable for sector leads; reflects that "affected" means different things for different clusters.  
**Cons**: Not a single headline number; more complex to communicate; pillar scores are from single IDA submissions per municipality.

### 3F. Triangulated Composite (recommended for next iteration)

**Rule**: Combine methods 3B, 3D, and 3E:

1. **Headline figure**: Use Severity – Central (Method 3B) → **~37,000** as the IDA-adjusted affected estimate.
2. **Sectoral breakdown**: Use pillar scores (Method 3E) to disaggregate the headline into shelter-affected, WASH-affected, food-affected, etc.
3. **Confidence banding**: Report a range rather than a point estimate:
   - Severity – Lower Bound: ~33,000
   - Severity – Central (recommended): ~37,000
   - Severity – Upper Bound: ~41,000
   - Worst Case (planning): ~46,000
4. **Cross-check**: Note that the official 34K falls within the lower end of this range, consistent with incomplete early reporting.
5. **Triangulation**: The Severity + Damage scenario provides an independent cross-check grounded in physical damage data.

---

## 4. Recommendation Summary

| Approach | Estimate | Relation to 34K | Complexity | Recommended? |
|----------|----------|-----------------|------------|--------------|
| Official (CDEOC/IFRC) | 34,000 | baseline | – | Retain as reference |
| Phase ≥3 headcount | 40,663 | +20% | Low | Too inclusive as headline |
| Severity – Central | ~37,000 | +9% | Medium | **Yes – new central estimate** |
| Severity + Damage | _computed_ | _varies_ | Medium | **Yes – triangulated reference** |
| Worst Case | ~45,700 | +34% | Low | **Yes – max planning envelope** |
| Score-proportional (linear) | ~23,400 | -31% | Medium | Too conservative |
| Composite (range) | 33K–46K | –3% to +34% | Medium | **Yes – for SA update** |

### Bottom line

> The IDA data **supports revising the affected figure upward from 34K to approximately 37,000** (range: 33K–46K), based on severity-weighted and damage-triangulated methodologies applied to all 40 municipalities. The original 34K is not wrong — it falls at the conservative end of the IDA-derived range — but it was produced before outer-island data was available and likely undercounts remote populations now classified Phase 3–4. The Worst Case planning scenario extends to ~46K (~93% of total population).

---

## 5. Next Steps (if methodology is adopted)

- [ ] Validate impact fractions (P4=100%, P3=80%, P2=30%, P1=5%) with sector leads
- [ ] Compute pillar-specific affected counts for cluster reporting
- [ ] Decide whether to update the headline figure in the SA or report the range alongside the official 34K
- [ ] Document any adopted methodology in the SA Methodology annex
- [ ] Re-run when additional IDA submissions increase confidence levels from "indicative" to "high"

---

*This is a brainstorm / analytical note — not a published finding. Figures are derived from `chuuk_severity.csv` (27 Apr 2026) and should be validated before external use.*
