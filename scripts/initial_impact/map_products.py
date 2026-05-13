"""Map product generators for Initial Impact module.

Each function generates a single map product (overview, exposure
choropleth, Saffir-Simpson track, infrastructure overlay, confidence
heatmap, inset locator).  All products share styling from map_config
and reuse the mapping/ infrastructure for basemaps, labels, legends,
and attribution.

Architecture pattern learned from:
  - generate_sinlaku_track_map.py  (pairwise SSHS track segments, 00Z
    emphasis, peak star, wind-radius circles, white-halo labels)
  - generate_maila_track_map.py    (per-point r34 wind circles, affected-
    province highlighting, province labels at centroid)
  - generate_maila_analysis_maps.py (severity choropleth, ward-level
    severity, population scatter)
  - mapping_slb/boundaries.py      (boundary loaders + severity merge)
  - mapping/basemap.py             (contextily tiles, scalebar, north arrow,
    inset map — all with graceful degradation)
  - mapping/labels.py              (adjustText collision-avoidant labels)
  - mapping/legend.py              (SSHS + severity patch legends)
  - mapping/attribution.py         (MapAction-style footer)

Roadmap IDs: II-12.02 through II-12.07
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.lines as mlines
from matplotlib.lines import Line2D

logger = logging.getLogger(__name__)

# Lazy-import heavy optional deps at call sites
_HAS_GEOPANDAS = True
try:
    import geopandas as gpd
except ImportError:
    _HAS_GEOPANDAS = False

_HAS_NUMPY = True
try:
    import numpy as np
except ImportError:
    _HAS_NUMPY = False


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _safe_import_shapely():
    from shapely.geometry import shape, Point, Polygon, MultiPolygon
    return shape, Point, Polygon, MultiPolygon


def _read_json(path: Path) -> dict:
    """Read a JSON file, returning empty dict on failure."""
    import json
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Cannot read %s: %s", path, e)
        return {}


def _setup_figure(profile):
    """Create a figure+axes pair from a MapProfile, with ocean background."""
    fig, ax = plt.subplots(1, 1, figsize=profile.figsize)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")
    return fig, ax


def _apply_basemap(ax, profile):
    """Add contextily basemap tile layer with graceful degradation."""
    try:
        from scripts.mapping.basemap import add_basemap
        add_basemap(ax, source=profile.basemap, alpha=profile.basemap_alpha)
    except Exception as e:
        logger.debug("Basemap degraded to solid fill: %s", e)
        ax.set_facecolor("#D6EAF8")


def _apply_scalebar(ax, profile):
    """Add scale bar if profile requests it."""
    if not profile.include_scale_bar:
        return
    try:
        from scripts.mapping.basemap import add_scalebar
        add_scalebar(ax)
    except Exception as e:
        logger.debug("Scale bar unavailable: %s", e)


def _apply_north_arrow(ax, profile):
    """Add north arrow if profile requests it."""
    if not profile.include_north_arrow:
        return
    try:
        from scripts.mapping.basemap import add_north_arrow
        add_north_arrow(ax)
    except Exception as e:
        logger.debug("North arrow unavailable: %s", e)


def _apply_attribution(fig, profile, sources: str | None = None,
                        map_id: str | None = None):
    """Add MapAction-style footer attribution."""
    if not profile.include_attribution:
        return
    try:
        from scripts.mapping.attribution import add_footer
        add_footer(fig, sources=sources, map_id=map_id)
    except Exception:
        fig.text(0.5, 0.005,
                 "A&A Cell Initial Impact | PROVISIONAL | "
                 "Boundaries: OCHA COD-AB. CRS: WGS84.",
                 ha="center", fontsize=6, color="#666666")


def _apply_standard_extras(fig, ax, profile, *, sources: str | None = None,
                            map_id: str | None = None):
    """Apply basemap, scalebar, north arrow, attribution in standard order."""
    _apply_basemap(ax, profile)
    _apply_scalebar(ax, profile)
    _apply_north_arrow(ax, profile)
    _apply_attribution(fig, profile, sources=sources, map_id=map_id)


def _save_map(fig, output_path: Path, dpi: int = 300) -> Path:
    """Save figure to PNG and close."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(output_path), dpi=dpi, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    logger.info("Wrote map: %s", output_path)
    return output_path


def _collect_bounds(all_bounds: list) -> tuple | None:
    """Compute padded extent from a list of (minx, miny, maxx, maxy) tuples."""
    if not all_bounds:
        return None
    min_x = min(b[0] for b in all_bounds)
    min_y = min(b[1] for b in all_bounds)
    max_x = max(b[2] for b in all_bounds)
    max_y = max(b[3] for b in all_bounds)
    pad_x = max((max_x - min_x) * 0.1, 0.5)
    pad_y = max((max_y - min_y) * 0.1, 0.5)
    return (min_x - pad_x, min_y - pad_y, max_x + pad_x, max_y + pad_y)


