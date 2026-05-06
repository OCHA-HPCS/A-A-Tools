"""Analyze IOM Initial Damage Assessment (IDA) KoBo data — Sinlaku-focused edition.

Thin orchestrator that loads data, computes severity, and delegates
sheet creation to the ``ida`` package modules.

Usage:
    python scripts/analyze_ida.py              # Use KoBo raw data (existing)
    python scripts/analyze_ida.py --official   # Use DECEM/IOM validated data

Output: data/events/sinlaku-fsm/needs-assessment/IDA_Analysis.xlsx
"""

import sys
from collections import Counter, defaultdict

from openpyxl import Workbook

# Re-export public API so existing imports (tests, other scripts) still work
from ida.core import (                                          # noqa: F401
    si, cell_val, load_ida, load_pcodes, load_all_pcodes, match_pc,
    ALIASES, C, IDA_PATH, SEV_PATH, OUT_PATH, VALID_STATES,
    hdr_row, auto_w, add_pie, add_bar, add_table, apply_quality_flags,
    load_osm_building_counts,
)
from ida.severity import (
    compute_severity, compute_satellite_severity,
    merge_severity, override_severity, write_severity_csv,
)
from ida.corrections import apply_corrections
from ida.dedup import (
    detect_duplicates, flag_gps_issues,
    detect_temporal_clusters, detect_cross_municipality_gps,
)
from ida import (                                               # noqa: F401
    sheet_dashboard, sheet_all_data, sheet_detail,
    sheet_coverage, sheet_quality, sheet_housing,
    sheet_wash, sheet_food, sheet_displacement,
    sheet_health, sheet_crosstab, sheet_severity,
    sheet_metadata, sheet_satellite, sheet_sat_all_data,
    sheet_field_definitions, sheet_gis,
)
from ida import sheet_wfp_all_data, sheet_wfp_comparison
from ida import sheet_data_completeness
from ida import sheet_affected_pop
from ida import (                                               # noqa: F401
    sheet_q1_access, sheet_q2_comms, sheet_q3_demographics,
    sheet_q4_wash_detail, sheet_q5_infrastructure, sheet_q6_shelter,
    sheet_q8_education, sheet_q10_environment, sheet_q11_security,
)
from ida.satellite import (
    load_builtup_csv, load_summary, spatial_join_adm2,
    aggregate_by_municipality, build_comparison,
    load_wfp_csv, spatial_join_wfp_adm2, aggregate_wfp_by_municipality,
    build_tri_comparison, load_observed_areas, load_transport_damage,
)
from ida.official_data import load_official_ida, aggregate_official, get_official_summary


