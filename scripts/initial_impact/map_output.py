"""Map output generator for initial impact estimates.

Generates a static PNG map showing:
  - Admin units symbolized by max wind band or population exposure
  - TC track and wind radii bands
  - Country outlines
  - Legend, title, and source date

Uses matplotlib with shapely for geometry rendering.  The legacy
``generate_impact_map`` function is preserved for backward compatibility;
advanced multi-product output is handled by ``map_products.py``.

Roadmap ID: II-09.03 (legacy), II-12 (advanced mapping)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from .paths import event_impact_dir, output_maps_dir, hazard_geometry_file
from .schemas import _read_json

logger = logging.getLogger(__name__)

# Re-export canonical colour definitions from map_config
from .map_config import BAND_COLORS, ADMIN_BAND_FILL  # noqa: F401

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
    config: dict | None = None,
) -> Path | None:
    """Generate initial impact PNG map with country + admin boundaries.

    Produces an OCHA-style map showing:
      - Neighboring country outlines (light fill)
      - Country ADM1 boundaries with affected provinces highlighted
      - Wind radii bands (background)
      - TC track (monochrome)
      - Exposed admin2 units colored by max wind band
      - ADM1 province labels
      - Legend, title, and attribution

    Args:
        slug: Event slug.
        impact_data: Loaded initial_impact.json (loaded from file if None).
        hazard_data: Loaded hazard_geometry.json (loaded from file if None).
        output_path: Override output path.
        title: Override map title.
        dpi: Output DPI.
        config: Event config dict with boundary paths.

    Returns:
        Path to generated PNG, or None on failure.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        import matplotlib.patheffects as pe
        import matplotlib.lines as mlines
        from shapely.geometry import shape
        from shapely.ops import unary_union
        from shapely.validation import make_valid
        import geopandas as gpd
    except ImportError as e:
        logger.error("matplotlib/geopandas not available: %s", e)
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

    # Load event config if not passed
    if config is None:
        from .run_pipeline import EVENTS
        config = EVENTS.get(slug, {})

    # Set up figure — wider landscape for OCHA style
    fig, ax = plt.subplots(1, 1, figsize=(16, 10))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")  # Ocean blue background

    # Separate bounds: primary_bounds drives zoom, context_bounds for context layers
    primary_bounds: list[tuple[float, float, float, float]] = []

    # --- Layer 1: Neighboring countries (light grey fill) ---
    neighbor_shps = config.get("neighbor_shps", [])
    for shp_path in neighbor_shps:
        if shp_path and Path(shp_path).exists():
            try:
                gdf = gpd.read_file(str(shp_path))
                if gdf.crs and gdf.crs.to_epsg() != 4326:
                    gdf = gdf.to_crs(epsg=4326)
                for _, row in gdf.iterrows():
                    geom = row.geometry
                    if geom and not geom.is_empty:
                        _plot_geometry(ax, geom, facecolor="#D7CCC8",
                                       edgecolor="#666666", linewidth=0.6, zorder=2)
            except Exception as e:
                logger.debug("Neighbor shapefile failed: %s", e)

    # --- Layer 2: Country ADM1 (all provinces - light fill, affected highlighted) ---
    adm1_shp = config.get("adm1_shp")
    affected_adm1_names = set()
    adm1_gdf = None
    name_col = None
    if adm1_shp and Path(adm1_shp).exists():
        try:
            adm1_gdf = gpd.read_file(str(adm1_shp))
            if adm1_gdf.crs and adm1_gdf.crs.to_epsg() != 4326:
                adm1_gdf = adm1_gdf.to_crs(epsg=4326)

            # Find name and pcode columns (varies by dataset)
            for col in ["ADM1_NAME", "ADM1NAME", "adm1_name", "adm1name"]:
                if col in adm1_gdf.columns:
                    name_col = col
                    break
            pcode_col = None
            for col in ["ADM1_PCODE", "ADM1PCODE", "adm1_pcode"]:
                if col in adm1_gdf.columns:
                    pcode_col = col
                    break

            # Determine affected ADM1 names from exposure data
            exposure_geojson_path = event_impact_dir(slug) / "exposure_admin.geojson"
            if exposure_geojson_path.exists() and pcode_col and name_col:
                exp_data = _read_json(exposure_geojson_path)
                for feat in exp_data.get("features", []):
                    props = feat.get("properties", {})
                    pcode = props.get("admin_pcode", "")
                    # Derive parent ADM1 pcode (e.g. FM2xxx→FM2, SB020204→SB02)
                    adm1_pcode = pcode[:4] if len(pcode) > 4 else pcode[:3]
                    match = adm1_gdf[adm1_gdf[pcode_col].str.startswith(adm1_pcode)]
                    if not match.empty:
                        affected_adm1_names.update(match[name_col].tolist())

            # Draw all provinces
            for _, row in adm1_gdf.iterrows():
                geom = row.geometry
                if geom is None or geom.is_empty:
                    continue
                prov_name = row[name_col] if name_col else ""
                is_affected = prov_name in affected_adm1_names
                fill = "#F5F5F5" if not is_affected else "#E8DCC8"
                edge = "#999999" if not is_affected else "#333333"
                lw = 0.4 if not is_affected else 0.8
                _plot_geometry(ax, geom, facecolor=fill, edgecolor=edge,
                               linewidth=lw, zorder=2)
                # Only add affected provinces to primary bounds
                if is_affected:
                    primary_bounds.append(geom.bounds)
        except Exception as e:
            logger.warning("ADM1 boundary loading failed: %s", e)

    # --- Layer 3: Wind radii bands (back to front, merged into smooth swaths) ---
    if hazard_data:
        wind_radii = hazard_data.get("wind_radii", [])
        for band_id in reversed(["wind_64kt", "wind_50kt", "wind_34kt"]):
            for wr in wind_radii:
                if wr.get("band_id") != band_id:
                    continue
                style = BAND_COLORS.get(band_id, BAND_COLORS["wind_34kt"])
                try:
                    geom = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
                    # Dissolve overlapping circles into a single smooth swath
                    geom = geom.buffer(0)
                    if geom.is_empty:
                        continue
                    _plot_geometry(ax, geom, facecolor=style["fill"],
                                  edgecolor=style["edge"], alpha=style["alpha"],
                                  linewidth=0.8, zorder=3)
                    primary_bounds.append(geom.bounds)
                except Exception as e:
                    logger.debug("Skip wind radii %s: %s", band_id, e)

    # --- Layer 4: Exposed admin2 units colored by max band ---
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
                    _plot_geometry(ax, geom, facecolor=fill, edgecolor="#333333",
                                  alpha=0.6, linewidth=0.5, zorder=4)
                    primary_bounds.append(geom.bounds)
                except Exception:
                    pass
        except Exception as e:
            logger.warning("Could not load exposure GeoJSON: %s", e)

    # --- Layer 4b: ADM2 boundaries within affected ADM1 (dashed outline for context) ---
    adm2_shp = config.get("admin_shapefile")
    if adm2_shp and Path(adm2_shp).exists() and affected_adm1_names:
        try:
            adm2_gdf = gpd.read_file(str(adm2_shp))
            if adm2_gdf.crs and adm2_gdf.crs.to_epsg() != 4326:
                adm2_gdf = adm2_gdf.to_crs(epsg=4326)

            # Find parent ADM1 name column in ADM2 data
            adm1_in_adm2 = None
            for col in ["ADM1_NAME", "ADM1NAME", "adm1_name"]:
                if col in adm2_gdf.columns:
                    adm1_in_adm2 = col
                    break

            if adm1_in_adm2:
                affected_adm2 = adm2_gdf[adm2_gdf[adm1_in_adm2].isin(affected_adm1_names)]
                for _, row in affected_adm2.iterrows():
                    geom = row.geometry
                    if geom and not geom.is_empty:
                        _plot_geometry(ax, geom, facecolor="none",
                                       edgecolor="#666666", linewidth=0.4,
                                       zorder=5, linestyle="--")
        except Exception as e:
            logger.debug("ADM2 boundary overlay failed: %s", e)

    # --- Layer 5: TC track ---
    if hazard_data:
        track = hazard_data.get("track", {})
        track_points = track.get("points", [])
        if track_points:
            lons = [p.get("longitude", p.get("lon", 0)) for p in track_points]
            lats = [p.get("latitude", p.get("lat", 0)) for p in track_points]
            if lons and lats:
                ax.plot(lons, lats, color=TRACK_COLOR, linewidth=TRACK_WIDTH,
                        linestyle="-", zorder=6, label="TC Track")
                ax.scatter(lons, lats, c=TRACK_COLOR, s=8, zorder=7)
                primary_bounds.append((min(lons), min(lats), max(lons), max(lats)))

    # --- Compute map extent from primary bounds (wind, track, exposed admin) ---
    if primary_bounds:
        min_x = min(b[0] for b in primary_bounds)
        min_y = min(b[1] for b in primary_bounds)
        max_x = max(b[2] for b in primary_bounds)
        max_y = max(b[3] for b in primary_bounds)
        # Add 15% padding but at least 1 degree
        range_x = max_x - min_x
        range_y = max_y - min_y
        pad_x = max(range_x * 0.15, 1.0)
        pad_y = max(range_y * 0.15, 1.0)
        ax.set_xlim(min_x - pad_x, max_x + pad_x)
        ax.set_ylim(min_y - pad_y, max_y + pad_y)

    # --- Layer 6: Labels (ADM2 exposed units + non-affected ADM1 context) ---
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()

    # 6a: ADM2 exposed unit labels (from exposure_admin.geojson)
    labeled_adm2 = set()
    if exposure_geojson_path.exists():
        try:
            exp_gj = _read_json(exposure_geojson_path)
            for feat in exp_gj.get("features", []):
                props = feat.get("properties", {})
                adm2_name = props.get("admin_name", "")
                if not adm2_name or adm2_name in labeled_adm2:
                    continue
                try:
                    geom = shape(feat["geometry"])
                    if geom.is_empty:
                        continue
                    centroid = geom.centroid
                    if not (xlim[0] <= centroid.x <= xlim[1] and ylim[0] <= centroid.y <= ylim[1]):
                        continue
                    ax.annotate(adm2_name, (centroid.x, centroid.y),
                                fontsize=7.5, fontweight="bold",
                                ha="center", va="center", color="#1B5E20",
                                path_effects=[pe.withStroke(linewidth=2.5,
                                                            foreground="white")],
                                zorder=9)
                    labeled_adm2.add(adm2_name)
                except Exception:
                    pass
        except Exception:
            pass

    # 6b: ADM1 province labels (for non-affected provinces visible in extent)
    if adm1_gdf is not None and name_col:
        for _, row in adm1_gdf.iterrows():
            geom = row.geometry
            prov_name = row[name_col] if name_col else ""
            if not prov_name or geom is None or geom.is_empty:
                continue
            try:
                centroid = geom.centroid
                if not (xlim[0] <= centroid.x <= xlim[1] and ylim[0] <= centroid.y <= ylim[1]):
                    continue
                # For affected provinces, use province name as smaller context label
                # (ADM2 labels carry the detail)
                if prov_name in affected_adm1_names:
                    fontweight = "bold"
                    color = "#555555"
                    fontsize = 8
                else:
                    fontweight = "normal"
                    color = "#666666"
                    fontsize = 8
                ax.annotate(prov_name, (centroid.x, centroid.y),
                            fontsize=fontsize, fontweight=fontweight,
                            ha="center", va="center", color=color,
                            path_effects=[pe.withStroke(linewidth=2.5,
                                                        foreground="white")],
                            zorder=8)
            except Exception:
                pass

    # --- Country name label (large, for the primary country) ---
    iso3 = config.get("iso3_list", [""])[0].upper() if config.get("iso3_list") else ""
    country_labels = {
        "SLB": ("SOLOMON ISLANDS", 0.75, 0.15),
        "FSM": ("FEDERATED STATES\nOF MICRONESIA", 0.75, 0.15),
    }
    if iso3 in country_labels:
        label_text, rx, ry = country_labels[iso3]
        ax.text(rx, ry, label_text, transform=ax.transAxes,
                fontsize=12, fontweight="bold", ha="center", color="#1A237E",
                alpha=0.6, path_effects=[pe.withStroke(linewidth=3, foreground="white")],
                zorder=8)

    # --- Neighbor country labels ---
    neighbor_labels = {
        "SLB": [("PAPUA NEW\nGUINEA", 152.0, -7.0)],
        "FSM": [("GUAM", 144.8, 13.45), ("CNMI", 145.7, 15.2)],
    }
    for label, lon, lat in neighbor_labels.get(iso3, []):
        # Only draw if within map extent
        if xlim[0] <= lon <= xlim[1] and ylim[0] <= lat <= ylim[1]:
            ax.annotate(label, (lon, lat), fontsize=10, fontweight="bold",
                        ha="center", color="#5D4037", alpha=0.7,
                        path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
                        zorder=8)

    # --- Title ---
    event_name = slug.replace("-", " ").title()
    if impact_data and impact_data.get("event"):
        event_name = impact_data["event"].get("event_name", event_name)
    map_title = title or f"{event_name}\nWind Exposure and Affected Areas"

    summary = impact_data.get("summary", {}) if impact_data else {}
    generated = impact_data.get("generated_at", "") if impact_data else ""

    ax.set_title(map_title, fontsize=13, fontweight="bold", pad=12)

    # --- Legend ---
    legend_handles = []
    for band_id in ["wind_64kt", "wind_50kt", "wind_34kt"]:
        style = BAND_COLORS[band_id]
        patch = mpatches.Patch(facecolor=style["fill"], edgecolor=style["edge"],
                               alpha=0.6, label=style["label"])
        legend_handles.append(patch)
    track_line = mlines.Line2D([], [], color=TRACK_COLOR, linewidth=TRACK_WIDTH,
                               label="TC Track")
    legend_handles.append(track_line)
    if affected_adm1_names:
        legend_handles.append(mpatches.Patch(facecolor="#E8DCC8", edgecolor="#333333",
                                             label="Affected Province"))
    if labeled_adm2:
        legend_handles.append(mpatches.Patch(facecolor="none", edgecolor="#666666",
                                             linestyle="--", label="Constituency (ADM2)"))

    ax.legend(handles=legend_handles, loc="lower left", fontsize=8,
              framealpha=0.9, edgecolor="#cccccc")

    # --- Grid + axes ---
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3, linewidth=0.3, color="#999999")
    ax.set_xlabel("Longitude (E)", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)
    ax.tick_params(labelsize=8)

    # --- Attribution footer ---
    date_str = generated[:10] if generated else "N/A"
    footer = (f"A&A Cell Initial Impact | As of {date_str} | PROVISIONAL\n"
              "Boundaries: OCHA COD-AB (HDX). CRS: WGS84. "
              "For humanitarian situational awareness only.")
    fig.text(0.5, 0.005, footer, ha="center", fontsize=6, color="#666666")

    # --- Save ---
    out = output_path or (output_maps_dir(slug) / "initial_impact.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out), dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    logger.info("Wrote map: %s", out)
    return out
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

    # Strip Z coordinate if present (3D → 2D)
    ext = [(c[0], c[1]) for c in polygon.exterior.coords]
    codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(ext) - 2) + [MplPath.CLOSEPOLY]

    vertices = list(ext)
    path_codes = list(codes)

    # Add holes
    for interior in polygon.interiors:
        hole = [(c[0], c[1]) for c in interior.coords]
        hole_codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(hole) - 2) + [MplPath.CLOSEPOLY]
        vertices.extend(hole)
        path_codes.extend(hole_codes)

    path = MplPath(vertices, path_codes)
    patch = mpatches.PathPatch(path, **kwargs)
    patch.set_zorder(zorder)
    ax.add_patch(patch)