def _set_extent(ax, bounds):
    """Apply bounds tuple (minx, miny, maxx, maxy) to axes."""
    if bounds:
        ax.set_xlim(bounds[0], bounds[2])
        ax.set_ylim(bounds[1], bounds[3])


def _plot_polygon(ax, polygon, **kwargs):
    """Plot a single shapely Polygon as a matplotlib PathPatch."""
    from matplotlib.path import Path as MplPath

    zorder = kwargs.pop("zorder", 2)
    # Strip Z coordinate if present (3D → 2D)
    ext = [(c[0], c[1]) for c in polygon.exterior.coords]
    codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(ext) - 2) + [MplPath.CLOSEPOLY]
    vertices = list(ext)
    path_codes = list(codes)

    for interior in polygon.interiors:
        hole = [(c[0], c[1]) for c in interior.coords]
        hole_codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(hole) - 2) + [MplPath.CLOSEPOLY]
        vertices.extend(hole)
        path_codes.extend(hole_codes)

    path = MplPath(vertices, path_codes)
    patch = mpatches.PathPatch(path, **kwargs)
    patch.set_zorder(zorder)
    ax.add_patch(patch)


def _plot_geometry(ax, geom, **kwargs):
    """Plot a shapely geometry (Polygon or MultiPolygon) on axes."""
    _, _, Polygon, MultiPolygon = _safe_import_shapely()
    zorder = kwargs.pop("zorder", 2)
    if isinstance(geom, Polygon):
        _plot_polygon(ax, geom, zorder=zorder, **kwargs)
    elif isinstance(geom, MultiPolygon):
        for poly in geom.geoms:
            _plot_polygon(ax, poly, zorder=zorder, **kwargs)


def _load_exposure_geojson(slug: str):
    """Load exposure_admin.geojson features with geometry."""
    from .paths import event_impact_dir
    shape_fn, _, _, _ = _safe_import_shapely()

    path = event_impact_dir(slug) / "exposure_admin.geojson"
    if not path.exists():
        return []

    data = _read_json(path)
    features = []
    for feat in data.get("features", []):
        try:
            geom = shape_fn(feat["geometry"])
            if not geom.is_empty:
                features.append({"geom": geom, "props": feat.get("properties", {})})
        except Exception:
            pass
    return features


def _load_hazard_data(slug: str) -> dict:
    """Load hazard_geometry.json for wind radii and track."""
    from .paths import hazard_geometry_file
    path = hazard_geometry_file(slug)
    if path.exists():
        return _read_json(path)
    return {}


def _load_impact_data(slug: str) -> dict:
    """Load initial_impact.json."""
    from .paths import event_impact_dir
    path = event_impact_dir(slug) / "initial_impact.json"
    if path.exists():
        return _read_json(path)
    return {}


def _get_event_name(slug: str, impact_data: dict | None = None) -> str:
    """Derive human event name from impact_data or slug."""
    if impact_data and impact_data.get("event"):
        return impact_data["event"].get("event_name", slug.replace("-", " ").title())
    return slug.replace("-", " ").title()


def _draw_wind_radii(ax, hazard_data: dict, all_bounds: list):
    """Draw wind radii bands (34kt, 50kt, 64kt) from hazard geometry."""
    from .map_config import BAND_COLORS
    shape_fn, _, _, _ = _safe_import_shapely()

    wind_radii = hazard_data.get("wind_radii", [])
    for band_id in reversed(["wind_64kt", "wind_50kt", "wind_34kt"]):
        for wr in wind_radii:
            if wr.get("band_id") != band_id:
                continue
            style = BAND_COLORS.get(band_id, BAND_COLORS["wind_34kt"])
            try:
                geom = shape_fn({"type": wr["type"], "coordinates": wr["coordinates"]})
                if geom.is_empty:
                    continue
                _plot_geometry(ax, geom, facecolor=style["fill"],
                               edgecolor=style["edge"], alpha=style["alpha"],
                               linewidth=0.8, zorder=2)
                all_bounds.append(geom.bounds)
            except Exception as e:
                logger.debug("Skip wind radii %s: %s", band_id, e)


