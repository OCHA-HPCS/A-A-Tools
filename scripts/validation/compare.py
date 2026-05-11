"""Comparison and validation framework.

Runs the full validation pipeline:
1. Collect historical TC events from GDACS
2. For each event:
   a. Parse GDACS wind radii geometry
   b. Compute A&A Cell exposure (WorldPop 100m)
   c. Parse GDACS impact estimate
   d. Fetch precipitation data
   e. Compare A&A Cell vs GDACS estimates
3. Write per-event and aggregate comparison JSON

Output:
    data/validation/comparison_report.json — aggregate results
    data/validation/{event_id}/comparison.json — per-event comparison
"""

from __future__ import annotations

import json
import logging
import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .exposure import EventExposure, compute_exposure, write_exposure_json
from .gdacs_impact import GDACSImpact, parse_gdacs_impact
from .precipitation import PrecipitationSummary, estimate_precipitation

logger = logging.getLogger(__name__)


@dataclass
class EventComparison:
    """Side-by-side comparison for a single event."""
    event_id: int | str
    event_name: str = ""
    iso3_list: list[str] = field(default_factory=list)
    alert_level: str = ""

    # A&A Cell estimate
    aa_total_population: int = 0
    aa_pop_by_band: dict[str, int] = field(default_factory=dict)
    aa_pop_by_country: dict[str, dict] = field(default_factory=dict)
    aa_pop_by_admin1: list[dict] = field(default_factory=list)
    aa_source: str = "worldpop_100m_constrained"

    # GDACS estimate
    gdacs_total_population: int = 0
    gdacs_pop_by_buffer: dict[str, int] = field(default_factory=dict)
    gdacs_source: str = "gdacs_impact_export"

    # Comparison metrics
    absolute_difference: int = 0
    relative_difference_pct: float = 0.0
    ratio_aa_to_gdacs: float = 0.0

    # Precipitation context
    total_precip_mm: float = 0.0
    max_daily_precip_mm: float = 0.0
    precip_source: str = ""

    # Metadata
    warnings: list[str] = field(default_factory=list)
    compared_at: str = ""


@dataclass
class ValidationReport:
    """Aggregate validation report across all events."""
    from_date: str = ""
    to_date: str = ""
    total_events: int = 0
    events_with_geometry: int = 0
    events_with_both_estimates: int = 0

    # Aggregate statistics
    mean_ratio: float = 0.0
    median_ratio: float = 0.0
    std_ratio: float = 0.0
    mean_absolute_diff: int = 0
    mean_relative_diff_pct: float = 0.0

    # Per-event comparisons
    comparisons: list[dict] = field(default_factory=list)

    # Calibration
    calibration_factor: float = 1.0
    calibration_note: str = ""

    generated_at: str = ""
    warnings: list[str] = field(default_factory=list)


def run_validation(
    events_index: Path,
    validation_dir: Path,
    worldpop_cache: Path,
    raster_loader=None,
    precip_getter=None,
    skip_precipitation: bool = False,
) -> ValidationReport:
    """Run full validation pipeline on collected GDACS events.

    Args:
        events_index: Path to gdacs_events.json from collector.
        validation_dir: Base validation data directory.
        worldpop_cache: WorldPop raster cache directory.
        raster_loader: Optional raster loader for testing.
        precip_getter: Optional HTTP getter for precipitation.
        skip_precipitation: Skip precipitation fetch.

    Returns:
        ValidationReport with per-event comparisons.
    """
    with open(events_index, "r", encoding="utf-8") as f:
        index = json.load(f)

    events = index.get("events", [])
    from_date = index.get("from_date", "")
    to_date = index.get("to_date", "")

    comparisons: list[EventComparison] = []
    warnings: list[str] = []

    for evt in events:
        event_id = evt.get("event_id")
        if not event_id or evt.get("status") == "error":
            continue

        event_dir = validation_dir / str(event_id)
        if not event_dir.exists():
            warnings.append(f"Event dir missing for {event_id}")
            continue

        try:
            comp = _compare_single_event(
                evt, event_dir, worldpop_cache,
                raster_loader=raster_loader,
                precip_getter=precip_getter,
                skip_precipitation=skip_precipitation,
            )
            comparisons.append(comp)

            # Write per-event comparison
            _write_json(asdict(comp), event_dir / "comparison.json")

        except Exception as e:
            logger.error("Comparison failed for event %s: %s", event_id, e)
            warnings.append(f"Event {event_id} comparison failed: {e}")

    # Compute aggregate statistics
    report = _build_aggregate_report(comparisons, from_date, to_date, warnings)

    # Write aggregate report
    _write_json(asdict(report), validation_dir / "comparison_report.json")
    logger.info(
        "Validation complete: %d events, %d with both estimates",
        report.total_events, report.events_with_both_estimates,
    )

    return report


