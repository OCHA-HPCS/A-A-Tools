"""Attribution, data sources, and disclaimer text blocks for maps."""

from __future__ import annotations

from datetime import date

import matplotlib.pyplot as plt


# ── Default text blocks ──────────────────────────────────────────

DEFAULT_SOURCES = (
    "Boundaries: OCHA COD-AB (HDX) · "
    "Severity: IDA (IOM/DECEM) · "
    "Satellite: Copernicus EMS © European Union · "
    "Track: JTWC via GDACS · "
    "Basemap: © OpenStreetMap contributors, Esri"
)

DEFAULT_DISCLAIMER = (
    "The designations employed and the presentation of material on this map "
    "do not imply the expression of any opinion on the part of the Secretariat "
    "of the United Nations concerning the legal status of any country."
)


def add_attribution(ax_or_fig, text: str | None = None,
                    fontsize: int = 6, loc: str = "bottom"):
    """Add small attribution text at the bottom of a figure.

    Parameters
    ----------
    ax_or_fig : Axes or Figure
    text : str, optional
        Custom text. If None a standard OCHA attribution is used.
    loc : 'bottom' | 'top'
    """
    if text is None:
        text = DEFAULT_SOURCES

    if isinstance(ax_or_fig, plt.Figure):
        y = 0.01 if loc == "bottom" else 0.99
        va = "bottom" if loc == "bottom" else "top"
        ax_or_fig.text(0.5, y, text, ha="center", va=va,
                       fontsize=fontsize, color="#666666",
                       fontfamily="sans-serif",
                       transform=ax_or_fig.transFigure)
    else:
        ax_or_fig.annotate(
            text, xy=(0.5, 0.01), xycoords="axes fraction",
            ha="center", va="bottom", fontsize=fontsize, color="#666666",
            fontfamily="sans-serif")


def add_footer(fig, sources: str | None = None,
               disclaimer: str | None = None,
               map_id: str | None = None):
    """Add a professional MapAction-style footer to the figure.

    Renders two rows:
    - Row 1 (top):  data sources (left) + map ID / date (right)
    - Row 2 (bottom): disclaimer (centre, italic)
    """
    if sources is None:
        sources = DEFAULT_SOURCES
    if disclaimer is None:
        disclaimer = DEFAULT_DISCLAIMER

    # Row 1 — data sources (left) + map ID / date (right)
    fig.text(0.02, 0.03, f"Data sources: {sources}",
             fontsize=5.5, color="#555555", fontfamily="sans-serif",
             ha="left", va="bottom", transform=fig.transFigure)

    right_text = date.today().strftime("Created: %d %b %Y")
    if map_id:
        right_text = f"{map_id}  ·  {right_text}"
    fig.text(0.98, 0.03, right_text,
             fontsize=5.5, color="#555555", fontfamily="sans-serif",
             ha="right", va="bottom", transform=fig.transFigure)

    # Row 2 — disclaimer (below sources)
    fig.text(0.50, 0.01, disclaimer,
             fontsize=4.5, color="#888888", fontfamily="sans-serif",
             fontstyle="italic", ha="center", va="bottom",
             transform=fig.transFigure)