def _draw_track_basic(ax, track_points: list, all_bounds: list):
    """Draw a simple monochrome TC track (for overview maps)."""
    # Filter out points with missing/zero coordinates
    valid = [p for p in track_points
             if p.get("longitude", p.get("lon", 0)) != 0
             or p.get("latitude", p.get("lat", 0)) != 0]
    lons = [p.get("longitude", p.get("lon", 0)) for p in valid]
    lats = [p.get("latitude", p.get("lat", 0)) for p in valid]
    if lons and lats:
        ax.plot(lons, lats, color="#333333", linewidth=1.5,
                solid_capstyle="round", zorder=5, label="TC Track")
        ax.scatter(lons, lats, c="#333333", s=8, zorder=6)
        all_bounds.append((min(lons), min(lats), max(lons), max(lats)))


def _draw_track_sshs(ax, track_points: list, all_bounds: list, *,
                     include_date_labels: bool = False,
                     include_peak_marker: bool = False):
    """Draw SSHS-colored pairwise track segments.

    Learned from generate_sinlaku_track_map.py and generate_maila_track_map.py:
    - Each segment coloured by starting-point category
    - 00Z positions larger (s=60 vs 18)
    - Date labels at 00Z with white halo
    - Peak intensity star marker with annotation arrow
    """
    from .map_config import SSHS_COLORS, SSHS_LABELS, wind_kt_to_category

    if not track_points:
        return []

    # Extract arrays, filtering out zero-coordinate points
    valid = [p for p in track_points
             if p.get("longitude", p.get("lon", 0)) != 0
             or p.get("latitude", p.get("lat", 0)) != 0]
    lons = [p.get("longitude", p.get("lon", 0)) for p in valid]
    lats = [p.get("latitude", p.get("lat", 0)) for p in valid]
    winds = [p.get("wind_speed", p.get("wind_kt", 0)) for p in valid]
    times = [p.get("datetime", p.get("time", "")) for p in valid]
    cats = [wind_kt_to_category(w) for w in winds]

    if lons and lats:
        all_bounds.append((min(lons), min(lats), max(lons), max(lats)))

    # Draw pairwise segments (Sinlaku pattern: solid_capstyle="round")
    for i in range(len(lons) - 1):
        color = SSHS_COLORS.get(cats[i], "#808080")
        ax.plot([lons[i], lons[i + 1]], [lats[i], lats[i + 1]],
                color=color, linewidth=3.5, solid_capstyle="round", zorder=5)

    # Draw track points — 00Z emphasis (Sinlaku: s=60/18)
    used_cats = set()
    for i, (lon, lat, cat, dt) in enumerate(zip(lons, lats, cats, times)):
        is_00z = "00:00Z" in dt or "00Z" in dt or dt.endswith("T00:00:00Z")
        size = 60 if is_00z else 18
        color = SSHS_COLORS.get(cat, "#808080")
        ax.scatter(lon, lat, color=color, s=size,
                   edgecolors="black", linewidths=0.5, zorder=6)
        used_cats.add(cat)

    # Date labels at 00Z (Sinlaku pattern: xytext=(8,6), fontsize=7)
    if include_date_labels:
        for i, (lon, lat, dt) in enumerate(zip(lons, lats, times)):
            is_00z = "00:00Z" in dt or "00Z" in dt or dt.endswith("T00:00:00Z")
            if is_00z and dt:
                # Extract date portion (MM-DD or DD)
                date_str = dt[5:10] if len(dt) >= 10 else dt[:5]
                ax.annotate(date_str, (lon, lat),
                            xytext=(8, 6), textcoords="offset points",
                            fontsize=7, fontweight="bold", color="#333333",
                            path_effects=[pe.withStroke(linewidth=2,
                                                        foreground="white")],
                            zorder=7)

    # Peak intensity star marker (Sinlaku/Maila pattern)
    if include_peak_marker and winds and max(winds) > 0:
        peak_idx = max(range(len(winds)), key=lambda j: winds[j])
        peak_lon, peak_lat = lons[peak_idx], lats[peak_idx]
        peak_cat = cats[peak_idx]
        peak_wind = winds[peak_idx]
        star_color = SSHS_COLORS.get(peak_cat, "#FF0000")
        ax.scatter(peak_lon, peak_lat, color=star_color, s=180,
                   edgecolors="black", linewidths=1.5, zorder=8, marker="*")
        ax.annotate(f"PEAK\n{int(peak_wind)} kt",
                    (peak_lon, peak_lat),
                    xytext=(12, -20), textcoords="offset points",
                    fontsize=8, fontweight="bold", color="#FF0000",
                    path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                    arrowprops=dict(arrowstyle="->", color="#FF0000", lw=1.2),
                    zorder=9)

    return sorted(used_cats, key=lambda c: list(SSHS_COLORS.keys()).index(c)
                  if c in SSHS_COLORS else 99)


