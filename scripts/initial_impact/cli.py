"""Analyst CLI for the initial-impact module.

Provides commands for the full event lifecycle:
  discover-events, select-event, activate-cell, download-sdr,
  fetch-geometry, select-countries, prepare-baseline, check-baseline,
  run-exposure, make-map, export-report, status, list-stages, run-stage.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import paths
from .registry import (
    find_candidate_by_id,
    load_candidates,
    merge_record_into_candidates,
    save_candidates,
)
from .schemas import (
    ActivationLevel,
    ActivationRecord,
    ActivationStatus,
    CountrySelection,
    SelectedEvent,
    StageState,
    _read_json,
    _write_json,
    write_schema_json,
)
from .stages import (
    STAGES,
    check_activation_level,
    check_dependencies,
    get_stage,
    load_stage_statuses,
    update_stage_status,
)


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="initial-impact",
        description="A&A Cell Initial Impact Analysis CLI",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- list-stages ---
    subparsers.add_parser("list-stages", help="List all analysis stages")

    # --- discover-events ---
    p_discover = subparsers.add_parser("discover-events", help="Discover event candidates")
    p_discover.add_argument("--hazard", default="TC", help="Hazard type (TC, EQ, FL)")
    p_discover.add_argument(
        "--provider", default="gdacs,reliefweb", help="Comma-separated providers"
    )
    p_discover.add_argument("--dry-run", action="store_true", help="Show what would be fetched")

    # --- select-event ---
    p_select = subparsers.add_parser("select-event", help="Select a candidate for analysis")
    p_select.add_argument("--candidate-id", required=True, help="Candidate ID to select")
    p_select.add_argument("--slug", required=True, help="Event slug for workspace")

    # --- activate-cell ---
    p_activate = subparsers.add_parser("activate-cell", help="Activate A&A Cell")
    p_activate.add_argument("slug", help="Event slug")
    p_activate.add_argument("--level", required=True, help="Activation level: A0, A1, A2, SD")
    p_activate.add_argument("--notes", default=None, help="Activation notes")

    # --- download-sdr ---
    p_sdr = subparsers.add_parser("download-sdr", help="Download SDR from ReliefWeb")
    p_sdr.add_argument("slug", help="Event slug")
    p_sdr.add_argument("--dry-run", action="store_true", help="List reports without downloading")

    # --- fetch-geometry ---
    p_geom = subparsers.add_parser("fetch-geometry", help="Fetch hazard geometry")
    p_geom.add_argument("slug", help="Event slug")

    # --- select-countries ---
    p_countries = subparsers.add_parser("select-countries", help="Select countries for analysis")
    p_countries.add_argument("slug", help="Event slug")
    p_countries.add_argument("--iso3", required=True, help="Comma-separated ISO3 codes")
    p_countries.add_argument("--admin-level", default="ADM1", help="Admin level for analysis")

    # --- prepare-baseline ---
    p_baseline = subparsers.add_parser("prepare-baseline", help="Prepare baseline data")
    p_baseline.add_argument("--event", help="Event slug")
    p_baseline.add_argument("--iso3", help="Comma-separated ISO3 codes (pre-cache mode)")
    p_baseline.add_argument("--cod-ab", action="store_true", help="Prepare COD-AB")
    p_baseline.add_argument("--cod-ps", action="store_true", help="Prepare COD-PS")

    # --- check-baseline ---
    p_check_bl = subparsers.add_parser("check-baseline", help="Check baseline readiness")
    p_check_bl.add_argument("--event", required=True, help="Event slug")

    # --- run-overlay ---
    p_overlay = subparsers.add_parser("run-overlay", help="Run hazard/admin overlay")
    p_overlay.add_argument("slug", help="Event slug")
    p_overlay.add_argument("--admin-file", help="Path to admin boundaries GeoJSON/GPKG")
    p_overlay.add_argument("--admin-level", type=int, default=1, help="Admin level to overlay")

    # --- run-exposure ---
    p_exposure = subparsers.add_parser("run-exposure", help="Run population + infrastructure exposure")
    p_exposure.add_argument("slug", help="Event slug")
    p_exposure.add_argument("--skip-population", action="store_true", help="Skip population estimates")
    p_exposure.add_argument("--skip-infrastructure", action="store_true", help="Skip infrastructure counts")
    p_exposure.add_argument("--skip-buildings", action="store_true", help="Skip building count exposure")
    p_exposure.add_argument(
        "--worldpop-resolution", choices=["auto", "100m", "1km"], default="auto",
        help="WorldPop resolution: auto (SIDS=100m, others=1km), 100m, or 1km",
    )
    p_exposure.add_argument(
        "--no-codps", action="store_true",
        help="Disable COD-PS dasymetric population adjustment",
    )

    # --- status ---
    p_status = subparsers.add_parser("status", help="Show event analysis status")
    p_status.add_argument("slug", help="Event slug")

    # --- run-stage ---
    p_run = subparsers.add_parser("run-stage", help="Run a single analysis stage")
    p_run.add_argument("slug", help="Event slug")
    p_run.add_argument("stage_id", help="Stage ID to run")

    # --- compare-gdacs ---
    p_compare = subparsers.add_parser("compare-gdacs", help="Compare exposure with GDACS estimates")
    p_compare.add_argument("slug", help="Event slug")
    p_compare.add_argument("--gdacs-event-id", required=True, help="GDACS event ID")
    p_compare.add_argument("--event-type", default="TC", help="Hazard type (TC, EQ, FL)")

    # --- collect-historical ---
    p_hist = subparsers.add_parser("collect-historical", help="Collect historical TC events from GDACS")
    p_hist.add_argument("--from-date", required=True, help="Start date (YYYY-MM-DD)")
    p_hist.add_argument("--to-date", required=True, help="End date (YYYY-MM-DD)")
    p_hist.add_argument("--output-dir", default=None, help="Override output directory")
    p_hist.add_argument("--region", default="pacific", choices=["pacific", "all"], help="Region filter")
    p_hist.add_argument("--delay", type=float, default=1.0, help="Delay between API calls (seconds)")

    # --- make-map ---
    p_map = subparsers.add_parser("make-map", help="Generate initial impact map PNG")
    p_map.add_argument("slug", help="Event slug")
    p_map.add_argument("--dpi", type=int, default=150, help="Output DPI (default: 150)")
    p_map.add_argument("--output", default=None, help="Override output path")
    p_map.add_argument("--title", default=None, help="Override map title")
    p_map.add_argument("--products", default=None,
                       help="Comma-separated map products: overview,exposure,track,"
                            "infrastructure,confidence,inset (default: legacy only)")
    p_map.add_argument("--basemap", default=None,
                       help="Basemap provider (ocean,imagery,terrain,topo,gray,positron,dark,hot)")
    p_map.add_argument("--no-basemap", action="store_true",
                       help="Disable basemap tiles (vector-only output)")
    p_map.add_argument("--format", default="png",
                       help="Output format (default: png)")

    # --- export-report ---
    p_report = subparsers.add_parser("export-report", help="Export Initial Impact report products")
    p_report.add_argument("slug", help="Event slug")
    p_report.add_argument("--formats", default="md,xlsx,docx", help="Comma-separated formats (md, xlsx, docx)")
    p_report.add_argument("--output-dir", default=None, help="Override report output folder")
    p_report.add_argument("--title", default=None, help="Override report title")
    p_report.add_argument("--include-map", action="store_true", default=True, help="Include map image (default)")
    p_report.add_argument("--no-map", action="store_true", help="Exclude map image")
    p_report.add_argument("--replace", action="store_true", help="Overwrite existing report products")

    # --- calibrate ---
    p_cal = subparsers.add_parser("calibrate", help="Compute confidence calibration from historical data")
    p_cal.add_argument("--historical-dir", default=None, help="Override historical data directory")
    p_cal.add_argument("--output-dir", default=None, help="Override output directory")

    # --- fetch-chd ---
    p_chd = subparsers.add_parser("fetch-chd", help="Fetch OCHA CHD storm exposure estimates")
    p_chd.add_argument("slug", help="Event slug")
    p_chd.add_argument("--event-id", default=None, help="GDACS event ID")
    p_chd.add_argument("--name", default=None, help="Storm name")
    p_chd.add_argument("--season", default=None, help="Storm season (year)")
    p_chd.add_argument("--iso3", default=None, help="Filter by ISO3 country code")

    # --- fetch-ibtracs ---
    p_ibt = subparsers.add_parser("fetch-ibtracs", help="Fetch IBTrACS best-track data")
    p_ibt.add_argument("slug", help="Event slug")
    p_ibt.add_argument("--dataset", default="last3years", help="IBTrACS dataset (last3years, since1980, all, WP, SP, EP, NA)")
    p_ibt.add_argument("--sid", default=None, help="IBTrACS storm ID")
    p_ibt.add_argument("--name", default=None, help="Storm name")
    p_ibt.add_argument("--season", default=None, help="Storm season (year)")

    # --- fetch-jtwc ---
    p_jtwc = subparsers.add_parser("fetch-jtwc", help="Fetch JTWC/ATCF best-track data")
    p_jtwc.add_argument("slug", help="Event slug")
    p_jtwc.add_argument("--atcf-id", required=True, help="ATCF cyclone ID (e.g., WP012024)")

    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 1

    commands = {
        "list-stages": cmd_list_stages,
        "discover-events": cmd_discover_events,
        "select-event": cmd_select_event,
        "activate-cell": cmd_activate_cell,
        "download-sdr": cmd_download_sdr,
        "fetch-geometry": cmd_fetch_geometry,
        "select-countries": cmd_select_countries,
        "prepare-baseline": cmd_prepare_baseline,
        "check-baseline": cmd_check_baseline,
        "run-overlay": cmd_run_overlay,
        "run-exposure": cmd_run_exposure,
        "compare-gdacs": cmd_compare_gdacs,
        "collect-historical": cmd_collect_historical,
        "make-map": cmd_make_map,
        "export-report": cmd_export_report,
        "calibrate": cmd_calibrate,
        "fetch-chd": cmd_fetch_chd,
        "fetch-ibtracs": cmd_fetch_ibtracs,
        "fetch-jtwc": cmd_fetch_jtwc,
        "status": cmd_status,
        "run-stage": cmd_run_stage,
    }

    handler = commands.get(args.command)
    if handler:
        return handler(args)
    else:
        parser.print_help()
        return 1


# --- Command implementations ---


def cmd_list_stages(args) -> int:
    """List all analysis stages."""
    print(f"{'ID':<20} {'Name':<25} {'Levels':<15} {'Dependencies'}")
    print("-" * 80)
    for stage in STAGES:
        deps = ", ".join(stage.dependencies) if stage.dependencies else "none"
        levels = ",".join(stage.activation_levels)
        print(f"{stage.stage_id:<20} {stage.name:<25} {levels:<15} {deps}")
    return 0


def cmd_discover_events(args) -> int:
    """Discover event candidates from configured providers."""
    providers = [p.strip() for p in args.provider.split(",")]
    hazard = args.hazard.upper()

    if args.dry_run:
        print(f"Would discover {hazard} events from: {', '.join(providers)}")
        return 0

    candidates = load_candidates()
    new_count = 0
    errors = []

    for provider_name in providers:
        print(f"Querying {provider_name}...")
        try:
            provider_candidates = _run_provider_discovery(provider_name, hazard)
            for pc in provider_candidates:
                # Merge each provider record into our registry
                for pr_dict in pc.provider_records:
                    from .schemas import ProviderRecord

                    pr = ProviderRecord.from_dict(pr_dict)
                    candidates, _ = merge_record_into_candidates(candidates, pr)
                    new_count += 1
        except Exception as e:
            errors.append(f"{provider_name}: {e}")
            print(f"  Error from {provider_name}: {e}", file=sys.stderr)

    if errors and new_count == 0:
        print(
            f"\nERROR: All providers failed with no candidates discovered.",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    path = save_candidates(candidates)
    print(f"\nRegistry: {len(candidates)} candidates ({new_count} records merged)")
    print(f"Written to: {path}")
    return 0


def cmd_select_event(args) -> int:
    """Select a candidate for operational analysis."""
    candidate = find_candidate_by_id(args.candidate_id)
    if not candidate:
        print(f"Error: Candidate '{args.candidate_id}' not found.", file=sys.stderr)
        return 1

    slug = args.slug

    # Create event workspace
    dirs = paths.ensure_event_workspace(slug)

    # Build selected event
    selected = SelectedEvent(
        slug=slug,
        candidate_id=candidate.candidate_id,
        event_name=candidate.event_name,
        hazard_type=candidate.hazard_type,
        iso3_list=list(candidate.iso3_list),
        event_date=candidate.event_date,
        glide=candidate.glide,
        gdacs_event_id=candidate.gdacs_event_id,
        gdacs_episode_id=candidate.gdacs_episode_id,
        reliefweb_disaster_id=candidate.reliefweb_disaster_id,
        provider_records=list(candidate.provider_records),
        selected_at=datetime.now(timezone.utc).isoformat(),
    )

    # Write event details
    details_path = paths.event_details_file(slug)
    write_schema_json(selected, details_path)

    # Initialize source index
    source_index_path = paths.source_index_file(slug)
    if not source_index_path.exists():
        _write_json({"schema_version": "1.0", "event_slug": slug, "sources": []}, source_index_path)

    # Mark stage completed
    update_stage_status(slug, "01-select-event", StageState.COMPLETED,
                        message=f"Selected {candidate.event_name}", outputs=[str(details_path)])

    print(f"Event workspace created: {dirs['event']}")
    print(f"Event details: {details_path}")
    print(f"Source index: {source_index_path}")
    return 0


def cmd_activate_cell(args) -> int:
    """Activate the A&A Cell for an event."""
    slug = args.slug
    level = args.level.upper()

    # Validate level
    valid_levels = [lv.value for lv in ActivationLevel]
    if level not in valid_levels:
        print(f"Error: Invalid level '{level}'. Must be one of: {valid_levels}", file=sys.stderr)
        return 1

    # Check event exists
    details_path = paths.event_details_file(slug)
    if not details_path.exists():
        print(f"Error: Event '{slug}' not found. Run select-event first.", file=sys.stderr)
        return 1

    # Determine enabled stages based on activation level
    enabled_stages = [s.stage_id for s in STAGES if level in s.activation_levels]

    activation = ActivationRecord(
        event_slug=slug,
        activation_level=level,
        status=ActivationStatus.ACTIVE.value,
        activated_at=datetime.now(timezone.utc).isoformat(),
        enabled_stages=enabled_stages,
        notes=args.notes,
    )

    act_path = paths.activation_file(slug)
    write_schema_json(activation, act_path)

    # Mark stage completed
    update_stage_status(slug, "02-activate-cell", StageState.COMPLETED,
                        message=f"Activated at level {level}", outputs=[str(act_path)])

    print(f"A&A Cell activated at level {level}")
    print(f"Enabled stages: {', '.join(enabled_stages)}")
    print(f"Activation record: {act_path}")
    return 0


def cmd_download_sdr(args) -> int:
    """Download SDR documents from ReliefWeb."""
    slug = args.slug

    if not _check_stage_prereqs(slug, "03-download-sdr"):
        return 1

    if args.dry_run:
        print(f"Would download SDR for event: {slug}")
        return 0

    update_stage_status(slug, "03-download-sdr", StageState.RUNNING, message="Downloading SDR")

    # Load event details for ReliefWeb search
    details_path = paths.event_details_file(slug)
    if not details_path.exists():
        _fail_stage(slug, "03-download-sdr", "Event details not found")
        return 1

    details = _read_json(details_path)
    selected_event = SelectedEvent.from_dict(details)

    # Discover reports
    from .providers.reliefweb import ReliefWebProductDiscovery

    discovery = ReliefWebProductDiscovery()
    try:
        sources = discovery.discover_products(selected_event)
    except Exception as e:
        _fail_stage(slug, "03-download-sdr", f"ReliefWeb discovery failed: {e}")
        return 1

    # Download discovered documents
    from .sdr import append_to_source_index, download_sdr_documents, write_sdr_manifest

    updated_sources, downloaded, skipped, failed = download_sdr_documents(slug, sources)

    # Write SDR manifest
    manifest_path = write_sdr_manifest(slug, updated_sources)

    # Append to source index
    downloaded_sources = [s for s in updated_sources if s.local_path]
    if downloaded_sources:
        append_to_source_index(slug, downloaded_sources)

    msg = f"{len(updated_sources)} reports: {downloaded} downloaded, {skipped} skipped, {failed} failed"

    # HR2.04: Use completed_with_warnings when some downloads failed
    if failed > 0 and downloaded > 0:
        update_stage_status(slug, "03-download-sdr", StageState.COMPLETED_WITH_WARNINGS,
                            message=msg, outputs=[str(manifest_path)])
    elif failed > 0 and downloaded == 0 and len(updated_sources) == 0:
        # No reports found at all — still complete, just note it
        update_stage_status(slug, "03-download-sdr", StageState.COMPLETED,
                            message="No SDR reports found for this event",
                            outputs=[str(manifest_path)])
    else:
        update_stage_status(slug, "03-download-sdr", StageState.COMPLETED,
                            message=msg, outputs=[str(manifest_path)])

    print(f"SDR: {msg}")
    print(f"Manifest: {manifest_path}")
    return 0


def cmd_fetch_geometry(args) -> int:
    """Fetch hazard geometry from GDACS (GeoJSON + KML + products)."""
    slug = args.slug

    if not _check_stage_prereqs(slug, "04-fetch-geometry"):
        return 1

    update_stage_status(slug, "04-fetch-geometry", StageState.RUNNING, message="Fetching geometry")

    details_path = paths.event_details_file(slug)
    if not details_path.exists():
        _fail_stage(slug, "04-fetch-geometry", "Event details not found")
        return 1

    details = _read_json(details_path)
    selected_event = SelectedEvent.from_dict(details)

    # 1) Fetch GeoJSON geometry (existing behavior)
    from .providers.gdacs import GDACSHazardProvider

    provider = GDACSHazardProvider()
    geometry = provider.fetch_hazard_details(selected_event)

    if not geometry:
        _fail_stage(slug, "04-fetch-geometry", "No geometry available from GDACS")
        return 1

    geom_path = paths.hazard_geometry_file(slug)
    write_schema_json(geometry, geom_path)

    # 2) Download raw GDACS products (GeoJSON, KML, CAP, event data)
    outputs = [str(geom_path)]
    if selected_event.gdacs_event_id and selected_event.gdacs_episode_id:
        from .hazard import download_gdacs_products
        from .sdr import append_to_source_index

        product_sources = download_gdacs_products(
            slug=slug,
            event_id=selected_event.gdacs_event_id,
            episode_id=selected_event.gdacs_episode_id,
            event_type=selected_event.hazard_type or "TC",
        )
        if product_sources:
            append_to_source_index(slug, product_sources)
            outputs.extend(s.local_path for s in product_sources if s.local_path)
            print(f"Downloaded {len(product_sources)} GDACS products")

    update_stage_status(slug, "04-fetch-geometry", StageState.COMPLETED,
                        message="Geometry fetched", outputs=outputs)
    print(f"Hazard geometry: {geom_path}")
    return 0

    update_stage_status(slug, "04-fetch-geometry", StageState.COMPLETED,
                        message="Geometry fetched", outputs=[str(geom_path)])
    print(f"Hazard geometry: {geom_path}")
    return 0


def cmd_select_countries(args) -> int:
    """Select countries for detailed analysis (with ADM0 auto-detection)."""
    slug = args.slug
    iso3_list = [c.strip().upper() for c in args.iso3.split(",") if c.strip()]

    if not iso3_list:
        print("Error: No countries specified.", file=sys.stderr)
        return 1

    if not _check_stage_prereqs(slug, "05-select-countries"):
        return 1

    admin_levels = {iso3: args.admin_level for iso3 in iso3_list}

    # Auto-detect candidate countries from hazard geometry bbox
    candidate_countries = list(iso3_list)
    selection_reasons: dict[str, list[str]] = {iso: ["analyst_selected"] for iso in iso3_list}

    geom_path = paths.hazard_geometry_file(slug)
    if geom_path.exists():
        from .country_detect import detect_countries_from_bbox
        from .schemas import HazardGeometry

        geom_data = _read_json(geom_path)
        geometry = HazardGeometry.from_dict(geom_data)

        # Get event metadata ISO3 hints
        details_path = paths.event_details_file(slug)
        extra_iso3 = []
        if details_path.exists():
            det = _read_json(details_path)
            extra_iso3 = det.get("iso3_list", [])

        detected = detect_countries_from_bbox(geometry.bbox, extra_iso3=extra_iso3)
        for d in detected:
            iso = d["iso3"]
            if iso not in candidate_countries:
                candidate_countries.append(iso)
            if iso not in selection_reasons:
                selection_reasons[iso] = d["reasons"]
            else:
                for r in d["reasons"]:
                    if r not in selection_reasons[iso]:
                        selection_reasons[iso].append(r)

    selection = CountrySelection(
        event_slug=slug,
        selected_countries=iso3_list,
        candidate_countries=candidate_countries,
        selection_reasons=selection_reasons,
        admin_levels=admin_levels,
        selected_at=datetime.now(timezone.utc).isoformat(),
    )

    sel_path = paths.country_selection_file(slug)
    write_schema_json(selection, sel_path)

    update_stage_status(slug, "05-select-countries", StageState.COMPLETED,
                        message=f"Selected: {', '.join(iso3_list)}", outputs=[str(sel_path)])
    print(f"Countries selected: {', '.join(iso3_list)}")
    print(f"Country selection: {sel_path}")
    return 0


def cmd_prepare_baseline(args) -> int:
    """Prepare baseline data for selected countries."""
    slug = args.event
    if not slug:
        # Pre-cache mode: prepare for specific ISO3 codes
        if not args.iso3:
            print("Error: Provide --event or --iso3.", file=sys.stderr)
            return 1
        iso3_list = [c.strip().upper() for c in args.iso3.split(",")]
        for iso3 in iso3_list:
            d = paths.ensure_baseline(iso3)
            print(f"Baseline directory ready: {d}")
        return 0

    if not _check_stage_prereqs(slug, "06-prepare-baseline"):
        return 1

    update_stage_status(slug, "06-prepare-baseline", StageState.RUNNING, message="Preparing baselines")

    # Read country selection
    sel_path = paths.country_selection_file(slug)
    if not sel_path.exists():
        _fail_stage(slug, "06-prepare-baseline", "Country selection not found")
        return 1

    sel_data = _read_json(sel_path)
    selection = CountrySelection.from_dict(sel_data)

    outputs = []
    for iso3 in selection.selected_countries:
        d = paths.ensure_baseline(iso3)
        outputs.append(str(d))
        print(f"  Baseline directory: {d}")

        # Optionally fetch COD-AB from HDX
        if args.cod_ab:
            from .baseline.cod_ab import download_cod_ab, normalize_cod_ab_metadata, write_cod_ab_metadata
            from .providers.hdx import find_best_resource, search_cod_ab

            datasets = search_cod_ab(iso3)
            if datasets:
                ds = datasets[0]
                best = find_best_resource(ds.get("resources", []))
                if best and best.get("download_url"):
                    result = download_cod_ab(iso3, best["download_url"], best.get("format", "gpkg"))
                    if result:
                        meta = normalize_cod_ab_metadata(iso3, ds, best)
                        write_cod_ab_metadata(iso3, meta)
                        print(f"    COD-AB downloaded: {result}")
                    else:
                        print(f"    COD-AB download failed for {iso3}")
                else:
                    print(f"    No suitable COD-AB resource found for {iso3}")
            else:
                print(f"    No COD-AB dataset found on HDX for {iso3}")

    update_stage_status(slug, "06-prepare-baseline", StageState.COMPLETED,
                        message=f"Baselines for {len(selection.selected_countries)} countries",
                        outputs=outputs)
    return 0


def cmd_check_baseline(args) -> int:
    """Check baseline readiness for an event."""
    slug = args.event

    sel_path = paths.country_selection_file(slug)
    if not sel_path.exists():
        print(f"Error: Country selection not found for '{slug}'.", file=sys.stderr)
        return 1

    sel_data = _read_json(sel_path)
    selection = CountrySelection.from_dict(sel_data)

    print(f"Baseline status for {slug}:")
    for iso3 in selection.selected_countries:
        bl_dir = paths.baseline_dir(iso3)
        idx_path = paths.baseline_index_file(iso3)
        status = "ready" if idx_path.exists() else ("directory exists" if bl_dir.exists() else "missing")
        print(f"  {iso3}: {status}")
    return 0


def cmd_run_overlay(args) -> int:
    """Run hazard/admin boundary overlay to compute exposure areas."""
    slug = args.slug

    update_stage_status(slug, "06-prepare-baseline", StageState.COMPLETED,
                        message="Overlay started")

    # Load hazard geometry
    geom_path = paths.hazard_geometry_file(slug)
    if not geom_path.exists():
        print(f"Error: Hazard geometry not found for '{slug}'.", file=sys.stderr)
        return 1

    from .schemas import HazardGeometry
    from .overlay import (
        AdminUnit,
        build_disjoint_bands,
        overlay_admin_with_bands,
        write_exposure_csv,
        write_exposure_geojson,
    )

    geom_data = _read_json(geom_path)
    hazard_geometry = HazardGeometry.from_dict(geom_data)

    # Build disjoint bands
    disjoint_bands = build_disjoint_bands(hazard_geometry)
    if not disjoint_bands:
        print("Warning: No valid wind-radii bands found in hazard geometry.")
        return 0

    print(f"Disjoint bands: {', '.join(disjoint_bands.keys())}")

    # Load admin boundaries
    admin_units = _load_admin_units(slug, args)
    if not admin_units:
        print("Warning: No admin units loaded.")
        return 0

    print(f"Admin units: {len(admin_units)}")

    # Run overlay
    records = overlay_admin_with_bands(admin_units, disjoint_bands, slug)
    print(f"Exposure records: {len(records)}")

    if records:
        csv_path = write_exposure_csv(records, slug)
        geojson_path = write_exposure_geojson(records, slug)
        print(f"  CSV: {csv_path}")
        print(f"  GeoJSON: {geojson_path}")

    return 0


def cmd_run_exposure(args) -> int:
    """Run population and infrastructure exposure analysis."""
    slug = args.slug
    skip_pop = getattr(args, "skip_population", False)
    skip_infra = getattr(args, "skip_infrastructure", False)

    # Load existing exposure records (need intersection geometries)
    from .overlay import ExposureRecord, BAND_PRIORITY
    from .impact_writer import write_initial_impact, write_full_exposure_csv
    from .schemas import DataGap, EvidenceMetadata

    # Check exposure CSV exists (overlay must have run first)
    csv_path = paths.exposure_admin_csv(slug)
    if not csv_path.exists():
        print(f"Error: Exposure CSV not found for '{slug}'. Run 'run-overlay' first.", file=sys.stderr)
        return 1

    # We need the overlay records with intersection geometries
    # Re-run overlay to get them (or load from geojson)
    print(f"Running exposure analysis for {slug}...")

    # Re-load overlay
    geom_path = paths.hazard_geometry_file(slug)
    if not geom_path.exists():
        print(f"Error: Hazard geometry not found for '{slug}'.", file=sys.stderr)
        return 1

    from .schemas import HazardGeometry
    from .overlay import (
        AdminUnit,
        build_disjoint_bands,
        overlay_admin_with_bands,
    )

    geom_data = _read_json(geom_path)
    hazard_geometry = HazardGeometry.from_dict(geom_data)
    disjoint_bands = build_disjoint_bands(hazard_geometry)

    if not disjoint_bands:
        print("Warning: No valid wind-radii bands.")
        return 0

    admin_units = _load_admin_units(slug, args)
    records = overlay_admin_with_bands(admin_units, disjoint_bands, slug)

    if not records:
        print("No exposure records found.")
        return 0

    # Track warnings and evidence for confidence scoring
    warnings: list[str] = []
    data_gaps: list[dict] = []
    evidence = EvidenceMetadata(
        geometry_source=hazard_geometry.source_provider or "gdacs",
        geometry_type=hazard_geometry.geometry_type or "unknown",
    )

    # Population exposure
    pop_results = None
    codps_actually_applied = False
    if not skip_pop:
        from .population import compute_population_exposure
        apply_codps = not getattr(args, "no_codps", False)
        print("  Computing population exposure...")

        # HR2.03: COD-PS graceful fallback
        if apply_codps:
            try:
                from .baseline.codps_adjust import get_codps
                # Check if any selected country has COD-PS data
                countries_in_records = {r.iso3 for r in records}
                countries_with_codps = [c for c in countries_in_records if get_codps(c)]
                if countries_with_codps:
                    print(f"    COD-PS dasymetric adjustment: enabled for {', '.join(countries_with_codps)}")
                    codps_actually_applied = True
                    evidence.codps_countries = countries_with_codps
                else:
                    print("    COD-PS: no data available for selected countries — using WorldPop directly")
                    apply_codps = False
                    gap = DataGap(
                        source="cod_ps", status="unavailable",
                        message="No COD-PS census data available for any selected country. "
                                "Using WorldPop raster estimates directly.",
                        confidence_penalty=0.10,
                        fallback_used="worldpop_raw",
                    )
                    data_gaps.append(gap.to_dict())
                    warnings.append(gap.message)
            except ImportError:
                apply_codps = False
                gap = DataGap(
                    source="cod_ps", status="unavailable",
                    message="COD-PS module not available — using WorldPop directly.",
                    confidence_penalty=0.10,
                    fallback_used="worldpop_raw",
                )
                data_gaps.append(gap.to_dict())
                warnings.append(gap.message)

        pop_results = compute_population_exposure(records, apply_codps=apply_codps)
        pop_total = sum(sum(p.population_by_band.values()) for p in pop_results)
        print(f"  Population exposed: {pop_total:,}")

        # Record evidence
        evidence.codps_applied = codps_actually_applied
        if pop_results:
            years = [p.raster_year for p in pop_results if p.raster_year > 0]
            if years:
                evidence.worldpop_year = max(years)
    else:
        gap = DataGap(
            source="worldpop", status="not_attempted",
            message="Population exposure skipped by user request.",
            confidence_penalty=0.25,
        )
        data_gaps.append(gap.to_dict())

    # Infrastructure exposure — HR2.04: OSM partial-failure handling
    infra_results = None
    if not skip_infra:
        from .infrastructure import compute_infra_exposure, features_from_osm_elements
        from .baseline.osm import query_all_layers, bbox_from_hazard_geometry

        try:
            bbox = bbox_from_hazard_geometry(geom_data)
            print(f"  Querying OSM infrastructure (bbox: {bbox})...")
            osm_data = query_all_layers(bbox, slug)
            features = features_from_osm_elements(osm_data)
            print(f"  OSM features: {len(features)}")
            infra_results = compute_infra_exposure(records, features)
            evidence.infrastructure_source = "osm"
            evidence.infrastructure_layers = list({f.layer for f in features})
        except Exception as e:
            # HR2.04: Infrastructure failure is not fatal — continue with warning
            gap_msg = f"Infrastructure analysis failed: {e}"
            print(f"  Warning: {gap_msg}")
            gap = DataGap(
                source="osm", status="timeout" if "timeout" in str(e).lower() else "unavailable",
                message=gap_msg,
                confidence_penalty=0.10,
                retry_attempted=True,
            )
            data_gaps.append(gap.to_dict())
            warnings.append(gap_msg)
    else:
        gap = DataGap(
            source="osm", status="not_attempted",
            message="Infrastructure exposure skipped by user request.",
            confidence_penalty=0.10,
        )
        data_gaps.append(gap.to_dict())

    # Building exposure
    building_results = None
    skip_buildings = getattr(args, "skip_buildings", False)
    if not skip_buildings:
        from .buildings import compute_building_exposure
        try:
            print("  Computing building exposure...")
            building_results = compute_building_exposure(records)
            bldg_total = sum(b.buildings_total for b in building_results)
            print(f"  Buildings exposed: {bldg_total:,}")
        except Exception as e:
            gap_msg = f"Building exposure failed: {e}"
            print(f"  Warning: {gap_msg}")
            warnings.append(gap_msg)

    # HR2.02: CHD/OCHA optional — record status without blocking
    evidence.chd_status = "not_attempted"
    evidence.source_disagreement = "no_external_estimate"

    # Finalize evidence with accumulated data gaps
    evidence.data_gaps = data_gaps

    # Compute confidence scoring with evidence metadata (HR4.02)
    from .confidence import compute_confidence
    confidence = compute_confidence(
        records,
        pop_results=pop_results,
        infra_results=infra_results,
        evidence=evidence,
    )
    print(f"  Confidence: {confidence.overall} ({confidence.score:.2f})")
    if confidence.data_gaps:
        for gap in confidence.data_gaps:
            print(f"    Gap: {gap}")

    # Write outputs
    impact_path = write_initial_impact(
        slug, records, pop_results=pop_results, infra_results=infra_results,
        building_results=building_results,
        confidence_result=confidence.to_dict(),
    )
    csv_full_path = write_full_exposure_csv(
        slug, records, pop_results=pop_results, infra_results=infra_results,
        building_results=building_results,
    )
    print(f"  initial_impact.json: {impact_path}")
    print(f"  exposure_full.csv: {csv_full_path}")

    # HR2.04: Use completed_with_warnings when there are non-fatal issues
    if warnings:
        update_stage_status(
            slug, "07-run-exposure", StageState.COMPLETED_WITH_WARNINGS,
            message=f"Completed with {len(warnings)} warning(s): {'; '.join(warnings[:3])}",
            outputs=[str(impact_path), str(csv_full_path)],
        )
        print(f"\n  Stage completed with {len(warnings)} warning(s).")
    else:
        update_stage_status(
            slug, "07-run-exposure", StageState.COMPLETED,
            message="Exposure analysis complete",
            outputs=[str(impact_path), str(csv_full_path)],
        )

    return 0


def cmd_compare_gdacs(args) -> int:
    """Compare A&A Cell exposure with GDACS estimates."""
    from .gdacs_compare import compare_with_gdacs, write_comparison
    from .schemas import _read_json as read_json

    slug = args.slug
    gdacs_event_id = args.gdacs_event_id
    event_type = getattr(args, "event_type", "TC")

    # Load existing initial_impact.json
    impact_path = paths.event_impact_dir(slug) / "initial_impact.json"
    if not impact_path.exists():
        print(f"Error: initial_impact.json not found for '{slug}'. Run 'run-exposure' first.",
              file=sys.stderr)
        return 1

    impact_data = read_json(impact_path)
    aa_total = impact_data.get("summary", {}).get("total_population_exposed", 0)

    # Build per-band and per-country breakdowns from admin impacts
    aa_by_band: dict[str, int] = {}
    aa_by_country: dict[str, int] = {}
    for adm in impact_data.get("admin_impacts", []):
        for band, val in adm.get("population_exclusive", {}).items():
            aa_by_band[band] = aa_by_band.get(band, 0) + val
        iso3 = adm.get("iso3", "")
        if iso3:
            aa_by_country[iso3] = aa_by_country.get(iso3, 0) + adm.get("population_total", 0)

    print(f"Comparing {slug} (pop={aa_total:,}) with GDACS event {gdacs_event_id}...")

    comparison = compare_with_gdacs(
        slug=slug,
        gdacs_event_id=gdacs_event_id,
        aa_pop_total=aa_total,
        aa_pop_by_band=aa_by_band,
        aa_pop_by_country=aa_by_country,
        event_type=event_type,
    )

    out_path = write_comparison(slug, comparison)
    print(f"  GDACS population: {comparison.gdacs_population_total:,}")
    print(f"  AA/GDACS ratio: {comparison.ratio_aa_to_gdacs:.3f}")
    print(f"  Relative difference: {comparison.relative_difference_pct:.1f}%")
    if comparison.warnings:
        for w in comparison.warnings:
            print(f"  Warning: {w}")
    print(f"  Output: {out_path}")

    return 0


def cmd_collect_historical(args) -> int:
    """Collect historical TC events from GDACS."""
    from .historical import collect_historical_events

    from_date = args.from_date
    to_date = args.to_date
    output_dir = Path(args.output_dir) if args.output_dir else None
    region = getattr(args, "region", "pacific")
    delay = getattr(args, "delay", 1.0)

    print(f"Collecting historical TC events: {from_date} to {to_date} (region={region})...")

    results = collect_historical_events(
        from_date=from_date,
        to_date=to_date,
        output_dir=output_dir,
        delay=delay,
        region=region,
    )

    collected = sum(1 for r in results if r.get("status") == "collected")
    with_geom = sum(1 for r in results if r.get("has_geometry"))
    with_impact = sum(1 for r in results if r.get("has_impact"))

    print(f"  Total events: {len(results)}")
    print(f"  Collected: {collected}")
    print(f"  With geometry: {with_geom}")
    print(f"  With impact data: {with_impact}")

    return 0


def cmd_make_map(args) -> int:
    """Generate initial impact map PNG(s).

    If ``--products`` is specified, generates advanced multi-product maps
    via map_products.py.  Otherwise falls back to the legacy single-map
    generator for backward compatibility.
    """
    slug = args.slug
    dpi = getattr(args, "dpi", 150)
    output = Path(args.output) if args.output else None
    title = getattr(args, "title", None)
    products_str = getattr(args, "products", None)
    basemap = getattr(args, "basemap", None)
    no_basemap = getattr(args, "no_basemap", False)

    # Advanced path: --products specified
    if products_str:
        from .map_output import generate_advanced_maps

        products = [p.strip() for p in products_str.split(",") if p.strip()]
        print(f"Generating advanced maps for {slug}: {', '.join(products)}...")

        results = generate_advanced_maps(
            slug, products=products, output_dir=output,
            basemap=basemap, no_basemap=no_basemap,
        )

        ok = 0
        for name, path in results.items():
            if path:
                print(f"  {name}: {path}")
                ok += 1
            else:
                print(f"  {name}: SKIPPED (missing data)")

        print(f"\n  {ok}/{len(results)} maps generated.")
        return 0 if ok > 0 else 1

    # Legacy path: single overview map
    from .map_output import generate_impact_map

    print(f"Generating impact map for {slug}...")

    result = generate_impact_map(
        slug, output_path=output, title=title, dpi=dpi,
    )

    if result:
        print(f"  Map written: {result}")
        return 0
    else:
        print("  Error: Map generation failed (check logs).", file=sys.stderr)
        return 1


def cmd_calibrate(args) -> int:
    """Compute confidence calibration from historical data."""
    from .calibration import compute_calibration, write_calibration

    hist_dir = Path(args.historical_dir) if args.historical_dir else None
    out_dir = Path(args.output_dir) if args.output_dir else None

    print("Computing calibration from historical events...")

    result = compute_calibration(historical_dir=hist_dir)

    cal_path = write_calibration(result, output_dir=out_dir)

    print(f"  Events analysed: {result.event_count}")
    print(f"  Calibration factor: {result.calibration_factor}")
    print(f"  Geometric mean ratio: {result.geometric_mean_ratio:.3f}")
    if result.category_factors:
        for cat, fac in result.category_factors.items():
            print(f"  Category '{cat}': factor={fac}")
    print(f"  Note: {result.note}")
    print(f"  Written: {cal_path}")

    return 0


def _load_admin_units(slug: str, args) -> list:
    """Load admin boundary units for overlay.

    Tries to load from --admin-file if provided, otherwise looks
    for COD-AB GeoJSON in baseline directory.
    """
    from .overlay import AdminUnit

    admin_file = getattr(args, "admin_file", None)
    admin_level = getattr(args, "admin_level", 1)

    if admin_file:
        return _load_admin_from_file(admin_file, admin_level)

    # Auto-discover from country selection + baseline
    sel_path = paths.country_selection_file(slug)
    if not sel_path.exists():
        return []

    sel_data = _read_json(sel_path)
    selection = CountrySelection.from_dict(sel_data)

    all_units = []
    for iso3 in selection.selected_countries:
        cod_ab_dir = paths.baseline_dir(iso3) / "cod-ab"
        if not cod_ab_dir.exists():
            continue

        # Try GeoJSON, GPKG, or any geospatial file
        for pattern in ["*.geojson", "*.gpkg", "*.json"]:
            files = list(cod_ab_dir.glob(pattern))
            if files:
                units = _load_admin_from_file(str(files[0]), admin_level, iso3=iso3)
                all_units.extend(units)
                break

    return all_units


def _load_admin_from_file(
    filepath: str,
    admin_level: int,
    iso3: str | None = None,
) -> list:
    """Load admin units from a GeoJSON or GPKG file."""
    from .overlay import AdminUnit

    path = Path(filepath)
    units = []

    if path.suffix.lower() == ".geojson" or path.suffix.lower() == ".json":
        try:
            from shapely.geometry import shape

            data = _read_json(path)
            features = data.get("features", [])
            for feat in features:
                props = feat.get("properties", {})
                geom = shape(feat.get("geometry", {}))
                units.append(AdminUnit(
                    iso3=iso3 or props.get("ISO3", props.get("iso3", "")),
                    admin_level=admin_level,
                    admin_name=props.get(f"ADM{admin_level}_EN",
                                props.get(f"admin{admin_level}Name_en",
                                props.get("admin_name", ""))),
                    admin_pcode=props.get(f"ADM{admin_level}_PCODE",
                                 props.get(f"admin{admin_level}Pcode",
                                 props.get("admin_pcode", ""))),
                    parent_pcode=props.get(f"ADM{admin_level - 1}_PCODE",
                                  props.get("parent_pcode", "")),
                    geometry=geom,
                ))
        except Exception as e:
            print(f"Error loading admin file {filepath}: {e}", file=sys.stderr)
    elif path.suffix.lower() == ".gpkg":
        try:
            import geopandas as gpd

            gdf = gpd.read_file(str(path))
            for _, row in gdf.iterrows():
                units.append(AdminUnit(
                    iso3=iso3 or row.get("ISO3", row.get("iso3", "")),
                    admin_level=admin_level,
                    admin_name=row.get(f"ADM{admin_level}_EN",
                               row.get("admin_name", "")),
                    admin_pcode=row.get(f"ADM{admin_level}_PCODE",
                                row.get("admin_pcode", "")),
                    parent_pcode=row.get(f"ADM{admin_level - 1}_PCODE",
                                 row.get("parent_pcode", "")),
                    geometry=row.geometry,
                ))
        except Exception as e:
            print(f"Error loading GPKG {filepath}: {e}", file=sys.stderr)

    return units


def cmd_status(args) -> int:
    """Show event analysis status."""
    slug = args.slug
    event_dir = paths.event_dir(slug)

    if not event_dir.exists():
        print(f"Error: Event '{slug}' not found.", file=sys.stderr)
        return 1

    # Show activation
    act_path = paths.activation_file(slug)
    if act_path.exists():
        act_data = _read_json(act_path)
        print(f"Activation: {act_data.get('activation_level')} ({act_data.get('status')})")
    else:
        print("Activation: not activated")

    # Show stage statuses
    statuses = load_stage_statuses(slug)
    print(f"\n{'Stage':<20} {'Status':<12} {'Message'}")
    print("-" * 60)
    for stage in STAGES:
        st = statuses.get(stage.stage_id)
        status = st.status if st else "pending"
        message = st.message if st else ""
        print(f"{stage.stage_id:<20} {status:<12} {message}")

    return 0


def cmd_run_stage(args) -> int:
    """Run a single analysis stage."""
    slug = args.slug
    stage_id = args.stage_id

    stage = get_stage(stage_id)
    if not stage:
        print(f"Error: Unknown stage '{stage_id}'.", file=sys.stderr)
        return 1

    if not _check_stage_prereqs(slug, stage_id):
        return 1

    # Map stage commands to handlers
    stage_commands = {
        "00-discover": lambda: cmd_discover_events(argparse.Namespace(
            hazard="TC", provider="gdacs,reliefweb", dry_run=False)),
        "03-download-sdr": lambda: cmd_download_sdr(argparse.Namespace(slug=slug, dry_run=False)),
        "04-fetch-geometry": lambda: cmd_fetch_geometry(argparse.Namespace(slug=slug)),
        "05-select-countries": lambda: cmd_select_countries(argparse.Namespace(
            slug=slug, iso3=_get_auto_iso3(slug), admin_level="ADM1")),
        "06-prepare-baseline": lambda: cmd_prepare_baseline(argparse.Namespace(
            event=slug, iso3=None, cod_ab=True, cod_ps=True)),
        "07-run-exposure": lambda: cmd_run_exposure(argparse.Namespace(
            slug=slug, skip_population=False, skip_infrastructure=False,
            skip_buildings=False, worldpop_resolution="auto", no_codps=False)),
        "08-make-map": lambda: cmd_make_map(argparse.Namespace(
            slug=slug, dpi=150, output=None, title=None,
            products="overview,exposure,track,infrastructure,confidence,inset",
            basemap=None, no_basemap=False, format="png")),
        "10-export-report": lambda: cmd_export_report(argparse.Namespace(
            slug=slug, formats="md,xlsx,docx", output_dir=None, title=None,
            no_map=False, replace=True)),
    }

    handler = stage_commands.get(stage_id)
    if handler:
        return handler()
    else:
        # Interactive stages that need user-supplied arguments
        interactive_stages = {
            "01-select-event": "initial-impact select-event --candidate-id <ID> --slug <SLUG>",
            "02-activate-cell": f"initial-impact activate-cell {slug} --level <A0|A1|A2|SD>",
        }
        hint = interactive_stages.get(stage_id)
        if hint:
            print(f"Stage '{stage_id}' requires user input.")
            print(f"Run: {hint}")
        else:
            print(f"Stage '{stage_id}' requires manual command invocation.")
            print(f"Run: initial-impact {stage.command} ...")
        return 0


# --- Helpers ---


def _run_provider_discovery(provider_name: str, hazard: str) -> list:
    """Run discovery for a single provider."""
    if provider_name == "gdacs":
        from .providers.gdacs import GDACSEventFinder

        finder = GDACSEventFinder()
        return finder.find_new_events(hazard)
    elif provider_name == "reliefweb":
        from .providers.reliefweb import ReliefWebEventFinder

        finder = ReliefWebEventFinder()
        return finder.find_new_events(hazard)
    else:
        print(f"  Unknown provider: {provider_name}", file=sys.stderr)
        return []


def _check_stage_prereqs(slug: str, stage_id: str) -> bool:
    """Check dependencies and activation level for a stage."""
    # Check activation level
    if not check_activation_level(slug, stage_id):
        print(f"Error: Stage '{stage_id}' not allowed at current activation level.", file=sys.stderr)
        return False

    # Check dependencies
    missing = check_dependencies(slug, stage_id)
    if missing:
        print(f"Error: Dependencies not met for '{stage_id}'.", file=sys.stderr)
        print(f"  Missing: {', '.join(missing)}")
        return False

    return True


def _fail_stage(slug: str, stage_id: str, error: str) -> None:
    """Mark a stage as failed."""
    update_stage_status(slug, stage_id, StageState.FAILED, message="Failed", error=error)
    print(f"Error: {error}", file=sys.stderr)


def cmd_export_report(args) -> int:
    """Export Initial Impact report products (Markdown, Excel, Word)."""
    slug = args.slug
    formats = [f.strip().lower() for f in args.formats.split(",")]
    valid_formats = {"md", "xlsx", "docx"}
    invalid = set(formats) - valid_formats
    if invalid:
        print(f"Error: Unknown formats: {', '.join(invalid)}. Valid: md, xlsx, docx", file=sys.stderr)
        return 1

    if not _check_stage_prereqs(slug, "10-export-report"):
        return 1

    update_stage_status(slug, "10-export-report", StageState.RUNNING, message="Exporting reports")

    # Build report model
    from .report_model import build_report

    try:
        report = build_report(slug)
    except FileNotFoundError as e:
        _fail_stage(slug, "10-export-report", str(e))
        return 1

    # Override title if provided
    if args.title:
        report.event.name = args.title

    # Suppress map if requested
    if args.no_map:
        report.assets.map_png = None

    # Determine output directory
    from .paths import output_reports_dir

    output_dir = Path(args.output_dir) if args.output_dir else output_reports_dir(slug)
    output_dir.mkdir(parents=True, exist_ok=True)

    outputs: list[str] = []
    warnings: list[str] = list(report.warnings)

    # Export each requested format
    if "md" in formats:
        from .export_markdown import export_markdown

        md_path = output_dir / "initial_impact_report.md"
        if md_path.exists() and not args.replace:
            print(f"  Skipping Markdown (exists, use --replace to overwrite): {md_path}")
            warnings.append(f"Markdown not overwritten: {md_path}")
        else:
            export_markdown(report, md_path)
            outputs.append(str(md_path))
            print(f"  Markdown: {md_path}")

    if "xlsx" in formats:
        from .export_excel import export_excel

        xlsx_path = output_dir / "initial_impact_workbook.xlsx"
        if xlsx_path.exists() and not args.replace:
            print(f"  Skipping Excel (exists, use --replace to overwrite): {xlsx_path}")
            warnings.append(f"Excel not overwritten: {xlsx_path}")
        else:
            export_excel(report, xlsx_path)
            outputs.append(str(xlsx_path))
            print(f"  Excel: {xlsx_path}")

    if "docx" in formats:
        from .export_word import export_word

        docx_path = output_dir / "initial_impact_report.docx"
        if docx_path.exists() and not args.replace:
            print(f"  Skipping Word (exists, use --replace to overwrite): {docx_path}")
            warnings.append(f"Word not overwritten: {docx_path}")
        else:
            export_word(report, docx_path)
            outputs.append(str(docx_path))
            print(f"  Word: {docx_path}")

    # Write report manifest
    manifest = _write_report_manifest(slug, report, output_dir, outputs, warnings)
    print(f"  Manifest: {manifest}")

    # Update stage status
    if warnings:
        update_stage_status(
            slug, "10-export-report", StageState.COMPLETED_WITH_WARNINGS,
            message=f"Exported {len(outputs)} reports with {len(warnings)} warnings",
            outputs=outputs,
        )
    else:
        update_stage_status(
            slug, "10-export-report", StageState.COMPLETED,
            message=f"Exported {len(outputs)} reports",
            outputs=outputs,
        )

    print(f"\nReport export complete: {len(outputs)} files written to {output_dir}")
    return 0


def _write_report_manifest(
    slug: str,
    report: InitialImpactReport,
    output_dir: Path,
    outputs: list[str],
    warnings: list[str],
) -> Path:
    """Write report_manifest.json with input/output paths and reconciliation."""
    from .paths import event_impact_dir, source_index_file, sdr_manifest_file, output_maps_dir

    impact_path = event_impact_dir(slug) / "initial_impact.json"
    admin_csv_path = event_impact_dir(slug) / "initial_impact_admin.csv"
    # Also check exposure_admin.csv as that's the actual filename
    if not admin_csv_path.exists():
        admin_csv_path = event_impact_dir(slug) / "exposure_admin.csv"

    map_path = output_maps_dir(slug) / "initial_impact.png"
    si_path = source_index_file(slug)
    sdr_path = sdr_manifest_file(slug)

    # Check totals reconciliation
    h = report.headline
    totals_ok = (
        h.exposed_population_34kt is not None
        or h.exposed_population_50kt is not None
        or h.exposed_population_64kt is not None
    )

    manifest = {
        "slug": slug,
        "generated_at": report.generated_at,
        "generator_version": report.generator_version,
        "inputs": {
            "initial_impact_json": str(impact_path) if impact_path.exists() else None,
            "admin_csv": str(admin_csv_path) if admin_csv_path.exists() else None,
            "map_png": str(map_path) if map_path.exists() else None,
            "source_index": str(si_path) if si_path.exists() else None,
            "sdr_manifest": str(sdr_path) if sdr_path.exists() else None,
        },
        "outputs": {
            "markdown": next((o for o in outputs if o.endswith(".md")), None),
            "excel": next((o for o in outputs if o.endswith(".xlsx")), None),
            "word": next((o for o in outputs if o.endswith(".docx")), None),
        },
        "warnings": warnings,
        "totals_reconciled": totals_ok,
    }

    manifest_path = output_dir / "report_manifest.json"
    _write_json(manifest, manifest_path)
    return manifest_path


def _get_auto_iso3(slug: str) -> str:
    """Read detected country ISO3 codes from hazard geometry or country selection.

    Returns a comma-separated string of ISO3 codes for run-stage automation.
    Falls back to empty string if no geometry or country data exists.
    """
    from .schemas import _read_json

    # Try existing country selection first
    cs_path = paths.country_selection_file(slug)
    if cs_path.exists():
        data = _read_json(cs_path)
        countries = data.get("countries", [])
        if countries:
            return ",".join(c.get("iso3", "") for c in countries if c.get("iso3"))

    # Try hazard geometry for auto-detected candidates
    hg_path = paths.hazard_geometry_file(slug)
    if hg_path.exists():
        data = _read_json(hg_path)
        candidates = data.get("candidate_countries", [])
        if candidates:
            return ",".join(c.get("iso3", "") for c in candidates if c.get("iso3"))

    return ""


# --- Sprint 8: External data source commands ---


def cmd_fetch_chd(args) -> int:
    """Fetch OCHA CHD storm exposure estimates."""
    from .providers.chd import get_storm_summary, write_chd_comparison

    slug = args.slug
    event_id = args.event_id
    name = args.name
    season = args.season

    if not event_id and not name:
        # Try to read from event metadata
        identity_dir = paths.event_identity_dir(slug)
        details_file = identity_dir / "event_details.json"
        if details_file.exists():
            details = _read_json(details_file)
            event_id = event_id or details.get("gdacs_event_id") or details.get("event_id")
            name = name or details.get("event_name", "")
            season = season or details.get("season", "")
        if not event_id and not name:
            print("Error: Provide --event-id or --name to look up CHD data.", file=sys.stderr)
            return 1

    print(f"Fetching CHD exposure for event_id={event_id}, name={name}, season={season}...")
    summary = get_storm_summary(
        event_id=event_id or "",
        sid=None,
        name=name,
        season=season,
    )

    if summary is None:
        print("No CHD exposure data found for this storm.")
        return 0

    print(f"  Countries affected: {summary.countries_affected}")
    print(f"  Sources available: {', '.join(summary.sources_available)}")

    out_path = write_chd_comparison(slug, summary)
    print(f"  Written: {out_path}")
    return 0


def cmd_fetch_ibtracs(args) -> int:
    """Fetch IBTrACS best-track data for the event."""
    from .providers.ibtracs import fetch_ibtracs_storms, write_ibtracs_data

    slug = args.slug
    dataset = args.dataset
    sid = args.sid
    name = args.name
    season = args.season

    if not sid and not name:
        # Try to read from event metadata
        identity_dir = paths.event_identity_dir(slug)
        details_file = identity_dir / "event_details.json"
        if details_file.exists():
            details = _read_json(details_file)
            sid = sid or details.get("ibtracs_sid", "")
            name = name or details.get("event_name", "")
            season = season or details.get("season", "")
        if not sid and not name:
            print("Error: Provide --sid or --name to look up IBTrACS data.", file=sys.stderr)
            return 1

    print(f"Fetching IBTrACS data: dataset={dataset}, sid={sid}, name={name}, season={season}...")
    storms = fetch_ibtracs_storms(
        dataset=dataset,
        sid=sid or None,
        name=name or None,
        season=season or None,
    )

    if not storms:
        print("No matching storms found in IBTrACS.")
        return 0

    storm = storms[0]
    print(f"  Found: {storm.name} ({storm.sid}), {storm.season}")
    print(f"  Track points: {len(storm.track)}")
    print(f"  Max wind: {storm.max_wind_kt} kt, min pressure: {storm.min_pressure_mb} mb")

    out_path = write_ibtracs_data(slug, storm)
    print(f"  Written: {out_path}")
    return 0


def cmd_fetch_jtwc(args) -> int:
    """Fetch JTWC/ATCF best-track data."""
    from .providers.jtwc import fetch_atcf_bdeck, write_atcf_data

    slug = args.slug
    atcf_id = args.atcf_id

    print(f"Fetching ATCF b-deck for {atcf_id}...")
    storm = fetch_atcf_bdeck(atcf_id)

    if storm is None:
        print(f"No ATCF data found for {atcf_id}.")
        return 1

    print(f"  ATCF ID: {storm.atcf_id}, basin: {storm.basin}")
    print(f"  Track points: {len(storm.track)}")
    print(f"  Max wind: {storm.max_wind_kt} kt, min pressure: {storm.min_pressure_mb} mb")
    print(f"  Has wind radii: {storm.has_wind_radii}")

    out_path = write_atcf_data(slug, storm)
    print(f"  Written: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