def _compare_single_event(
    evt: dict,
    event_dir: Path,
    worldpop_cache: Path,
    raster_loader=None,
    precip_getter=None,
    skip_precipitation: bool = False,
) -> EventComparison:
    """Compare A&A Cell vs GDACS for a single event."""
    event_id = evt["event_id"]
    iso3_list = _parse_iso3_list(evt, event_dir)
    warnings: list[str] = []

    # 1. Compute A&A Cell exposure
    geom_path = event_dir / "geometry.geojson"
    wind_radii_path = event_dir / "wind_radii.geojson"
    aa_exposure = EventExposure(event_id=event_id, event_name=evt.get("event_name", ""))

    if geom_path.exists() or wind_radii_path.exists():
        aa_exposure = compute_exposure(
            geom_path, worldpop_cache,
            iso3_list=iso3_list,
            raster_loader=raster_loader,
            wind_radii_path=wind_radii_path if wind_radii_path.exists() else None,
            boundary_cache=worldpop_cache.parent / "boundary_cache",
        )
        aa_exposure.event_id = event_id
        aa_exposure.event_name = evt.get("event_name", "")
        write_exposure_json(aa_exposure, event_dir / "aa_cell_exposure.json")
    else:
        warnings.append("No geometry.geojson found")

    # 2. Parse GDACS impact
    gdacs_impact = parse_gdacs_impact(event_dir, event_id)

    # 3. Fetch precipitation (optional)
    precip = PrecipitationSummary()
    if not skip_precipitation:
        bbox = _event_bbox(evt)
        if bbox and evt.get("from_date") and evt.get("to_date"):
            # Trim datetime strings to date only
            from_d = evt["from_date"][:10]
            to_d = evt["to_date"][:10]
            precip = estimate_precipitation(
                bbox, from_d, to_d, event_dir,
                http_getter=precip_getter,
            )

    # 4. Build comparison
    aa_total = aa_exposure.total_population
    gdacs_total = gdacs_impact.population_affected

    abs_diff = aa_total - gdacs_total
    rel_diff = 0.0
    ratio = 0.0
    if gdacs_total > 0:
        rel_diff = (abs_diff / gdacs_total) * 100
        ratio = aa_total / gdacs_total
    elif aa_total > 0:
        ratio = float("inf")
        warnings.append("GDACS population is 0, cannot compute ratio")

    return EventComparison(
        event_id=event_id,
        event_name=evt.get("event_name", ""),
        iso3_list=iso3_list,
        alert_level=evt.get("alert_level", ""),
        aa_total_population=aa_total,
        aa_pop_by_band=aa_exposure.population_by_band,
        aa_pop_by_country=aa_exposure.population_by_country,
        aa_pop_by_admin1=aa_exposure.population_by_admin1,
        gdacs_total_population=gdacs_total,
        gdacs_pop_by_buffer=gdacs_impact.population_by_buffer,
        absolute_difference=abs_diff,
        relative_difference_pct=round(rel_diff, 1),
        ratio_aa_to_gdacs=round(ratio, 3) if ratio != float("inf") else 0.0,
        total_precip_mm=precip.total_mm,
        max_daily_precip_mm=precip.max_daily_mm,
        precip_source=precip.source,
        warnings=warnings + aa_exposure.warnings + gdacs_impact.warnings,
        compared_at=datetime.now(timezone.utc).isoformat(),
    )