def _draw_admin_fill(ax, features: list, color_by: str, all_bounds: list):
    """Draw admin unit polygons filled by the chosen colour scheme.

    color_by options:
      - "max_band": wind band colour from ADMIN_BAND_FILL
      - "population_total": population choropleth
      - "confidence": confidence heatmap
    """
    from .map_config import (ADMIN_BAND_FILL, POP_CHOROPLETH_BINS,
                              POP_CHOROPLETH_COLORS, CONFIDENCE_COLORS)

    for feat in features:
        geom = feat["geom"]
        props = feat["props"]
        all_bounds.append(geom.bounds)

        if color_by == "population_total":
            pop = props.get("population_total", props.get("population_exposed", 0))
            fill = _pop_to_color(pop, POP_CHOROPLETH_BINS, POP_CHOROPLETH_COLORS)
        elif color_by == "confidence":
            conf = props.get("confidence", "unknown").lower()
            fill = CONFIDENCE_COLORS.get(conf, CONFIDENCE_COLORS["unknown"])
        else:  # max_band
            band = props.get("max_band", "wind_34kt")
            fill = ADMIN_BAND_FILL.get(band, "#cccccc")

        _plot_geometry(ax, geom, facecolor=fill, edgecolor="#555555",
                       alpha=0.6, linewidth=0.5, zorder=3)


def _pop_to_color(pop: float, bins: list, colors: list) -> str:
    """Map a population value to a choropleth colour using bins."""
    for i in range(len(bins) - 1):
        if pop < bins[i + 1]:
            return colors[i]
    return colors[-1]


def _draw_admin_labels(ax, features: list, max_labels: int = 30):
    """Add admin unit name labels with white halo (Sinlaku pattern)."""
    sorted_feats = sorted(features, key=lambda f: f["geom"].area, reverse=True)
    for feat in sorted_feats[:max_labels]:
        props = feat["props"]
        name = props.get("admin_name", props.get("ADM2_NAME",
               props.get("ADM1_NAME", "")))
        if not name:
            continue
        try:
            centroid = feat["geom"].centroid
            ax.annotate(name, (centroid.x, centroid.y),
                        fontsize=6.5, ha="center", va="center",
                        color="#333333", fontweight="bold",
                        path_effects=[pe.withStroke(linewidth=2,
                                                    foreground="white")],
                        zorder=7)
        except Exception:
            pass


def _draw_infrastructure_points(ax, slug: str, all_bounds: list):
    """Plot infrastructure exposure points as categorized markers.

    Pattern learned from Maila analysis maps: different marker shapes
    per facility type (schools=squares, health=crosses, etc.)
    """
    from .paths import event_impact_dir

    infra_path = event_impact_dir(slug) / "infrastructure_exposure.json"
    if not infra_path.exists():
        return []

    data = _read_json(infra_path)
    facilities = data.get("facilities", data.get("features", []))
    if not facilities:
        return []

    INFRA_STYLES = {
        "school":   {"marker": "s", "color": "#1976D2", "label": "Schools"},
        "health":   {"marker": "P", "color": "#D32F2F", "label": "Health facilities"},
        "shelter":  {"marker": "^", "color": "#388E3C", "label": "Shelters"},
        "airport":  {"marker": "D", "color": "#7B1FA2", "label": "Airports"},
        "port":     {"marker": "o", "color": "#00796B", "label": "Ports"},
        "bridge":   {"marker": "h", "color": "#E64A19", "label": "Bridges"},
        "road":     {"marker": ".", "color": "#455A64", "label": "Roads"},
        "other":    {"marker": "x", "color": "#757575", "label": "Other"},
    }

    plotted_types = set()
    for fac in facilities:
        lon = fac.get("longitude", fac.get("lon", 0))
        lat = fac.get("latitude", fac.get("lat", 0))
        ftype = fac.get("type", fac.get("facility_type", "other")).lower()
        if ftype not in INFRA_STYLES:
            ftype = "other"
        style = INFRA_STYLES[ftype]
        ax.scatter(lon, lat, marker=style["marker"], c=style["color"],
                   s=30, edgecolors="black", linewidths=0.3, zorder=7)
        all_bounds.append((lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01))
        plotted_types.add(ftype)

    return [INFRA_STYLES[t] for t in plotted_types]


def _build_sshs_legend_handles(used_cats: list) -> list:
    """Build legend handles for used SSHS categories."""
    from .map_config import SSHS_COLORS, SSHS_LABELS
    handles = []
    for cat in used_cats:
        handles.append(
            Line2D([0], [0], marker="o", color="w",
                   markerfacecolor=SSHS_COLORS.get(cat, "#808080"),
                   markeredgecolor="black", markersize=8,
                   label=f"{cat} — {SSHS_LABELS.get(cat, cat)}"))
    return handles


