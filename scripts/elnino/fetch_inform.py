"""Fetch INFORM Risk and Climate Change data from the DRMKC API.

Pulls:
- INFORM Risk 2026 pillar + sub-category scores (WorkflowId 505)
- INFORM Climate Change 2050 optimistic projections (WorkflowId 451)
- Natural disaster exposure indicators (flood, cyclone, tsunami)

Usage:
    python scripts/elnino/fetch_inform.py                     # All ROAP+Pacific
    python scripts/elnino/fetch_inform.py --iso3 PHL,VNM     # Specific countries

Outputs:
    data/events/elnino/asia-pacific/inform_risk_2026.json
    data/events/elnino/asia-pacific/inform_climate_change.json
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import DATA_DIR, ROAP_COUNTRIES, PACIFIC_COUNTRIES

OUTPUT_PATH = DATA_DIR / "asia-pacific"

# INFORM API configuration
API_BASE = "https://drmkc.jrc.ec.europa.eu/inform-index/API/InformAPI"

# Workflow IDs
WORKFLOW_RISK_2026 = 505       # INFORM Risk 2026 (latest, published 2026-03-23)
WORKFLOW_CC_2050_OPT = 451     # INFORM CC 2050 RCP4.5/SSP1 (optimistic)
WORKFLOW_CC_2050_PESS = 449    # INFORM CC 2050 RCP8.5/SSP3 (pessimistic)
WORKFLOW_CC_BASELINE = 447     # INFORM CC Risk 2020 (baseline)

# Indicators to fetch
RISK_INDICATORS = [
    "INFORM",    # Composite Risk Index
    "HA",        # Hazard & Exposure
    "HA.NAT",    # Natural Hazards
    "HA.HUM",    # Human Hazards
    "VU",        # Vulnerability
    "VU.SEV",    # Socio-Economic Vulnerability
    "VU.VGR",    # Vulnerable Groups
    "CC",        # Lack of Coping Capacity
    "CC.INF",    # Infrastructure
    "CC.INS",    # Institutional
]

DISASTER_INDICATORS = [
    "HA.NAT",           # Natural Hazard composite
    "HA.NAT.DR",        # Drought risk
    "HA.NAT.FL",        # Flood risk
    "HA.NAT.TC",        # Tropical cyclone risk
    "HA.NAT.CFL",       # Coastal flood risk
    "HA.NAT.TS",        # Tsunami risk
    "HA.NAT.EQ",        # Earthquake risk
    "HA.NAT.EPI",       # Epidemic risk
    "VU.VGR.OG.NATDIS-TOT",   # Total people affected by natural disasters
    "VU.VGR.OG.NATDIS-POP",   # Population-weighted disaster impact
    "AFF_DR",           # People affected by drought
    "AFF_DR.FREQ",      # Drought frequency
]

CC_INDICATORS = [
    "INFORM",    # Composite under CC scenario
    "HA",        # Hazard under CC
    "HA.NAT",    # Natural Hazard under CC
    "VU",        # Vulnerability under CC
    "CC",        # Coping Capacity under CC
]


def _fetch_json(url: str, retries: int = 2) -> list:
    """Fetch JSON from INFORM API with retry."""
    req = Request(url, headers={"Accept": "application/json"})
    for attempt in range(retries + 1):
        try:
            with urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data if isinstance(data, list) else []
        except (URLError, HTTPError) as e:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            print(f"  WARNING: API request failed after {retries+1} attempts: {e}")
            return []


def _batch_iso3(iso3_list: list, batch_size: int = 10) -> list:
    """Split ISO3 list into batches (API may have URL length limits)."""
    return [iso3_list[i:i + batch_size] for i in range(0, len(iso3_list), batch_size)]


def fetch_scores(workflow_id: int, indicators: list, iso3_list: list) -> dict:
    """Fetch indicator scores for countries from a specific workflow.

    Returns: {iso3: {indicator_id: score, ...}, ...}
    """
    results = {}
    indicator_str = ",".join(indicators)

    for batch in _batch_iso3(iso3_list):
        iso3_str = ",".join(batch)
        url = (
            f"{API_BASE}/countries/Scores"
            f"?WorkflowId={workflow_id}"
            f"&IndicatorId={indicator_str}"
            f"&ISO3={iso3_str}"
        )
        data = _fetch_json(url)
        for item in data:
            iso3 = item.get("Iso3", "")
            ind = item.get("IndicatorId", "")
            score = item.get("IndicatorScore")
            if iso3 and ind and score is not None:
                results.setdefault(iso3, {})[ind] = score

        # Respect API rate limits
        time.sleep(0.5)

    return results


def fetch_inform_risk(iso3_list: list) -> dict:
    """Fetch INFORM Risk 2026 data for all countries."""
    print(f"  Fetching INFORM Risk 2026 (WorkflowId={WORKFLOW_RISK_2026})...")
    all_indicators = RISK_INDICATORS + DISASTER_INDICATORS
    return fetch_scores(WORKFLOW_RISK_2026, all_indicators, iso3_list)


def fetch_climate_change(iso3_list: list, current_risk: dict = None) -> dict:
    """Fetch INFORM Climate Change projections (optimistic 2050).

    Compares 2050 projections against current INFORM Risk 2026 scores
    to calculate expected risk change (delta).

    Returns: {iso3: {scenario: {indicator: score}, delta: {indicator: change}}}
    """
    print(f"  Fetching INFORM CC 2050 optimistic (WorkflowId={WORKFLOW_CC_2050_OPT})...")
    optimistic = fetch_scores(WORKFLOW_CC_2050_OPT, CC_INDICATORS, iso3_list)

    print(f"  Fetching INFORM CC 2050 pessimistic (WorkflowId={WORKFLOW_CC_2050_PESS})...")
    pessimistic = fetch_scores(WORKFLOW_CC_2050_PESS, CC_INDICATORS, iso3_list)

    results = {}
    all_iso3 = set(list(optimistic.keys()) + list(pessimistic.keys()))

    for iso3 in all_iso3:
        entry = {}
        if iso3 in optimistic:
            entry["optimistic_2050"] = optimistic[iso3]
        if iso3 in pessimistic:
            entry["pessimistic_2050"] = pessimistic[iso3]

        # Compute delta vs current INFORM Risk 2026 (more useful than vs CC baseline)
        if current_risk and iso3 in current_risk:
            current = current_risk[iso3]
            if "optimistic_2050" in entry:
                opt = entry["optimistic_2050"]
                entry["delta_vs_current"] = {
                    ind: round(opt.get(ind, 0) - current.get(ind, 0), 2)
                    for ind in CC_INDICATORS
                    if ind in opt and ind in current
                }

        if entry:
            results[iso3] = entry

    return results


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Fetch INFORM Risk & Climate Change data")
    parser.add_argument("--iso3", default=None, help="Comma-separated ISO3 codes (default: all ROAP+Pacific)")
    args = parser.parse_args()

    if args.iso3:
        iso3_list = [c.strip().upper() for c in args.iso3.split(",")]
    else:
        iso3_list = sorted(set(list(ROAP_COUNTRIES.keys()) + list(PACIFIC_COUNTRIES.keys())))

    print(f"\nINFORM Data Fetch — {len(iso3_list)} countries")
    print("=" * 60)

    # Fetch INFORM Risk 2026
    risk_data = fetch_inform_risk(iso3_list)
    print(f"  -> Retrieved risk data for {len(risk_data)} countries")

    # Fetch Climate Change projections (use current risk for delta calculation)
    cc_data = fetch_climate_change(iso3_list, current_risk=risk_data)
    print(f"  -> Retrieved CC data for {len(cc_data)} countries")

    # Save outputs
    OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

    risk_output = {
        "metadata": {
            "source": "INFORM Risk Index 2026 (DRMKC JRC API)",
            "workflow_id": WORKFLOW_RISK_2026,
            "fetched_at": datetime.now().isoformat(),
            "countries": len(risk_data),
            "indicators": RISK_INDICATORS + DISASTER_INDICATORS,
        },
        "scores": risk_data,
    }
    risk_file = OUTPUT_PATH / "inform_risk_2026.json"
    with open(risk_file, "w", encoding="utf-8") as f:
        json.dump(risk_output, f, indent=2, ensure_ascii=False)
    print(f"\n  Saved: {risk_file}")

    cc_output = {
        "metadata": {
            "source": "INFORM Climate Change Tool (DRMKC JRC API)",
            "scenarios": {
                "optimistic_2050": {"workflow_id": WORKFLOW_CC_2050_OPT, "description": "RCP 4.5 / SSP 1 (optimistic 2050)"},
                "pessimistic_2050": {"workflow_id": WORKFLOW_CC_2050_PESS, "description": "RCP 8.5 / SSP 3 (pessimistic 2050)"},
            },
            "delta_baseline": "INFORM Risk 2026 (current scores)",
            "fetched_at": datetime.now().isoformat(),
            "countries": len(cc_data),
            "indicators": CC_INDICATORS,
            "note": "delta_vs_current = CC_2050_score - INFORM_Risk_2026_score; positive = increasing risk by 2050",
        },
        "projections": cc_data,
    }
    cc_file = OUTPUT_PATH / "inform_climate_change.json"
    with open(cc_file, "w", encoding="utf-8") as f:
        json.dump(cc_output, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {cc_file}")

    # Extract and save disaster-specific data separately
    disaster_data = {}
    for iso3, scores in risk_data.items():
        dis = {k: v for k, v in scores.items() if k in DISASTER_INDICATORS}
        if dis:
            disaster_data[iso3] = dis
    disaster_output = {
        "metadata": {
            "source": "INFORM Risk Index 2026 — Natural Disaster Indicators",
            "workflow_id": WORKFLOW_RISK_2026,
            "fetched_at": datetime.now().isoformat(),
            "countries": len(disaster_data),
            "indicators": DISASTER_INDICATORS,
            "note": "Scores 0-10 scale; higher = greater exposure/impact",
        },
        "scores": disaster_data,
    }
    disaster_file = OUTPUT_PATH / "inform_disasters.json"
    with open(disaster_file, "w", encoding="utf-8") as f:
        json.dump(disaster_output, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {disaster_file}")

    # Print summary table
    print(f"\n{'='*70}")
    print(f"{'Country':<5} {'INFORM':<7} {'Drought':<8} {'Flood':<6} {'TC':<5} {'Coastal':<8} {'DisImpact':<10}")
    print("-" * 70)
    for iso3 in sorted(risk_data.keys())[:20]:
        r = risk_data[iso3]
        print(
            f"{iso3:<5} "
            f"{r.get('INFORM', '-'):<7} "
            f"{r.get('HA.NAT.DR', '-'):<8} "
            f"{r.get('HA.NAT.FL', '-'):<6} "
            f"{r.get('HA.NAT.TC', '-'):<5} "
            f"{r.get('HA.NAT.CFL', '-'):<8} "
            f"{r.get('VU.VGR.OG.NATDIS-TOT', '-'):<10}"
        )
    if len(risk_data) > 20:
        print(f"  ... and {len(risk_data) - 20} more")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
