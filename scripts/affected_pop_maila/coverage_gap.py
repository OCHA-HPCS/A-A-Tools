"""Coverage gap analysis: IDA vs SDR for TC Maila Solomon Islands.

Compares IDA field assessment coverage (15 classified wards in 3 provinces)
against SDR-reported affected areas (5 provinces) and COD-AB population baseline
to identify assessment gaps and produce combined affected population estimates.
"""

import csv
from pathlib import Path

from .population_baseline import (
    ADM1_PCODES,
    ADM1_POPULATION,
    ADM2_PCODES,
    ADM3_PCODES,
    WARD_CONSTITUENCY,
    WARD_PROVINCE,
    SDR_AFFECTED_PROVINCES,
    SDR_FIGURES,
    get_province_pop,
    get_ward_pop_estimate,
)

BASE = Path(__file__).resolve().parent.parent.parent
SEV_PATH = BASE / "data" / "events" / "maila-slb" / "severity" / "maila_severity.csv"


def load_ida_ward_coverage():
    """Load IDA severity CSV and return set of assessed wards + province data.

    Returns:
        ida_wards: dict {ward_name: {province, constituency, phase, pop_assessed, pcode}}
        ida_provinces: dict {province_name: {wards_assessed, wards_classified, pop_assessed}}
    """
    ida_wards = {}
    ida_provinces = {}

    with open(SEV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            ward = r.get("ward", r.get("adm3_name", ""))
            prov = r.get("province", r.get("adm1_name", ""))
            const = r.get("constituency", r.get("adm2_name", ""))
            phase = int(r["severity_phase"])
            pop = int(r["population_assessed"])
            pcode = r.get("adm3_pcode", "") or ADM3_PCODES.get(ward, "")

            ida_wards[ward] = {
                "province": prov,
                "constituency": const,
                "phase": phase,
                "pop_assessed": pop,
                "pcode": pcode,
            }

            if prov not in ida_provinces:
                ida_provinces[prov] = {
                    "wards_classified": 0,
                    "pop_assessed": 0,
                    "pcode": ADM1_PCODES.get(prov, ""),
                }
            ida_provinces[prov]["wards_classified"] += 1
            ida_provinces[prov]["pop_assessed"] += pop

    return ida_wards, ida_provinces


def compute_coverage_gap():
    """Compute coverage gap analysis comparing IDA vs SDR vs COD-AB baseline.

    Returns a dict with:
        - ida_coverage: per-province IDA stats
        - sdr_provinces: SDR-reported affected provinces
        - gap_provinces: provinces in SDR but not in IDA
        - coverage_summary: overall coverage statistics
        - ward_detail: per-ward comparison (baseline vs assessed)
    """
    ida_wards, ida_provinces = load_ida_ward_coverage()

    # Total wards per province from COD-AB
    province_total_wards = {}
    for ward, prov in WARD_PROVINCE.items():
        province_total_wards.setdefault(prov, 0)
        province_total_wards[prov] += 1

    # Build per-province coverage comparison
    coverage = {}
    for prov in SDR_AFFECTED_PROVINCES:
        pcode = ADM1_PCODES.get(prov, "")
        total_wards = province_total_wards.get(prov, 0)
        pop_2026 = get_province_pop(prov, 2026)
        pop_2019 = get_province_pop(prov, 2019)

        ida = ida_provinces.get(prov, {})
        wards_classified = ida.get("wards_classified", 0)
        pop_assessed = ida.get("pop_assessed", 0)

        coverage[prov] = {
            "adm1_pcode": pcode,
            "pop_2019": pop_2019,
            "pop_2026": pop_2026,
            "total_wards": total_wards,
            "wards_classified": wards_classified,
            "ward_coverage_pct": round(wards_classified / total_wards * 100, 1)
                if total_wards else 0,
            "pop_assessed": pop_assessed,
            "pop_coverage_pct": round(pop_assessed / pop_2026 * 100, 1)
                if pop_2026 else 0,
            "has_ida": wards_classified > 0,
            "data_source": "IDA + SDR" if wards_classified > 0 else "SDR only",
        }

    # Identify gap provinces (in SDR but no IDA)
    gap_provinces = [p for p in SDR_AFFECTED_PROVINCES if p not in ida_provinces]

    # Total affected areas
    total_affected_pop = sum(
        coverage[p]["pop_2026"] for p in SDR_AFFECTED_PROVINCES
    )
    ida_assessed_pop = sum(
        ida_provinces[p]["pop_assessed"]
        for p in ida_provinces
        if p in SDR_AFFECTED_PROVINCES
    )

    # Ward-level detail for IDA provinces
    ward_detail = []
    for prov in SDR_AFFECTED_PROVINCES:
        pcode_prefix = ADM1_PCODES.get(prov, "XX")
        for ward, wp in WARD_PROVINCE.items():
            if wp != prov:
                continue
            const = WARD_CONSTITUENCY.get(ward, "")
            ward_pcode = ADM3_PCODES.get(ward, "")
            baseline_pop = get_ward_pop_estimate(ward, prov)
            ida_data = ida_wards.get(ward)

            ward_detail.append({
                "province": prov,
                "adm1_pcode": ADM1_PCODES.get(prov, ""),
                "constituency": const,
                "adm2_pcode": ADM2_PCODES.get(const, ""),
                "ward": ward,
                "adm3_pcode": ward_pcode,
                "baseline_pop_2026": baseline_pop,
                "ida_assessed": ida_data is not None,
                "ida_classified": ida_data is not None,
                "ida_phase": ida_data["phase"] if ida_data else None,
                "ida_pop_assessed": ida_data["pop_assessed"] if ida_data else 0,
                "data_source": "IDA" if ida_data else "Gap (no assessment)",
            })

    return {
        "ida_coverage": coverage,
        "sdr_provinces": SDR_AFFECTED_PROVINCES,
        "gap_provinces": gap_provinces,
        "coverage_summary": {
            "total_affected_provinces": len(SDR_AFFECTED_PROVINCES),
            "ida_provinces": len(ida_provinces),
            "gap_provinces_count": len(gap_provinces),
            "total_affected_pop_2026": total_affected_pop,
            "ida_pop_assessed": ida_assessed_pop,
            "ida_coverage_pct": round(ida_assessed_pop / total_affected_pop * 100, 1)
                if total_affected_pop else 0,
            "gap_pop_2026": total_affected_pop - ida_assessed_pop,
            "sdr_estimate_range": {
                "low": 73000,
                "mid": 150000,
                "high": 150000,
            },
        },
        "ward_detail": sorted(
            ward_detail, key=lambda x: (x["province"], x["ward"])
        ),
        "sdr_figures": SDR_FIGURES,
    }


def compute_combined_estimate(scenario_results):
    """Produce combined IDA + SDR affected population estimate.

    Takes IDA scenario results and augments with SDR estimates for
    provinces not covered by IDA.

    Args:
        scenario_results: dict from core.compute_all_scenarios()[1]

    Returns dict with combined estimates per scenario, including:
        - ida_affected: from scenario computation
        - sdr_gap_affected: estimated for non-IDA provinces
        - combined_total: ida_affected + sdr_gap_affected
        - province_breakdown: per-province estimates
    """
    gap = compute_coverage_gap()
    combined = {}

    # SDR mid-estimate for total affected = 120,000
    # IDA covers 3 provinces; SDR reports 5 affected
    # Distribute SDR gap estimate proportionally to province population
    gap_provinces = gap["gap_provinces"]
    gap_total_pop = sum(
        gap["ida_coverage"][p]["pop_2026"]
        for p in gap_provinces
    )

    for scenario_name, result in scenario_results.items():
        ida_affected = result["affected_total"]
        ida_pop = result["total_pop"]

        # For gap provinces, use SDR estimate (150k from PHT Sitrep 02) minus
        # IDA affected, distributed proportionally by gap province population
        sdr_total = 150000
        sdr_gap_available = max(0, sdr_total - ida_affected)

        province_breakdown = {}
        sdr_gap_total = 0

        # IDA provinces
        for prov in ("Choiseul", "Western", "Rennell-Bell"):
            prov_affected = sum(
                w["affected"] for w in result["wards"]
                if w["province"] == prov
            )
            province_breakdown[prov] = {
                "source": "IDA",
                "pop_2026": get_province_pop(prov, 2026),
                "affected": prov_affected,
                "method": "IDA severity scenario",
            }

        # Gap provinces — proportional distribution
        for prov in gap_provinces:
            prov_pop = gap["ida_coverage"][prov]["pop_2026"]
            share = prov_pop / gap_total_pop if gap_total_pop else 0
            prov_affected = round(sdr_gap_available * share)
            sdr_gap_total += prov_affected
            province_breakdown[prov] = {
                "source": "SDR (estimated)",
                "pop_2026": prov_pop,
                "affected": prov_affected,
                "method": "Proportional from OCHA 150k estimate minus IDA",
            }

        combined[scenario_name] = {
            "ida_affected": ida_affected,
            "ida_pop_assessed": ida_pop,
            "sdr_gap_affected": sdr_gap_total,
            "combined_total": ida_affected + sdr_gap_total,
            "sdr_reference_total": sdr_total,
            "province_breakdown": province_breakdown,
        }

    return combined