def _build_pop_legend_handles() -> list:
    """Build population choropleth legend handles."""
    from .map_config import POP_CHOROPLETH_COLORS, POP_CHOROPLETH_LABELS
    handles = []
    for color, label in zip(POP_CHOROPLETH_COLORS, POP_CHOROPLETH_LABELS):
        handles.append(mpatches.Patch(facecolor=color, edgecolor="#555555",
                                      alpha=0.6, label=label))
    return handles


def _build_confidence_legend_handles() -> list:
    """Build confidence heatmap legend handles."""
    from .map_config import CONFIDENCE_COLORS
    handles = []
    for level, color in CONFIDENCE_COLORS.items():
        handles.append(mpatches.Patch(facecolor=color, edgecolor="#555555",
                                      alpha=0.6, label=level.title()))
    return handles


def _build_band_legend_handles() -> list:
    """Build wind band legend handles."""
    from .map_config import BAND_COLORS
    handles = []
    for band_id in ["wind_64kt", "wind_50kt", "wind_34kt"]:
        style = BAND_COLORS[band_id]
        handles.append(mpatches.Patch(facecolor=style["fill"],
                                      edgecolor=style["edge"],
                                      alpha=0.6, label=style["label"]))
    return handles


# ===================================================================
# PUBLIC MAP PRODUCT GENERATORS
# ===================================================================


def generate_overview_map(slug: str, *, output_dir: Path | None = None,
                           profile_override: Any = None) -> Path | None:
    """M01 — Overview map: wind radii, track, admin units, inset.

    Combines the Sinlaku regional-overview pattern with initial-impact
    data.  Shows admin units coloured by max wind band, TC track as
    monochrome line, and wind radii bands in the background.
    """
    from .map_config import MAP_PROFILES
    from .paths import output_maps_dir

    profile = profile_override or MAP_PROFILES["overview"]
    fig, ax = _setup_figure(profile)

    impact_data = _load_impact_data(slug)
    hazard_data = _load_hazard_data(slug)
    features = _load_exposure_geojson(slug)
    event_name = _get_event_name(slug, impact_data)
    all_bounds: list = []

    # Wind radii bands (back to front)
    if hazard_data:
        _draw_wind_radii(ax, hazard_data, all_bounds)

    # Admin fills by max_band
    if features:
        _draw_admin_fill(ax, features, "max_band", all_bounds)

    # TC track (basic for overview, not SSHS-colored)
    if hazard_data:
        track_points = hazard_data.get("track", {}).get("points", [])
        if track_points:
            _draw_track_basic(ax, track_points, all_bounds)

    # Admin labels
    if features and profile.include_admin_labels:
        _draw_admin_labels(ax, features)

    # Extent
    extent = _collect_bounds(all_bounds)
    _set_extent(ax, extent)

    # Basemap + extras (applied after extent so tiles match)
    _apply_standard_extras(fig, ax, profile, map_id=profile.product_id)

    # Inset location map
    if profile.include_inset and extent and _HAS_GEOPANDAS:
        _add_inset(fig, ax, extent, slug)

    # Title
    ax.set_title(profile.title_template.format(event_name=event_name),
                 fontsize=14, fontweight="bold", pad=12)
    _add_subtitle(ax, impact_data)

    # Legend
    legend_handles = _build_band_legend_handles()
    legend_handles.append(mlines.Line2D([], [], color="#333333",
                                        linewidth=1.5, label="TC Track"))
    ax.legend(handles=legend_handles, loc="lower left", fontsize=8,
              framealpha=0.9, edgecolor="#cccccc")

    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2, linewidth=0.5)
    ax.set_xlabel("Longitude", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)

    out = (output_dir or output_maps_dir(slug)) / profile.filename
    return _save_map(fig, out, dpi=profile.dpi)


