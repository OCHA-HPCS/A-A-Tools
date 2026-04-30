"""Legend builders for Intersectoral Severity, satellite damage, and storm category."""

import matplotlib.patches as mpatches

from .core import SEVERITY_COLORS, SEVERITY_LABELS, SAT_DAMAGE_COLORS, SSHS_COLORS


def severity_legend(ax, phases=None, loc="lower left", fontsize=8, title=None):
    """Add an Intersectoral Severity legend to *ax*.

    Parameters
    ----------
    phases : iterable of int, optional
        Which phases to show (default: all present in SEVERITY_COLORS).
    """
    if phases is None:
        phases = sorted(SEVERITY_COLORS.keys())
    patches = [
        mpatches.Patch(
            facecolor=SEVERITY_COLORS[p], edgecolor="black", linewidth=0.5,
            label=SEVERITY_LABELS.get(p, f"Phase {p}"))
        for p in phases
    ]
    ax.legend(handles=patches, loc=loc, fontsize=fontsize,
              title=title or "Intersectoral Severity",
              title_fontsize=fontsize + 1, framealpha=0.9)

# Backward-compatible alias
jiaf_legend = severity_legend


def sat_damage_legend(ax, loc="lower left", fontsize=8):
    """Add a Copernicus EMS damage grade legend."""
    patches = [
        mpatches.Patch(facecolor=c, edgecolor="black", linewidth=0.5, label=g)
        for g, c in SAT_DAMAGE_COLORS.items()
    ]
    ax.legend(handles=patches, loc=loc, fontsize=fontsize,
              title="Satellite Damage Grade", title_fontsize=fontsize + 1,
              framealpha=0.9)


def sshs_legend(ax, categories=None, loc="lower left", fontsize=8):
    """Add a Saffir-Simpson Hurricane Scale legend."""
    if categories is None:
        categories = list(SSHS_COLORS.keys())
    patches = [
        mpatches.Patch(facecolor=SSHS_COLORS[c], edgecolor="black",
                       linewidth=0.5, label=c)
        for c in categories if c in SSHS_COLORS
    ]
    ax.legend(handles=patches, loc=loc, fontsize=fontsize,
              title="Storm Category", title_fontsize=fontsize + 1,
              framealpha=0.9)