def _build_aggregate_report(
    comparisons: list[EventComparison],
    from_date: str,
    to_date: str,
    warnings: list[str],
) -> ValidationReport:
    """Build aggregate statistics from event comparisons."""
    total = len(comparisons)
    with_geom = sum(1 for c in comparisons if c.aa_total_population > 0 or c.aa_pop_by_band)
    with_both = sum(
        1 for c in comparisons
        if c.aa_total_population > 0 and c.gdacs_total_population > 0
    )

    # Collect ratios for events with both estimates
    ratios = [
        c.ratio_aa_to_gdacs for c in comparisons
        if c.ratio_aa_to_gdacs > 0 and c.gdacs_total_population > 0
    ]
    abs_diffs = [
        abs(c.absolute_difference) for c in comparisons
        if c.aa_total_population > 0 and c.gdacs_total_population > 0
    ]
    rel_diffs = [
        abs(c.relative_difference_pct) for c in comparisons
        if c.gdacs_total_population > 0
    ]

    mean_ratio = _mean(ratios) if ratios else 0.0
    median_ratio = _median(ratios) if ratios else 0.0
    std_ratio = _std(ratios) if ratios else 0.0
    mean_abs = int(_mean(abs_diffs)) if abs_diffs else 0
    mean_rel = _mean(rel_diffs) if rel_diffs else 0.0

    # Calibration factor: geometric mean of ratios
    # If A&A consistently overestimates by 1.5x, calibration = 1/1.5 ≈ 0.67
    calibration = 1.0
    calibration_note = "Insufficient data for calibration"
    if len(ratios) >= 3:
        log_ratios = [math.log(r) for r in ratios if r > 0]
        if log_ratios:
            geo_mean = math.exp(sum(log_ratios) / len(log_ratios))
            calibration = round(1.0 / geo_mean, 3) if geo_mean > 0 else 1.0
            calibration_note = (
                f"Based on {len(ratios)} events. "
                f"A&A/GDACS geometric mean ratio = {round(geo_mean, 3)}. "
                f"Apply calibration_factor to A&A estimates for GDACS-comparable values."
            )

    return ValidationReport(
        from_date=from_date,
        to_date=to_date,
        total_events=total,
        events_with_geometry=with_geom,
        events_with_both_estimates=with_both,
        mean_ratio=round(mean_ratio, 3),
        median_ratio=round(median_ratio, 3),
        std_ratio=round(std_ratio, 3),
        mean_absolute_diff=mean_abs,
        mean_relative_diff_pct=round(mean_rel, 1),
        comparisons=[asdict(c) for c in comparisons],
        calibration_factor=calibration,
        calibration_note=calibration_note,
        generated_at=datetime.now(timezone.utc).isoformat(),
        warnings=warnings,
    )


def _parse_iso3_list(evt: dict, event_dir: Path | None = None) -> list[str]:
    """Extract ISO3 codes from event data and GDACS geometry.

    Checks multiple sources: event index iso3, geometry centroid affectedcountries,
    event.json properties, and wind radii bbox overlap with known country locations.
    """
    codes: set[str] = set()

    # From event index
    iso3 = evt.get("iso3", "")
    if isinstance(iso3, list):
        codes.update(c.strip() for c in iso3 if c.strip())
    elif isinstance(iso3, str) and iso3:
        codes.update(c.strip() for c in iso3.split(",") if c.strip())

    # From GDACS geometry centroid (has affectedcountries with all ISO3 codes)
    if event_dir:
        for fname in ["geometry.geojson", "event.json"]:
            fpath = event_dir / fname
            if not fpath.exists():
                continue
            try:
                data = json.load(open(fpath, encoding="utf-8"))
                _extract_iso3_from_data(data, codes)
            except Exception:
                pass

        # Detect additional countries from wind radii geometry bbox overlap
        _detect_countries_from_geometry(event_dir, codes)

    return sorted(codes) if codes else []


