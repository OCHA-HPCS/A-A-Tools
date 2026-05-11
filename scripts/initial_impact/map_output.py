"""Map output generator for initial impact estimates.

Generates a static PNG map showing:
  - Admin units symbolized by max wind band or population exposure
  - TC track and wind radii bands
  - Country outlines
  - Legend, title, and source date

Uses matplotlib with shapely for geometry rendering. No external
tile services required — produces a clean vector map.

Roadmap ID: II-09.03
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from .paths import event_impact_dir, output_maps_dir, hazard_geometry_file
from .schemas import _read_json

logger = logging.getLogger(__name__)

# Band colors (semi-transparent fills with darker borders)
BAND_COLORS = {
    "wind_64kt": {"fill": "#d73027", "edge": "#a50026", "alpha": 0.35, "label": "≥64 kt (Hurricane)"},
    "wind_50kt": {"fill": "#fc8d59", "edge": "#d73027", "alpha": 0.30, "label": "≥50 kt (Storm)"},
    "wind_34kt": {"fill": "#fee08b", "edge": "#fc8d59", "alpha": 0.25, "label": "≥34 kt (Gale)"},
}

# Admin unit fill by max_band
ADMIN_BAND_FILL = {
    "wind_64kt": "#d73027",
    "wind_50kt": "#fc8d59",
    "wind_34kt": "#fee090",
}

TRACK_COLOR = "#333333"
TRACK_WIDTH = 1.5
ADMIN_EDGE_COLOR = "#555555"
ADMIN_EDGE_WIDTH = 0.5


def generate_impact_map(
    slug: str,
    impact_data: dict | None = None,
    hazard_data: dict | None = None,
    output_path: Path | None = None,
    title: str | None = None,
    dpi: int = 150,
) -> Path | None:
    """Generate initial impact PNG map.

    Args:
        slug: Event slug.
        impact_data: Loaded initial_impact.json (loaded from file if None).
        hazard_data: Loaded hazard_geometry.json (loaded from file if None).
        output_path: Override output path. Default: output/{slug}/maps/initial_impact.png.
        title: Override map title.
        dpi: Output DPI.

    Returns:
        Path to generated PNG, or None on failure.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")  # Non-interactive backend
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        from matplotlib.collections import PatchCollection
        from shapely.geometry import shape, mapping
    except ImportError as e:
        logger.error("matplotlib not available: %s", e)
        return None

    # Load data if not provided
    if impact_data is None:
        impact_path = event_impact_dir(slug) / "initial_impact.json"
        if not impact_path.exists():
            logger.error("initial_impact.json not found for %s", slug)
            return None
        impact_data = _read_json(impact_path)

    if hazard_data is None:
        geom_path = hazard_geometry_file(slug)
        if geom_path.exists():
            hazard_data = _read_json(geom_path)

    # Set up figure
    fig, ax = plt.subplots(1, 1, figsize=(12, 9))

    # Collect bounds for auto-zoom
    all_bounds: list[tuple[float, float, float, float]] = []

    # 1. Draw wind radii bands (back to front: 34kt, 50kt, 64kt)
    if hazard_data:
        wind_radii = hazard_data.get("wind_radii", [])
        # Draw in reverse priority (largest first = background)
        for band_id in reversed(["wind_64kt", "wind_50kt", "wind_34kt"]):
            for wr in wind_radii:
                if wr.get("band_id") != band_id:
                    continue
                style = BAND_COLORS.get(band_id, BAND_COLORS["wind_34kt"])
                try:
                    geom = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
                    if geom.is_empty:
                        continue
                    _plot_geometry(ax, geom, facecolor=style["fill"],
                                  edgecolor=style["edge"], alpha=style["alpha"],
                                  linewidth=0.8)
                    all_bounds.append(geom.bounds)
                except Exception as e:
                    logger.debug("Skip wind radii %s: %s", band_id, e)

        # 2. Draw TC track
        track = hazard_data.get("track", {})
        track_points = track.get("points", [])
        if track_points:
            lons = [p.get("longitude", p.get("lon", 0)) for p in track_points]
            lats = [p.get("latitude", p.get("lat", 0)) for p in track_points]
            if lons and lats:
                ax.plot(lons, lats, color=TRACK_COLOR, linewidth=TRACK_WIDTH,
                        linestyle="-", zorder=5, label="TC Track")
                ax.scatter(lons, lats, c=TRACK_COLOR, s=8, zorder=6)
                all_bounds.append((min(lons), min(lats), max(lons), max(lats)))

    # 3. Draw admin units from exposure GeoJSON
    exposure_geojson_path = event_impact_dir(slug) / "exposure_admin.geojson"
    if exposure_geojson_path.exists():
        try:
            exposure_geojson = _read_json(exposure_geojson_path)
            for feature in exposure_geojson.get("features", []):
                props = feature.get("properties", {})
                max_band = props.get("max_band", "wind_34kt")
                fill = ADMIN_BAND_FILL.get(max_band, "#cccccc")
                try:
                    geom = shape(feature["geometry"])
                    if geom.is_empty:
                        continue
                    _plot_geometry(ax, geom, facecolor=fill, edgecolor=ADMIN_EDGE_COLOR,
                                  alpha=0.6, linewidth=ADMIN_EDGE_WIDTH, zorder=3)
                    all_bounds.append(geom.bounds)
                except Exception:
                    pass
        except Exception as e:
            logger.warning("Could not load exposure GeoJSON: %s", e)

    # If no admin exposure, try plotting from impact_data admin_impacts
    elif impact_data and impact_data.get("admin_impacts"):
        # No geometry available, just skip admin rendering
        logger.info("No exposure GeoJSON — map will show wind radii only")

    # 4. Auto-zoom to data extent
    if all_bounds:
        min_x = min(b[0] for b in all_bounds)
        min_y = min(b[1] for b in all_bounds)
        max_x = max(b[2] for b in all_bounds)
        max_y = max(b[3] for b in all_bounds)
        pad_x = max((max_x - min_x) * 0.1, 0.5)
        pad_y = max((max_y - min_y) * 0.1, 0.5)
        ax.set_xlim(min_x - pad_x, max_x + pad_x)
        ax.set_ylim(min_y - pad_y, max_y + pad_y)

    # 5. Title and labels
    event_name = slug.replace("-", " ").title()
    if impact_data and impact_data.get("event"):
        event_name = impact_data["event"].get("event_name", event_name)
    map_title = title or f"Initial Impact Assessment: {event_name}"

    summary = impact_data.get("summary", {}) if impact_data else {}
    pop_total = summary.get("total_population_exposed", 0)
    admin_count = summary.get("total_admin_units_affected", 0)
    generated = impact_data.get("generated_at", "") if impact_data else ""
    confidence = ""
    if impact_data and impact_data.get("confidence"):
        confidence = impact_data["confidence"].get("overall_confidence", "")

    subtitle_parts = []
    if pop_total:
        subtitle_parts.append(f"Population exposed: {pop_total:,}")
    if admin_count:
        subtitle_parts.append(f"Admin units: {admin_count}")
    if confidence:
        subtitle_parts.append(f"Confidence: {confidence}")
    subtitle = " | ".join(subtitle_parts)

    ax.set_title(map_title, fontsize=14, fontweight="bold", pad=12)
    if subtitle:
        ax.text(0.5, 1.01, subtitle, transform=ax.transAxes,
                fontsize=9, ha="center", va="bottom", color="#555555")

    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2, linewidth=0.5)

    # 6. Legend
    legend_handles = []
    for band_id in ["wind_64kt", "wind_50kt", "wind_34kt"]:
        style = BAND_COLORS[band_id]
        patch = mpatches.Patch(facecolor=style["fill"], edgecolor=style["edge"],
                               alpha=0.6, label=style["label"])
        legend_handles.append(patch)

    import matplotlib.lines as mlines
    track_line = mlines.Line2D([], [], color=TRACK_COLOR, linewidth=TRACK_WIDTH,
                               label="TC Track")
    legend_handles.append(track_line)

    ax.legend(handles=legend_handles, loc="lower left", fontsize=8,
              framealpha=0.9, edgecolor="#cccccc")

    # 7. Footer
    footer = f"A&A Cell Initial Impact | {generated[:10] if generated else 'N/A'} | PROVISIONAL"
    fig.text(0.5, 0.02, footer, ha="center", fontsize=7, color="#999999")

    # 8. Save
    out = output_path or (output_maps_dir(slug) / "initial_impact.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out), dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    logger.info("Wrote map: %s", out)
    return out


def _plot_geometry(ax, geom, **kwargs):
    """Plot a shapely geometry on a matplotlib axes."""
    from shapely.geometry import Polygon, MultiPolygon
    import matplotlib.patches as mpatches
    from matplotlib.collections import PatchCollection

    zorder = kwargs.pop("zorder", 2)

    if isinstance(geom, Polygon):
        _plot_polygon(ax, geom, zorder=zorder, **kwargs)
    elif isinstance(geom, MultiPolygon):
        for poly in geom.geoms:
            _plot_polygon(ax, poly, zorder=zorder, **kwargs)
    else:
        # Point, LineString, etc. — skip for polygon rendering
        pass


def _plot_polygon(ax, polygon, **kwargs):
    """Plot a single shapely Polygon as a matplotlib patch."""
    import matplotlib.patches as mpatches
    from matplotlib.path import Path as MplPath
    import numpy as np

    zorder = kwargs.pop("zorder", 2)

    ext = np.array(polygon.exterior.coords)
    codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(ext) - 2) + [MplPath.CLOSEPOLY]

    vertices = list(ext)
    path_codes = list(codes)

    # Add holes
    for interior in polygon.interiors:
        hole = np.array(interior.coords)
        hole_codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(hole) - 2) + [MplPath.CLOSEPOLY]
        vertices.extend(hole)
        path_codes.extend(hole_codes)

    path = MplPath(vertices, path_codes)
    patch = mpatches.PathPatch(path, **kwargs)
    patch.set_zorder(zorder)
    ax.add_patch(patch)
