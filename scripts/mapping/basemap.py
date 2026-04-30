"""Optional contextily basemap tile overlay, scale bar, and north arrow.

Gracefully degrades if contextily / matplotlib-scalebar is not installed.
"""

from __future__ import annotations

import matplotlib.patheffects as pe

try:
    import contextily as cx
    _HAS_CTX = True
except ImportError:
    _HAS_CTX = False

try:
    from matplotlib_scalebar.scalebar import ScaleBar
    _HAS_SCALEBAR = True
except ImportError:
    _HAS_SCALEBAR = False


# ── Tile providers ───────────────────────────────────────────────
# Light reference basemap (roads, labels, ocean fill)
TILES_LIGHT = "CartoDB.Positron"
# Ocean basemap — shows reef, lagoon, bathymetry (Google Maps-like water)
TILES_OCEAN = "Esri.OceanBasemap"
# Satellite imagery
TILES_SAT = "Esri.WorldImagery"
# Terrain / topo
TILES_TERRAIN = "Esri.WorldShadedRelief"


def _resolve_provider(source: str | None):
    """Resolve a provider name string into a contextily provider dict."""
    if source is None or not _HAS_CTX:
        return None
    if isinstance(source, dict):
        return source
    # Walk dot-separated path into cx.providers
    parts = source.split(".")
    obj = cx.providers
    for p in parts:
        obj = obj[p]
    return obj


def add_basemap(ax, source=None, zoom: int | str = "auto",
                alpha: float = 0.35):
    """Add a basemap tile layer behind the plotted data.

    Parameters
    ----------
    source : str or dict, optional
        Provider name like ``"CartoDB.Positron"`` or ``"Esri.WorldImagery"``.
        Defaults to CartoDB.Positron (clean humanitarian-style base).
    """
    if not _HAS_CTX:
        ax.set_facecolor("#D6EAF8")
        return

    provider = _resolve_provider(source) or cx.providers.CartoDB.Positron
    try:
        cx.add_basemap(ax, source=provider, zoom=zoom, alpha=alpha,
                       crs="EPSG:4326")
    except Exception as e:
        print(f"  [basemap] Tile fetch failed ({e!r}), using plain background")
        ax.set_facecolor("#D6EAF8")


def add_scalebar(ax, location: str = "lower right"):
    """Add a scale bar in the lower-left corner.

    Works with EPSG:4326 data by setting ``dx`` to approximate metres
    at the data centre latitude.
    """
    if not _HAS_SCALEBAR:
        return

    import numpy as np
    # Estimate metres-per-degree at the centre of the view
    ylim = ax.get_ylim()
    centre_lat = (ylim[0] + ylim[1]) / 2
    m_per_deg = 111_320 * np.cos(np.radians(centre_lat))

    sb = ScaleBar(
        m_per_deg,
        location=location,
        length_fraction=0.2,
        box_alpha=0.6,
        font_properties={"size": 7, "family": "sans-serif"},
        scale_loc="bottom",
        border_pad=0.4,
        sep=3,
    )
    ax.add_artist(sb)


def add_north_arrow(ax, x: float = 0.95, y: float = 0.95,
                    size: int = 14):
    """Draw a simple north arrow in the top-right corner."""
    halo = [pe.withStroke(linewidth=2, foreground="white")]
    ax.annotate(
        "N", xy=(x, y), xycoords="axes fraction",
        ha="center", va="center",
        fontsize=size, fontweight="bold", fontfamily="sans-serif",
        color="#333333",
        path_effects=halo,
    )
    ax.annotate(
        "▲", xy=(x, y + 0.03), xycoords="axes fraction",
        ha="center", va="center",
        fontsize=size - 2, color="#333333",
        path_effects=halo,
    )


def add_inset_map(fig, main_ax, context_gdf, highlight_bounds,
                  position=(0.72, 0.65, 0.25, 0.25)):
    """Add an inset location map showing where the zoomed area sits.

    Parameters
    ----------
    fig : Figure
    main_ax : Axes (main map) — used for coordinate reference
    context_gdf : GeoDataFrame
        Broader geographic context (e.g. all of FSM, or Pacific islands).
    highlight_bounds : tuple
        (minx, miny, maxx, maxy) of the main map extent to highlight
        as a red rectangle on the inset.
    position : tuple
        (left, bottom, width, height) in figure fraction coordinates.
    """
    from matplotlib.patches import Rectangle

    inset_ax = fig.add_axes(position)
    context_gdf.plot(ax=inset_ax, color="#E8E8E8", edgecolor="#999999",
                     linewidth=0.3)

    # Draw red rectangle showing the main map extent
    minx, miny, maxx, maxy = highlight_bounds
    rect = Rectangle(
        (minx, miny), maxx - minx, maxy - miny,
        linewidth=1.5, edgecolor="red", facecolor="none", zorder=10,
    )
    inset_ax.add_patch(rect)

    # Clean up inset — no labels, ticks, minimal chrome
    inset_ax.set_xticks([])
    inset_ax.set_yticks([])
    for spine in inset_ax.spines.values():
        spine.set_linewidth(0.8)
        spine.set_color("#666666")
    inset_ax.set_facecolor("#D6EAF8")  # light ocean
    inset_ax.set_title("Location", fontsize=6, fontfamily="sans-serif",
                       pad=2)

    return inset_ax
