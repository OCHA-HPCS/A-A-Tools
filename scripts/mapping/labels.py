"""Smart label placement for municipality / feature names."""

from __future__ import annotations

import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np

try:
    from adjustText import adjust_text
    _HAS_ADJUST = True
except ImportError:
    _HAS_ADJUST = False

# MapAction-style white halo around text (replaces white background box)
_HALO = [pe.withStroke(linewidth=3, foreground="white")]


def add_labels(ax, gdf, name_col: str = "ADM2_NAME",
               fontsize: int = 7, color: str = "#333333",
               suffix_col: str | None = None,
               adjust: bool = True,
               max_labels: int | None = None,
               halo: bool = True):
    """Place text labels at polygon centroids with collision avoidance.

    Parameters
    ----------
    gdf : GeoDataFrame
        Must have *name_col* and geometry.
    suffix_col : str, optional
        Column whose values are appended in parentheses, e.g.
        ``suffix_col="severity_phase"`` → "Weno (5)".
    adjust : bool
        Use adjustText to avoid overlaps (falls back to plain if not
        installed).
    max_labels : int, optional
        Limit number of labels (largest polygons first).
    halo : bool
        Use white halo outline (MapAction style). Set False for box style.
    """
    if gdf.empty:
        return

    work = gdf.copy()
    # Use representative_point (always inside polygon) and avoid
    # geographic-CRS centroid warning by computing in a projected CRS.
    _proj = work.to_crs(epsg=3857)
    work["_cx"] = _proj.geometry.centroid.to_crs(epsg=4326).x
    work["_cy"] = _proj.geometry.centroid.to_crs(epsg=4326).y
    work["_area"] = _proj.geometry.area

    if max_labels and len(work) > max_labels:
        work = work.nlargest(max_labels, "_area")

    texts = []
    for _, row in work.iterrows():
        label = str(row[name_col])
        if suffix_col and suffix_col in row.index:
            val = row[suffix_col]
            # Format numeric values compactly; phase 0 = "No Data"
            try:
                fval = float(val)
                if fval == 0 and suffix_col == "severity_phase":
                    label += " (N/A)"
                elif fval == int(fval):
                    label += f" ({int(fval)})"
                else:
                    label += f" ({fval:.1f})"
            except (ValueError, TypeError):
                label += f" ({val})"
        text_kw = dict(
            fontsize=fontsize, color=color, ha="center", va="center",
            fontweight="bold", fontfamily="sans-serif",
        )
        if halo:
            text_kw["path_effects"] = _HALO
        else:
            text_kw["bbox"] = dict(boxstyle="round,pad=0.15", fc="white",
                                   ec="none", alpha=0.7)
        t = ax.text(row["_cx"], row["_cy"], label, **text_kw)
        texts.append(t)

    if adjust and _HAS_ADJUST and texts:
        adjust_text(
            texts, ax=ax,
            arrowprops=dict(arrowstyle="-", color="#666666", lw=0.6),
            expand=(1.6, 1.8),
            force_text=(1.5, 2.0),
            force_points=(1.0, 1.2),
            only_move={"points": "xy", "texts": "xy"},
            ensure_inside_axes=True,
        )