def generate_exposure_map(slug: str, *, output_dir: Path | None = None,
                           profile_override: Any = None) -> Path | None:
    """M02 — Population exposure choropleth.

    Pattern learned from Maila analysis maps: admin polygons filled by
    population band, labels at centroids.  Uses binned colour ramp
    from POP_CHOROPLETH_COLORS.
    """
    from .map_config import MAP_PROFILES
    from .paths import output_maps_dir

    profile = profile_override or MAP_PROFILES["exposure"]
    fig, ax = _setup_figure(profile)

    impact_data = _load_impact_data(slug)
    hazard_data = _load_hazard_data(slug)
    features = _load_exposure_geojson(slug)
    event_name = _get_event_name(slug, impact_data)
    all_bounds: list = []

    if not features:
        logger.warning("No exposure GeoJSON for exposure map — skipping %s", slug)
        plt.close(fig)
        return None

    # Wind radii (background context)
    if hazard_data and profile.include_wind_radii:
        _draw_wind_radii(ax, hazard_data, all_bounds)

    # Admin fills by population
    _draw_admin_fill(ax, features, "population_total", all_bounds)

    # Admin labels
    if profile.include_admin_labels:
        _draw_admin_labels(ax, features)

    extent = _collect_bounds(all_bounds)
    _set_extent(ax, extent)
    _apply_standard_extras(fig, ax, profile, map_id=profile.product_id)

    ax.set_title(profile.title_template.format(event_name=event_name),
                 fontsize=14, fontweight="bold", pad=12)
    _add_subtitle(ax, impact_data)

    # Population legend
    legend_handles = _build_pop_legend_handles()
    ax.legend(handles=legend_handles, loc="lower left", fontsize=7,
              framealpha=0.9, edgecolor="#cccccc",
              title="Population Exposed", title_fontsize=8)

    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2, linewidth=0.5)
    ax.set_xlabel("Longitude", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)

    out = (output_dir or output_maps_dir(slug)) / profile.filename
    return _save_map(fig, out, dpi=profile.dpi)


def generate_track_map(slug: str, *, output_dir: Path | None = None,
                        profile_override: Any = None) -> Path | None:
    """M03 — Saffir-Simpson track detail map.

    Directly adapted from generate_sinlaku_track_map.py and
    generate_maila_track_map.py patterns:
    - Pairwise segment colouring by starting-point SS category
    - 00Z positions emphasised (s=60)
    - Date labels at 00Z with white-halo path effects
    - Peak intensity star marker with arrow annotation
    - Wind radii circles as translucent background context
    - SSHS legend built from actually-used categories
    """
    from .map_config import MAP_PROFILES, SSHS_COLORS
    from .paths import output_maps_dir

    profile = profile_override or MAP_PROFILES["track"]
    fig, ax = _setup_figure(profile)

    hazard_data = _load_hazard_data(slug)
    impact_data = _load_impact_data(slug)
    event_name = _get_event_name(slug, impact_data)
    all_bounds: list = []

    track_points = hazard_data.get("track", {}).get("points", []) if hazard_data else []
    if not track_points:
        logger.warning("No track data for track map — skipping %s", slug)
        plt.close(fig)
        return None

    # Wind radii as background
    if hazard_data and profile.include_wind_radii:
        _draw_wind_radii(ax, hazard_data, all_bounds)

    # SSHS-coloured track (the core rendering)
    used_cats = _draw_track_sshs(
        ax, track_points, all_bounds,
        include_date_labels=profile.include_date_labels,
        include_peak_marker=profile.include_peak_marker,
    )

    extent = _collect_bounds(all_bounds)
    _set_extent(ax, extent)
    _apply_standard_extras(fig, ax, profile, map_id=profile.product_id)

    ax.set_title(profile.title_template.format(event_name=event_name),
                 fontsize=13, fontweight="bold", pad=12)

    # Peak info in subtitle
    winds = [p.get("wind_speed", p.get("wind_kt", 0)) for p in track_points]
    if winds:
        peak_kt = max(winds)
        from .map_config import wind_kt_to_category
        peak_cat = wind_kt_to_category(peak_kt)
        ax.text(0.5, 1.01,
                f"Peak: {peak_cat} ({int(peak_kt)} kt)",
                transform=ax.transAxes, fontsize=9, ha="center",
                va="bottom", color="#555555")

    # Legend: SSHS categories + peak marker
    legend_handles = _build_sshs_legend_handles(used_cats)
    legend_handles.append(
        Line2D([0], [0], marker="*", color="w",
               markerfacecolor="#FF0000", markeredgecolor="black",
               markersize=12, label="Peak intensity"))
    ax.legend(handles=legend_handles, loc="upper right", fontsize=8,
              framealpha=0.9, title="Saffir-Simpson Scale", title_fontsize=8)

    ax.set_aspect("equal")
    ax.grid(True, linewidth=0.3, color="#999999", alpha=0.5)
    ax.set_xlabel("Longitude (E)", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)
    ax.tick_params(labelsize=8)

    out = (output_dir or output_maps_dir(slug)) / profile.filename
    return _save_map(fig, out, dpi=profile.dpi)