# ===================================================================
# Advanced mapping orchestrator (II-12)
# ===================================================================

def generate_advanced_maps(
    slug: str,
    *,
    products: list[str] | None = None,
    output_dir: Path | None = None,
    basemap: str | None = None,
    no_basemap: bool = False,
) -> dict[str, Path | None]:
    """Generate advanced multi-product maps for an event.

    Delegates to ``map_products.generate_all_maps`` and writes a
    ``map_manifest.json`` alongside the outputs.

    Args:
        slug: Event slug.
        products: Product names (overview, exposure, track, infrastructure,
                  confidence, inset).  None = all.
        output_dir: Override output directory.
        basemap: Override basemap provider alias or full name.
        no_basemap: If True, disable basemap tiles entirely.

    Returns:
        Dict mapping product name to output path (or None).
    """
    from dataclasses import replace as dc_replace
    from .map_products import generate_all_maps, ALL_PRODUCTS
    from .map_config import MAP_PROFILES, resolve_basemap

    # Apply basemap overrides as local copies (never mutate the module-level profiles)
    overrides = {}
    if basemap or no_basemap:
        for name, profile in MAP_PROFILES.items():
            if no_basemap:
                overrides[name] = dc_replace(profile, basemap_alpha=0.0)
            elif basemap:
                overrides[name] = dc_replace(profile, basemap=resolve_basemap(basemap))

    results = generate_all_maps(slug, products=products, output_dir=output_dir,
                                  profile_overrides=overrides if overrides else None)

    # Write map manifest
    out = output_dir or output_maps_dir(slug)
    _write_map_manifest(out, results, slug)

    # Also generate the legacy initial_impact.png for backward compat
    legacy_path = out / "initial_impact.png"
    if not legacy_path.exists():
        # Copy overview as the legacy file
        overview = results.get("overview")
        if overview and overview.exists():
            import shutil
            shutil.copy2(str(overview), str(legacy_path))
            logger.info("Legacy map alias: %s", legacy_path)

    return results


def _write_map_manifest(output_dir: Path, results: dict[str, Path | None],
                        slug: str):
    """Write map_manifest.json listing all generated map products."""
    import json
    from datetime import datetime, timezone

    manifest = {
        "slug": slug,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "products": {},
    }
    for name, path in results.items():
        manifest["products"][name] = {
            "filename": path.name if path else None,
            "path": str(path) if path else None,
            "generated": path is not None,
        }

    manifest_path = output_dir / "map_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("Wrote map manifest: %s", manifest_path)
