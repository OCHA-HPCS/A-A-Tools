"""Data accuracy tests for the IDA Maila pipeline.

Tests validate:
  1. No province has all-zero key metrics
  2. HH assessment records are properly translated
  3. Community assessment records map correctly
  4. Province totals sum to event totals
  5. Ward aggregation consistency
  6. Severity derivation sanity
  7. Record counts match expectations

Run:  python test_data_accuracy.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from ida_maila.core import load_ida, aggregate_by_ward, compute_totals, si
from ida_maila.severity import compute_severity

PASS = 0
FAIL = 0


def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  {detail}")


def test_record_loading():
    print("\n[1] Record Loading")
    recs = load_ida()
    check("Records loaded", len(recs) > 0, f"got {len(recs)}")
    check("At least 100 records", len(recs) >= 100, f"got {len(recs)}")

    # All records must have key fields
    for r in recs:
        if not r["province_clean"]:
            check("All records have province", False, f"row {r['_row']}")
            return recs
        if not r["ward_clean"]:
            check("All records have ward", False, f"row {r['_row']}")
            return recs
    check("All records have province", True)
    check("All records have ward", True)
    return recs


def test_no_province_all_zeros(recs):
    print("\n[2] No Province Has All-Zero Key Metrics")
    provinces = sorted(set(r["province_clean"] for r in recs))
    check("Multiple provinces", len(provinces) >= 2, f"got {provinces}")

    for prov in provinces:
        pr = [r for r in recs if r["province_clean"] == prov]
        totals = compute_totals(pr)

        # At minimum, each province must have non-zero pop OR houses OR hh
        has_data = (totals["pop"] > 0 or totals["hh"] > 0 or
                    totals["houses"] > 0 or totals["h_total_damaged"] > 0)
        check(f"{prov}: has non-zero demographic/housing data", has_data,
              f"pop={totals['pop']}, hh={totals['hh']}, houses={totals['houses']}, "
              f"h_damaged={totals['h_total_damaged']}")

        # Housing damage breakdown should be non-negative
        for k in ["h_minor", "h_moderate", "h_significant", "h_destroyed"]:
            check(f"{prov}: {k} >= 0", totals[k] >= 0, f"{k}={totals[k]}")


def test_hh_translation(recs):
    print("\n[3] Household Assessment Translation")
    hh_recs = [r for r in recs if (r.get("assess_type") or "").strip() == "Household Assessment"]
    comm_recs = [r for r in recs if (r.get("assess_type") or "").strip() == "Community Assessment"]

    check("HH records exist", len(hh_recs) > 0, f"got {len(hh_recs)}")
    check("Community records exist", len(comm_recs) > 0, f"got {len(comm_recs)}")

    if not hh_recs:
        return

    # Each HH record should have total_hh = 1 and total_houses = 1
    for r in hh_recs:
        hh_val = si(r.get("total_hh")) or 0
        houses_val = si(r.get("total_houses")) or 0
        if hh_val != 1 or houses_val != 1:
            check("HH records: total_hh=1, total_houses=1", False,
                  f"row {r['_row']}: hh={hh_val}, houses={houses_val}")
            break
    else:
        check("HH records: total_hh=1, total_houses=1", True)

    # HH records with hh_house_damaged should have corresponding h_* = 1
    damaged_hh = [r for r in hh_recs
                  if (r.get("hh_house_damaged") or "").strip() not in ("", "No Damage")]
    mapped = [r for r in damaged_hh if r["h_total_damaged"] > 0]
    check("HH housing damage mapped", len(mapped) == len(damaged_hh),
          f"{len(mapped)}/{len(damaged_hh)} mapped")

    # Each damaged HH should have exactly 1 in one damage category
    for r in damaged_hh:
        total = r["h_minor"] + r["h_moderate"] + r["h_significant"] + r["h_destroyed"]
        if total != 1:
            check("HH housing: exactly 1 house per damaged record", False,
                  f"row {r['_row']}: total={total}, dmg={r.get('hh_house_damaged')}")
            break
    else:
        check("HH housing: exactly 1 house per damaged record", True)

    # HH kitchen mapping
    kit_partial = [r for r in hh_recs
                   if (r.get("hh_kitchen_damaged") or "").strip() == "Yes Partially"]
    kit_destroyed = [r for r in hh_recs
                     if (r.get("hh_kitchen_damaged") or "").strip() == "Yes Completely"]
    kp_mapped = sum(1 for r in kit_partial if (si(r.get("kitchen_partial")) or 0) == 1)
    kd_mapped = sum(1 for r in kit_destroyed if (si(r.get("kitchen_destroyed")) or 0) == 1)
    check("HH kitchen partial mapped", kp_mapped == len(kit_partial),
          f"{kp_mapped}/{len(kit_partial)}")
    check("HH kitchen destroyed mapped", kd_mapped == len(kit_destroyed),
          f"{kd_mapped}/{len(kit_destroyed)}")

    # HH food garden mapping
    food_hh = [r for r in hh_recs if (r.get("hh_food_garden_impact") or "").strip()]
    food_mapped = [r for r in food_hh if (r.get("food_garden_damage") or "").strip()]
    check("HH food garden damage mapped", len(food_mapped) == len(food_hh),
          f"{len(food_mapped)}/{len(food_hh)}")

    # HH injured mapping
    inj_hh = [r for r in hh_recs
              if (r.get("hh_family_injured") or "").strip() == "Yes"]
    inj_mapped = [r for r in inj_hh if r["injured_total"] > 0]
    check("HH injured mapped", len(inj_mapped) == len(inj_hh),
          f"{len(inj_mapped)}/{len(inj_hh)}")

    # HH service access fields populated
    svc_fields = ["svc_water", "svc_health", "svc_education", "svc_food", "svc_market"]
    for fld in svc_fields:
        populated = sum(1 for r in hh_recs if (r.get(fld) or "").strip())
        check(f"HH {fld} populated", populated == len(hh_recs),
              f"{populated}/{len(hh_recs)}")


def test_community_records(recs):
    print("\n[4] Community Assessment Records")
    comm = [r for r in recs if (r.get("assess_type") or "").strip() == "Community Assessment"]
    if not comm:
        check("Community records exist", False)
        return

    # Community records should NOT be modified by HH translation
    # Check a few records have original values
    with_pop = [r for r in comm if (si(r.get("total_pop")) or 0) > 0]
    check("Community records have population", len(with_pop) > 0,
          f"{len(with_pop)}/{len(comm)} with pop > 0")

    # Total pop should be reasonable (not 1 per record as HH would be)
    avg_pop = sum(si(r.get("total_pop")) or 0 for r in comm) / len(comm) if comm else 0
    check("Community avg population > 50", avg_pop > 50, f"avg={avg_pop:.0f}")


def test_province_sum_equals_total(recs):
    print("\n[5] Province Totals Sum to Event Total")
    all_totals = compute_totals(recs)
    provinces = sorted(set(r["province_clean"] for r in recs))

    for key in ["n", "pop", "hh", "houses", "injured", "missing", "dead",
                "h_minor", "h_moderate", "h_significant", "h_destroyed",
                "h_total_damaged", "kitchen_partial", "kitchen_destroyed"]:
        prov_sum = 0
        for prov in provinces:
            pr = [r for r in recs if r["province_clean"] == prov]
            pt = compute_totals(pr)
            prov_sum += pt[key]
        check(f"Sum({key}) across provinces = total",
              prov_sum == all_totals[key],
              f"province_sum={prov_sum}, total={all_totals[key]}")


def test_ward_aggregation(recs):
    print("\n[6] Ward Aggregation Consistency")
    ward_agg = aggregate_by_ward(recs)

    # Number of ward records should match
    total_n = sum(a["n"] for a in ward_agg.values())
    check("Ward agg total n = len(recs)", total_n == len(recs),
          f"ward_sum={total_n}, recs={len(recs)}")

    # Every record's ward should be in ward_agg
    rec_wards = set(r["ward_clean"] for r in recs)
    agg_wards = set(ward_agg.keys())
    check("All record wards in aggregation", rec_wards == agg_wards,
          f"missing: {rec_wards - agg_wards}")

    # Ward totals should sum to event totals
    totals = compute_totals(recs)
    ward_pop = sum(a["pop"] for a in ward_agg.values())
    check("Ward pop sum = total pop", ward_pop == totals["pop"],
          f"ward={ward_pop}, total={totals['pop']}")

    ward_dmg = sum(a["h_minor"] + a["h_moderate"] + a["h_significant"] + a["h_destroyed"]
                   for a in ward_agg.values())
    check("Ward damage sum = total damage", ward_dmg == totals["h_total_damaged"],
          f"ward={ward_dmg}, total={totals['h_total_damaged']}")


def test_severity(recs):
    print("\n[7] Severity Derivation Sanity")
    sev = compute_severity(recs)
    check("Severity computed", len(sev) > 0, f"got {len(sev)} wards")

    for ward, sr in sev.items():
        phase = sr["derived"]
        check(f"{ward}: phase in [1-5]", 1 <= phase <= 5, f"phase={phase}")
        check(f"{ward}: weighted > 0", sr["weighted"] > 0, f"w={sr['weighted']}")
        check(f"{ward}: confidence set",
              sr["confidence"] in ("high", "indicative", "low"),
              f"conf={sr['confidence']}")

        # Pillar scores should all be 1-5
        for pillar, score in sr["pillars"].items():
            check(f"{ward}: {pillar} in [1-5]", 1 <= score <= 5,
                  f"{pillar}={score}")


def test_no_negative_values(recs):
    print("\n[8] No Negative Values")
    numeric_fields = ["h_minor", "h_moderate", "h_significant", "h_destroyed",
                      "injured_total", "missing_total", "dead_total"]
    for r in recs:
        for f in numeric_fields:
            val = r.get(f, 0)
            if isinstance(val, (int, float)) and val < 0:
                check(f"No negative {f}", False,
                      f"row {r['_row']}: {f}={val}")
                return
    check("No negative numeric values", True)


def test_expected_counts(recs):
    print("\n[9] Expected Record Counts")
    check("Total records = 125", len(recs) == 125, f"got {len(recs)}")
    
    choiseul = [r for r in recs if r["province_clean"] == "Choiseul"]
    western = [r for r in recs if r["province_clean"] == "Western"]
    check("Choiseul = 84 records", len(choiseul) == 84, f"got {len(choiseul)}")
    check("Western = 41 records", len(western) == 41, f"got {len(western)}")

    hh = [r for r in recs if (r.get("assess_type") or "").strip() == "Household Assessment"]
    comm = [r for r in recs if (r.get("assess_type") or "").strip() == "Community Assessment"]
    check("Community = 84", len(comm) == 84, f"got {len(comm)}")
    check("Household = 41", len(hh) == 41, f"got {len(hh)}")


def test_cross_check_housing(recs):
    print("\n[10] Cross-Check: HH Housing Damage vs Raw Counts")
    hh_recs = [r for r in recs if (r.get("assess_type") or "").strip() == "Household Assessment"]
    from collections import Counter
    raw_counts = Counter((r.get("hh_house_damaged") or "").strip() for r in hh_recs)
    
    hh_totals = compute_totals(hh_recs)
    check("HH h_destroyed = raw 'Completely Destroyed' count",
          hh_totals["h_destroyed"] == raw_counts.get("Completely Destroyed", 0),
          f"computed={hh_totals['h_destroyed']}, raw={raw_counts.get('Completely Destroyed', 0)}")
    check("HH h_significant = raw 'Significant Damage' count",
          hh_totals["h_significant"] == raw_counts.get("Significant Damage", 0),
          f"computed={hh_totals['h_significant']}, raw={raw_counts.get('Significant Damage', 0)}")
    check("HH h_moderate = raw 'Moderate Damage' count",
          hh_totals["h_moderate"] == raw_counts.get("Moderate Damage", 0),
          f"computed={hh_totals['h_moderate']}, raw={raw_counts.get('Moderate Damage', 0)}")
    check("HH h_minor = raw 'Minor Damage' count",
          hh_totals["h_minor"] == raw_counts.get("Minor Damage", 0),
          f"computed={hh_totals['h_minor']}, raw={raw_counts.get('Minor Damage', 0)}")
    
    no_damage = raw_counts.get("No Damage", 0)
    check("HH 'No Damage' records have h_total_damaged=0",
          sum(1 for r in hh_recs
              if (r.get("hh_house_damaged") or "").strip() == "No Damage"
              and r["h_total_damaged"] == 0) == no_damage,
          f"expected {no_damage}")


if __name__ == "__main__":
    print("=" * 60)
    print("IDA Data Accuracy Tests — TC Maila (Solomon Islands)")
    print("=" * 60)

    recs = test_record_loading()
    test_no_province_all_zeros(recs)
    test_hh_translation(recs)
    test_community_records(recs)
    test_province_sum_equals_total(recs)
    test_ward_aggregation(recs)
    test_severity(recs)
    test_no_negative_values(recs)
    test_expected_counts(recs)
    test_cross_check_housing(recs)

    print(f"\n{'=' * 60}")
    print(f"RESULTS: {PASS} passed, {FAIL} failed")
    print(f"{'=' * 60}")
    sys.exit(1 if FAIL else 0)