def generate_infrastructure_map(slug: str, *, output_dir: Path | None = None,
                                 profile_override: Any = None) -> Path | None:
    """M04 — Infrastructure overlay map.

    Plots admin units as background and overlays infrastructure point
    locations with per-type marker symbols.  Pattern learned from Maila
    analysis maps' IDA-point overlays.
    """
    from .map_config import MAP_PROFILES
    from .paths import output_maps_dir

    profile = profile_override or MAP_PROFILES["infrastructure"]
    fig, ax = _setup_figure(profile)

    impact_data = _load_impact_data(slug)
    features = _load_exposure_geojson(slug)
    event_name = _get_event_name(slug, impact_data)
    all_bounds: list = []

    # Admin background fill
    if features:
        _draw_admin_fill(ax, features, "max_band", all_bounds)

    # Infrastructure points
    infra_styles = _draw_infrastructure_points(ax, slug, all_bounds)

    if not infra_styles:
        logger.warning("No infrastructure data for map — skipping %s", slug)
        plt.close(fig)
        return None

    extent = _collect_bounds(all_bounds)
    _set_extent(ax, extent)
    _apply_standard_extras(fig, ax, profile, map_id=profile.product_id)

    ax.set_title(profile.title_template.format(event_name=event_name),
                 fontsize=14, fontweight="bold", pad=12)

    # Legend from plotted infrastructure types
    legend_handles = []
    for style in infra_styles:
        legend_handles.append(
            Line2D([0], [0], marker=style["marker"], color="w",
                   markerfacecolor=style["color"], markeredgecolor="black",
                   markersize=8, label=style["label"]))
    ax.legend(handles=legend_handles, loc="lower left", fontsize=8,
              framealpha=0.9, edgecolor="#cccccc",
              title="Infrastructure", title_fontsize=8)

    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2, linewidth=0.5)
    ax.set_xlabel("Longitude", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)

    out = (output_dir or output_maps_dir(slug)) / profile.filename
    return _save_map(fig, out, dpi=profile.dpi)


def generate_confidence_map(slug: str, *, output_dir: Path | None = None,
                             profile_override: Any = None) -> Path | None:
    """M05 — Confidence & data-gap map.

    Admin units coloured by confidence level (high/medium/low/unknown).
    Pattern learned from Sinlaku severity-phase choropleth with
    Positron basemap for minimal visual interference.
    """
    from .map_config import MAP_PROFILES
    from .paths import output_maps_dir

    profile = profile_override or MAP_PROFILES["confidence"]
    fig, ax = _setup_figure(profile)

    impact_data = _load_impact_data(slug)
    features = _load_exposure_geojson(slug)
    event_name = _get_event_name(slug, impact_data)
    all_bounds: list = []

    if not features:
        logger.warning("No exposure data for confidence map — skipping %s", slug)
        plt.close(fig)
        return None

    # Admin fills by confidence
    _draw_admin_fill(ax, features, "confidence", all_bounds)

    if profile.include_admin_labels:
        _draw_admin_labels(ax, features)

    extent = _collect_bounds(all_bounds)
    _set_extent(ax, extent)
    _apply_standard_extras(fig, ax, profile, map_id=profile.product_id)

    ax.set_title(profile.title_template.format(event_name=event_name),
                 fontsize=14, fontweight="bold", pad=12)

    legend_handles = _build_confidence_legend_handles()
    ax.legend(handles=legend_handles, loc="lower left", fontsize=8,
              framealpha=0.9, edgecolor="#cccccc",
              title="Confidence Level", title_fontsize=8)

    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2, linewidth=0.5)
    ax.set_xlabel("Longitude", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)

    out = (output_dir or output_maps_dir(slug)) / profile.filename
    return _save_map(fig, out, dpi=profile.dpi)