# Approximate bbox (W, S, E, N) for Pacific/Asian countries the pipeline handles.
# Used to detect countries whose territory overlaps wind radii but are missing
# from GDACS metadata (e.g. FSM for SINLAKU).
_COUNTRY_BBOX: dict[str, tuple[float, float, float, float]] = {
    "FSM": (137.2, 1.0, 163.1, 10.1),    # Federated States of Micronesia
    "MHL": (160.8, 4.5, 172.4, 14.8),     # Marshall Islands
    "PLW": (131.1, 2.8, 134.7, 8.1),      # Palau
    "GUM": (144.6, 13.2, 145.0, 13.7),    # Guam
    "MNP": (144.9, 14.1, 146.1, 20.6),    # Northern Mariana Islands
    "PHL": (116.9, 4.6, 126.6, 21.1),     # Philippines
    "JPN": (122.9, 24.0, 153.9, 45.5),    # Japan
    "TWN": (119.5, 21.9, 122.0, 25.3),    # Taiwan
    "CHN": (73.5, 18.2, 135.1, 53.6),     # China
    "VNM": (102.1, 8.4, 109.5, 23.4),     # Vietnam
    "KOR": (124.6, 33.1, 131.9, 38.6),    # South Korea
}


def _detect_countries_from_geometry(event_dir: Path, codes: set[str]) -> None:
    """Detect countries whose bbox overlaps the wind radii bbox."""
    from shapely.geometry import box as shapely_box, shape

    wind_path = event_dir / "wind_radii.geojson"
    geom_path = event_dir / "geometry.geojson"
    src = wind_path if wind_path.exists() else (geom_path if geom_path.exists() else None)
    if src is None:
        return

    try:
        with open(src, encoding="utf-8") as f:
            data = json.load(f)
        features = data.get("features", [])
        if not features:
            return

        # Build union bbox of all wind polygons
        from shapely.ops import unary_union
        geoms = []
        for feat in features:
            gd = feat.get("geometry")
            if gd:
                try:
                    geoms.append(shape(gd))
                except Exception:
                    pass
        if not geoms:
            return
        union_bbox = shapely_box(*unary_union(geoms).bounds)

        for iso3, (w, s, e, n) in _COUNTRY_BBOX.items():
            if iso3 in codes:
                continue
            country_box = shapely_box(w, s, e, n)
            if union_bbox.intersects(country_box):
                codes.add(iso3)
                logger.info("Detected %s from wind radii geometry overlap", iso3)
    except Exception as e:
        logger.debug("Country detection from geometry failed: %s", e)


def _extract_iso3_from_data(data: dict, codes: set[str]) -> None:
    """Extract ISO3 codes from GDACS data structures."""
    # Check top-level properties
    props = data.get("properties", data)
    affected = props.get("affectedcountries", [])
    for country in affected:
        iso3 = country.get("iso3", "")
        if iso3:
            codes.add(iso3)

    # Check features (FeatureCollection)
    for feat in data.get("features", []):
        fprops = feat.get("properties", {})
        for country in fprops.get("affectedcountries", []):
            iso3 = country.get("iso3", "")
            if iso3:
                codes.add(iso3)


def _event_bbox(evt: dict) -> list[float] | None:
    """Build bounding box from event coordinates (rough ±5° box)."""
    lat = evt.get("latitude")
    lon = evt.get("longitude")
    if lat is None or lon is None:
        return None
    return [lon - 5.0, lat - 5.0, lon + 5.0, lat + 5.0]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    n = len(s)
    if n % 2 == 0:
        return (s[n // 2 - 1] + s[n // 2]) / 2
    return s[n // 2]


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def _write_json(data: Any, path: Path) -> None:
    """Write JSON to file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