def main():
    use_official = "--official" in sys.argv

    if use_official:
        print("="*60)
        print("MODE: Official DECEM/IOM IDA (validated SPREP release)")
        print("="*60)
        summary = get_official_summary()
        print(f"  Source: {summary['source']}")
        print(f"  Municipalities: {summary['municipalities_assessed']}")
        print(f"  Population: {summary['total_population_assessed']:,}")
        print(f"  Houses assessed: {summary['total_houses_assessed']:,}")
        print(f"  Houses damaged: {summary['total_houses_damaged']:,} "
              f"({summary['housing_damage_rate']}%)")
        print(f"  Displaced: {summary['total_displaced']:,}")
        print(f"  Dead: {summary['total_dead']} | Injured: {summary['total_injured']}"
              f" | Missing: {summary['total_missing']} | Sick: {summary['total_sick']:,}")
        print()

    print("Loading IDA data...")
    recs = load_ida()
    print(f"  {len(recs)} total valid records")

    # Post-Kobo corrections DISABLED (2026-05-01): Fresh KoBo data
    # (IDA_FSM_2026-05-01-11-08-59.csv) already includes Udot + Nema fixes.
    # corr_results = apply_corrections(recs)
    # if corr_results:
    #     print(f"  Post-Kobo corrections applied: {len(corr_results)}")
    #     for cr in corr_results:
    #         print(f"    {cr['id']}: {cr['status']} "
    #               f"({cr.get('records_affected', 0)} records, "
    #               f"{cr.get('fields_updated', [])})")

    pcm = load_pcodes()
    all_pcm = load_all_pcodes()

    # Set fallback so geo() resolves non-Chuuk municipalities automatically
    import ida.core as _core
    _core._GEO_FALLBACK = all_pcm

    # P-code matching (Chuuk+Yap from severity CSV, others from population CSV)
    for r in recs:
        if r["state_clean"] in ("Chuuk", "Yap"):
            info, mt = match_pc(r["municipality"], pcm)
            r["pcode"] = info["pcode"] if info else ""
            r["official"] = info["name"] if info else ""
            r["match"] = mt
            r["phase"] = info["phase"] if info else ""
            r["region"] = info["region"] if info else ""
            r["sub_group"] = info.get("sub_group", "") if info else ""
            r["main_outer"] = info.get("main_outer", "") if info else ""
            r["pop24"] = info["pop24"] if info else ""
            r["pop23"] = info.get("pop23", "") if info else ""
        else:
            # Look up from full FSM population CSV
            info = all_pcm.get(r["municipality"].strip().lower())
            r["pcode"] = info["pcode"] if info else ""
            r["official"] = info["name"] if info else ""
            r["match"] = "exact" if info else ""
            r["phase"] = ""
            r["region"] = info.get("region", "") if info else ""
            r["sub_group"] = info.get("sub_group", "") if info else ""
            r["main_outer"] = info.get("main_outer", "") if info else ""
            r["pop24"] = ""
            r["pop23"] = ""

    # Quality flags (Sinlaku-focused)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]

    apply_quality_flags(recs)

    # Multi-signal duplicate detection & GPS validation
    dup_pairs = detect_duplicates(recs)
    flag_gps_issues(recs)
    temporal_clusters = detect_temporal_clusters(recs)
    cross_muni_pairs = detect_cross_municipality_gps(recs)

    deduped = [r for r in sinlaku if not r.get("is_duplicate")]
    n_dropped = len(sinlaku) - len(deduped)

    cats = Counter(r["category"] for r in recs)
    print(f"  Sinlaku: {len(sinlaku)}, Other: {cats.get('Other Event', 0)}, "
          f"Training: {cats.get('Training/Test', 0)}")
    if n_dropped:
        print(f"  Duplicates excluded from aggregation: {n_dropped}")
        for kept, dropped, score, reasons in dup_pairs:
            r = recs[dropped]
            print(f"    dropped: {r.get('official') or r['municipality']}"
                  f"/{r['village']} (score={score:.2f}: {', '.join(reasons)})")
    if temporal_clusters:
        print(f"  Temporal clusters: {len(temporal_clusters)}")
        for muni, date, cnt in temporal_clusters:
            print(f"    {muni}: {cnt} records near {date}")
    if cross_muni_pairs:
        print(f"  Cross-municipality GPS matches: {len(cross_muni_pairs)}")
        for ia, ib, ma, mb, dist in cross_muni_pairs:
            print(f"    {ma} ↔ {mb}: {dist:.0f}m apart")

    # Sinlaku aggregates (deduplicated)
    totals = {
        "pop":  sum(si(x.get("pop")) or 0 for x in deduped),
        "hh":   sum(si(x.get("hh")) or 0 for x in deduped),
        "dead": sum(si(x.get("dead")) or 0 for x in deduped),
        "inj":  sum(si(x.get("injured")) or 0 for x in deduped),
        "miss": sum(si(x.get("missing")) or 0 for x in deduped),
        "sick": sum(si(x.get("sick")) or 0 for x in deduped),
        "disp": sum(si(x.get("disp_pop")) or 0 for x in deduped),
        "h_ok": sum(si(x.get("h_ok")) or 0 for x in deduped),
        "h_min": sum(si(x.get("h_minor")) or 0 for x in deduped),
        "h_maj": sum(si(x.get("h_major")) or 0 for x in deduped),
        "h_dst": sum(si(x.get("h_destroyed")) or 0 for x in deduped),
    }

    # Municipality aggregations (deduplicated)
    muni_agg = defaultdict(lambda: {"n": 0, "pop": 0, "dead": 0, "inj": 0,
                                    "h_ok": 0, "h_min": 0, "h_maj": 0,
                                    "h_dst": 0, "disp": 0, "hh": 0,
                                    "pcode": "", "region": "",
                                    "sub_group": "", "main_outer": ""})
    for x in deduped:
        m = x.get("official") or x["municipality"]
        muni_agg[m]["n"] += 1
        muni_agg[m]["pop"] += si(x.get("pop")) or 0
        muni_agg[m]["hh"] += si(x.get("hh")) or 0
        muni_agg[m]["dead"] += si(x.get("dead")) or 0
        muni_agg[m]["inj"] += si(x.get("injured")) or 0
        muni_agg[m]["h_ok"] += si(x.get("h_ok")) or 0
        muni_agg[m]["h_min"] += si(x.get("h_minor")) or 0
        muni_agg[m]["h_maj"] += si(x.get("h_major")) or 0
        muni_agg[m]["h_dst"] += si(x.get("h_destroyed")) or 0
        muni_agg[m]["disp"] += si(x.get("disp_pop")) or 0
        if not muni_agg[m]["pcode"]:
            muni_agg[m]["pcode"] = x.get("pcode", "")
            muni_agg[m]["region"] = x.get("region", "")
            muni_agg[m]["sub_group"] = x.get("sub_group", "")
            muni_agg[m]["main_outer"] = x.get("main_outer", "")

    # Severity derivation (deduplicated, cross-check only — does not modify SDR).
    # Policy (2026-05-01): Use IDA population + Tiered % Damage (IDA/OSM ratio).
    osm_counts = load_osm_building_counts()
    if osm_counts:
        print(f"  OSM building counts loaded: {len(osm_counts)} municipalities")
    _, sev_results = compute_severity(deduped, osm_counts=osm_counts)

    # Copernicus satellite data (if available)
    sat_rows = load_builtup_csv()
    sat_summary = load_summary()
    if sat_rows:
        print(f"  Copernicus satellite points: {len(sat_rows)}")
        sat_rows = spatial_join_adm2(sat_rows)
        sat_agg = aggregate_by_municipality(sat_rows)
        comparison = build_comparison(muni_agg, sat_agg, sev_results)
        print(f"  Copernicus municipalities matched: {len(sat_agg)}")
    else:
        sat_agg = {}
        comparison = []

    # Copernicus environmental damage layers
    env_data = load_observed_areas()
    transport_data = load_transport_damage()
    if env_data["landslide_count"]:
        print(f"  Landslides: {env_data['landslide_count']} "
              f"({env_data['landslide_area_ha']} ha)")
    if env_data["tree_loss_count"]:
        print(f"  Tree cover loss: {env_data['tree_loss_count']} polygons "
              f"({env_data['tree_loss_area_ha']} ha)")
    if transport_data["count"]:
        print(f"  Transport damage: {transport_data['count']} segments "
              f"({transport_data['total_length_m'] / 1000:.1f} km)")

    # WFP / Vantor satellite data (if available)
    wfp_rows = load_wfp_csv()
    if wfp_rows:
        print(f"  WFP/Vantor points: {len(wfp_rows)}")
        wfp_rows = spatial_join_wfp_adm2(wfp_rows)
        wfp_agg = aggregate_wfp_by_municipality(wfp_rows)
        print(f"  WFP municipalities matched: {len(wfp_agg)}")
        wfp_damaged = sum(1 for r in wfp_rows
                          if float(r.get("damage_score", 0)) >= 0.70)
        print(f"  WFP likely damaged (score>=0.70): {wfp_damaged}")
    else:
        wfp_agg = {}

    # Three-way comparison (if both satellite sources available)
    tri_comparison = []
    if sat_agg or wfp_agg:
        tri_comparison = build_tri_comparison(
            muni_agg, sat_agg, wfp_agg, sev_results)

    # ── 3-tier severity merge: IDA > Satellite > SDR ──
    sat_sev = compute_satellite_severity(sat_agg, wfp_agg)
    merged = merge_severity(sev_results, sat_sev, pcm)

    # Apply merged phases to pcm and sinlaku records
    for key, mg in merged.items():
        if key in pcm:
            pcm[key]["phase"] = mg["phase"]
            pcm[key]["label"] = mg["label"]
    for r in sinlaku:
        m = r.get("official") or r["municipality"]
        key = m.lower()
        if key in pcm:
            r["phase"] = pcm[key]["phase"]

    # Re-derive sev_results phases to match merged (for sheets that use it)
    for m, sr in sev_results.items():
        key = m.lower()
        if key in merged:
            sr["derived"] = merged[key]["phase"]

    # Persist to severity CSV
    # (Affected pop computed here so it can be included in severity CSV)
    from ida.sheet_affected_pop import compute_affected_pop
    aff_pop_results, aff_pop_total = compute_affected_pop(pcm, muni_agg)
    write_severity_csv(pcm, merged, affected_pop_data=aff_pop_results)

    # Report merge summary
    tier_counts = {"IDA": 0, "Satellite": 0, "SDR": 0}
    for mg in merged.values():
        if mg["source_type"] == "IDA":
            tier_counts["IDA"] += 1
        elif mg["source_type"] == "SDR":
            tier_counts["SDR"] += 1
        else:
            tier_counts["Satellite"] += 1
    print(f"  Severity merge: IDA={tier_counts['IDA']}, "
          f"Satellite={tier_counts['Satellite']}, SDR={tier_counts['SDR']}")

    # Build workbook
    wb = Workbook()
    wb.remove(wb.active)

    sheet_dashboard.write(wb, sinlaku, pcm, muni_agg, totals, sev_results,
                          sat_summary=sat_summary, sat_agg=sat_agg,
                          wfp_agg=wfp_agg)
    sheet_all_data.write(wb, sinlaku)
    sheet_detail.write(wb, sinlaku)
    covered = sheet_coverage.write(wb, sinlaku, pcm)
    sheet_quality.write(wb, sinlaku)

    # Severity & Affected Population (key analytical outputs — placed early)
    sheet_severity.write(wb, sev_results, pcm)
    sheet_affected_pop.write_from_results(wb, aff_pop_results, aff_pop_total)
    print(f"  Affected population (Central): {aff_pop_total:,}")

    # Sectoral analysis sheets
    sheet_housing.write(wb, sinlaku, pcm, totals)
    sheet_wash.write(wb, sinlaku, pcm)
    sheet_food.write(wb, sinlaku, pcm)
    sheet_displacement.write(wb, sinlaku, pcm)
    sheet_health.write(wb, sinlaku, pcm)
    sheet_crosstab.write(wb, sinlaku, pcm, muni_agg, sev_results)
    sheet_metadata.write(wb, sinlaku, pcm, covered)
    if comparison:
        sheet_satellite.write(wb, comparison, sat_summary,
                              env_data=env_data,
                              transport_data=transport_data,
                              wfp_agg=wfp_agg)
    if sat_rows:
        sheet_sat_all_data.write(wb, sat_rows)
    if tri_comparison:
        sheet_wfp_comparison.write(wb, tri_comparison, sat_summary,
                                   wfp_rows, env_data, transport_data)
    if wfp_rows:
        sheet_wfp_all_data.write(wb, wfp_rows)
    sheet_field_definitions.write(wb, sinlaku)

    # Questionnaire section-by-section analysis sheets
    sheet_q1_access.write(wb, sinlaku, pcm)
    sheet_q2_comms.write(wb, sinlaku, pcm)
    sheet_q3_demographics.write(wb, sinlaku, pcm)
    sheet_q4_wash_detail.write(wb, sinlaku, pcm)
    sheet_q5_infrastructure.write(wb, sinlaku, pcm)
    sheet_q6_shelter.write(wb, sinlaku, pcm)
    sheet_q8_education.write(wb, sinlaku, pcm)
    sheet_q10_environment.write(wb, sinlaku, pcm)
    sheet_q11_security.write(wb, sinlaku, pcm)

    # Data completeness matrix
    sheet_data_completeness.write(wb, recs, sinlaku)

    wb.save(OUT_PATH)
    print(f"\nCreated: {OUT_PATH}")
    print(f"  Sheets: {[s.title for s in wb.worksheets]}")
    print(f"  Records: {len(sinlaku)} Sinlaku records in workbook")

    # Standalone GIS/PowerBI export
    gis_path = sheet_gis.write(sinlaku, pcm, muni_agg, sev_results,
                               cop_agg=sat_agg, wfp_agg=wfp_agg,
                               affected_pop_data=aff_pop_results)
    print(f"  GIS Export: {gis_path}")

    # Static-name copy (no timestamp) for stable references
    from pathlib import Path
    import shutil
    static_gis = Path(gis_path).parent / "IDA_GIS_Export.xlsx"
    shutil.copy2(gis_path, static_gis)
    print(f"  GIS Export (static): {static_gis}")

    static_analysis = OUT_PATH.parent / "IDA_Analysis_Sinlaku.xlsx"
    shutil.copy2(OUT_PATH, static_analysis)
    print(f"  Analysis (static): {static_analysis}")

    # Archive previous outputs, keep only this run
    from archive_outputs import archive_previous
    moved = archive_previous(OUT_PATH.parent,
                             [OUT_PATH, gis_path, static_gis, static_analysis])
    if moved:
        print(f"  Archived {len(moved)} previous output(s) → archive/")


if __name__ == "__main__":
    main()