def generate_inset_map(slug: str, *, output_dir: Path | None = None,
                        context_gdf=None) -> Path | None:
    """M06 — Standalone inset / locator map.

    Draws a simplified locator using scripts/mapping/basemap.add_inset_map
    as a standalone PNG.  Useful for embedding in Word/PDF reports.
    """
    from .paths import output_maps_dir

    impact_data = _load_impact_data(slug)
    features = _load_exposure_geojson(slug)
    event_name = _get_event_name(slug, impact_data)
    all_bounds: list = []

    for feat in features:
        all_bounds.append(feat["geom"].bounds)

    # Also check hazard bounds
    hazard_data = _load_hazard_data(slug)
    if hazard_data:
        track = hazard_data.get("track", {}).get("points", [])
        if track:
            lons = [p.get("longitude", p.get("lon", 0)) for p in track]
            lats = [p.get("latitude", p.get("lat", 0)) for p in track]
            all_bounds.append((min(lons), min(lats), max(lons), max(lats)))

    extent = _collect_bounds(all_bounds)
    if not extent:
        logger.warning("No extent data for inset map — skipping %s", slug)
        return None

    fig, ax = plt.subplots(1, 1, figsize=(6, 6))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")

    # If we have a context GeoDataFrame (country outline), plot it
    if context_gdf is not None and _HAS_GEOPANDAS:
        context_gdf.plot(ax=ax, color="#E8DCC8", edgecolor="#666666",
                         linewidth=0.6, zorder=2)

    # Draw red rectangle for event area
    from matplotlib.patches import Rectangle
    rect_w = extent[2] - extent[0]
    rect_h = extent[3] - extent[1]
    rect = Rectangle((extent[0], extent[1]), rect_w, rect_h,
                      linewidth=2, edgecolor="red", facecolor="none",
                      zorder=5)
    ax.add_patch(rect)

    # Expand view by 5x the event area
    cx = (extent[0] + extent[2]) / 2
    cy = (extent[1] + extent[3]) / 2
    half_w = max(rect_w * 2.5, 5)
    half_h = max(rect_h * 2.5, 5)
    ax.set_xlim(cx - half_w, cx + half_w)
    ax.set_ylim(cy - half_h, cy + half_h)

    ax.set_title(f"Location — {event_name}", fontsize=10, fontweight="bold")
    ax.tick_params(labelsize=7)
    ax.set_aspect("equal")

    out = (output_dir or output_maps_dir(slug)) / "initial_impact_inset.png"
    return _save_map(fig, out, dpi=150)


# ===================================================================
# Helpers used by multiple products
# ===================================================================


def _add_subtitle(ax, impact_data: dict):
    """Add a summary subtitle line below the title."""
    summary = impact_data.get("summary", {})
    pop_total = summary.get("total_population_exposed", 0)
    admin_count = summary.get("total_admin_units_affected", 0)
    confidence = ""
    if impact_data.get("confidence"):
        confidence = impact_data["confidence"].get("overall_confidence", "")

    parts = []
    if pop_total:
        parts.append(f"Population exposed: {pop_total:,}")
    if admin_count:
        parts.append(f"Admin units: {admin_count}")
    if confidence:
        parts.append(f"Confidence: {confidence}")
    subtitle = " | ".join(parts)
    if subtitle:
        ax.text(0.5, 1.01, subtitle, transform=ax.transAxes,
                fontsize=9, ha="center", va="bottom", color="#555555")


def _add_inset(fig, main_ax, extent, slug: str):
    """Add inset locator map to the figure corner."""
    try:
        from scripts.mapping.basemap import add_inset_map

        # Try to load country outline for context
        from .paths import event_impact_dir
        cs_path = event_impact_dir(slug) / "country_selection.json"
        context_gdf = None
        if cs_path.exists() and _HAS_GEOPANDAS:
            cs = _read_json(cs_path)
            boundary_path = cs.get("admin_boundary_path", "")
            if boundary_path:
                from .paths import PROJECT_ROOT
                bp = PROJECT_ROOT / boundary_path
                if bp.exists():
                    context_gdf = gpd.read_file(str(bp))

        if context_gdf is not None:
            add_inset_map(fig, main_ax, context_gdf,
                          highlight_bounds=extent)
        else:
            # Fallback: skip inset
            logger.debug("No context GDF for inset — skipping")
    except Exception as e:
        logger.debug("Inset map failed: %s", e)


# ===================================================================
# ORCHESTRATOR — generate all products at once
# ===================================================================


ALL_PRODUCTS = {
    "overview": generate_overview_map,
    "exposure": generate_exposure_map,
    "track": generate_track_map,
    "infrastructure": generate_infrastructure_map,
    "confidence": generate_confidence_map,
    "inset": generate_inset_map,
}


def generate_all_maps(slug: str, *, products: list[str] | None = None,
                       output_dir: Path | None = None,
                       profile_overrides: dict | None = None) -> dict[str, Path | None]:
    """Generate multiple map products for an event.

    Args:
        slug: Event slug.
        products: List of product names to generate. Defaults to all.
        output_dir: Override output directory.
        profile_overrides: Optional dict mapping product name to MapProfile.

    Returns:
        Dict mapping product name to output path (or None on failure).
    """
    requested = products or list(ALL_PRODUCTS.keys())
    results = {}
    overrides = profile_overrides or {}

    for name in requested:
        generator = ALL_PRODUCTS.get(name)
        if not generator:
            logger.warning("Unknown map product: %s", name)
            results[name] = None
            continue

        try:
            kwargs: dict[str, Any] = {"output_dir": output_dir}
            if name in overrides:
                kwargs["profile_override"] = overrides[name]
            result = generator(slug, **kwargs)
            results[name] = result
        except Exception as e:
            logger.error("Map product '%s' failed: %s", name, e)
            results[name] = None

    return results
