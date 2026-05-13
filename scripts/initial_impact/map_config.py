"""Map configuration and style profiles for Initial Impact maps.

Centralizes basemap providers, figure sizes, DPI, color schemes, and
per-product rendering options. All map generators read from these
profiles so that style changes propagate to every product.

Roadmap ID: II-12.01
"""

from __future__ import annotations

from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Saffir-Simpson Hurricane Scale colours (reuse mapping.core values)
# ---------------------------------------------------------------------------

SSHS_COLORS = {
    "TD":  "#5B9BD5",
    "TS":  "#70AD47",
    "C1":  "#FFFF00",
    "C2":  "#FFC000",
    "C3":  "#FF6600",
    "C4":  "#FF0000",
    "C5":  "#CC00CC",
    "EX":  "#A0A0A0",
}

SSHS_LABELS = {
    "TD": "Tropical Depression",
    "TS": "Tropical Storm",
    "C1": "Category 1",
    "C2": "Category 2",
    "C3": "Category 3",
    "C4": "Category 4",
    "C5": "Category 5",
    "EX": "Extratropical",
}


def wind_kt_to_category(kt: float) -> str:
    """Convert sustained wind speed (knots) to Saffir-Simpson category."""
    if kt >= 137:
        return "C5"
    elif kt >= 113:
        return "C4"
    elif kt >= 96:
        return "C3"
    elif kt >= 83:
        return "C2"
    elif kt >= 64:
        return "C1"
    elif kt >= 34:
        return "TS"
    else:
        return "TD"


# ---------------------------------------------------------------------------
# Wind band colours (for radii and admin fill)
# ---------------------------------------------------------------------------

BAND_COLORS = {
    "wind_64kt": {"fill": "#d73027", "edge": "#a50026", "alpha": 0.35, "label": "≥64 kt (Hurricane)"},
    "wind_50kt": {"fill": "#fc8d59", "edge": "#d73027", "alpha": 0.30, "label": "≥50 kt (Storm)"},
    "wind_34kt": {"fill": "#fee08b", "edge": "#fc8d59", "alpha": 0.25, "label": "≥34 kt (Gale)"},
}

ADMIN_BAND_FILL = {
    "wind_64kt": "#d73027",
    "wind_50kt": "#fc8d59",
    "wind_34kt": "#fee090",
}

# ---------------------------------------------------------------------------
# Population choropleth colour ramp
# ---------------------------------------------------------------------------

POP_CHOROPLETH_BINS = [0, 100, 500, 1000, 5000, 10000, 50000, float("inf")]
POP_CHOROPLETH_COLORS = [
    "#f7fbff",  # 0-100
    "#deebf7",  # 100-500
    "#c6dbef",  # 500-1000
    "#9ecae1",  # 1000-5000
    "#6baed6",  # 5000-10000
    "#3182bd",  # 10000-50000
    "#08519c",  # 50000+
]
POP_CHOROPLETH_LABELS = [
    "0–100", "100–500", "500–1,000", "1,000–5,000",
    "5,000–10,000", "10,000–50,000", "50,000+",
]

# ---------------------------------------------------------------------------
# Confidence colours
# ---------------------------------------------------------------------------

CONFIDENCE_COLORS = {
    "high": "#2ca02c",
    "medium": "#ff7f0e",
    "low": "#d62728",
    "unknown": "#cccccc",
}

# ---------------------------------------------------------------------------
# Basemap provider aliases
# ---------------------------------------------------------------------------

BASEMAP_PROVIDERS = {
    "ocean": "Esri.OceanBasemap",
    "imagery": "Esri.WorldImagery",
    "terrain": "Esri.WorldShadedRelief",
    "topo": "Esri.WorldTopoMap",
    "gray": "Esri.WorldGrayCanvas",
    "natgeo": "Esri.NatGeoWorldMap",
    "positron": "CartoDB.Positron",
    "dark": "CartoDB.DarkMatter",
    "hot": "OpenStreetMap.HOT",
}

# ---------------------------------------------------------------------------
# Map profile definitions
# ---------------------------------------------------------------------------


@dataclass
class MapProfile:
    """Configuration for a single map product."""

    product_id: str
    filename: str
    title_template: str
    basemap: str = "Esri.OceanBasemap"
    basemap_alpha: float = 0.35
    figsize: tuple[int, int] = (12, 9)
    dpi: int = 300
    include_track: bool = False
    include_wind_radii: bool = False
    include_admin_fill: bool = False
    include_admin_labels: bool = False
    include_infrastructure_points: bool = False
    include_inset: bool = False
    include_scale_bar: bool = True
    include_north_arrow: bool = True
    include_attribution: bool = True
    admin_color_by: str = "max_band"      # max_band | population_total | confidence
    track_color_by: str = "saffir_simpson"
    include_date_labels: bool = False
    include_peak_marker: bool = False


MAP_PROFILES: dict[str, MapProfile] = {
    "overview": MapProfile(
        product_id="M01",
        filename="initial_impact_overview.png",
        title_template="Initial Impact Overview — {event_name}",
        basemap="Esri.OceanBasemap",
        basemap_alpha=0.35,
        figsize=(12, 9),
        include_track=True,
        include_wind_radii=True,
        include_admin_fill=True,
        include_admin_labels=True,
        include_inset=True,
    ),
    "exposure": MapProfile(
        product_id="M02",
        filename="initial_impact_exposure.png",
        title_template="Population Exposure — {event_name}",
        basemap="Esri.OceanBasemap",
        basemap_alpha=0.30,
        figsize=(12, 9),
        include_wind_radii=True,
        include_admin_fill=True,
        include_admin_labels=True,
        admin_color_by="population_total",
    ),
    "track": MapProfile(
        product_id="M03",
        filename="initial_impact_track.png",
        title_template="Tropical Cyclone Track — {event_name}",
        basemap="Esri.WorldGrayCanvas",
        basemap_alpha=0.40,
        figsize=(14, 8),
        include_track=True,
        include_wind_radii=True,
        track_color_by="saffir_simpson",
        include_date_labels=True,
        include_peak_marker=True,
    ),
    "infrastructure": MapProfile(
        product_id="M04",
        filename="initial_impact_infrastructure.png",
        title_template="Infrastructure Exposure — {event_name}",
        basemap="Esri.WorldTopoMap",
        basemap_alpha=0.30,
        figsize=(12, 9),
        include_admin_fill=True,
        include_infrastructure_points=True,
    ),
    "confidence": MapProfile(
        product_id="M05",
        filename="initial_impact_confidence.png",
        title_template="Confidence & Data Gaps — {event_name}",
        basemap="CartoDB.Positron",
        basemap_alpha=0.40,
        figsize=(12, 9),
        include_admin_fill=True,
        include_admin_labels=True,
        admin_color_by="confidence",
    ),
}


def get_profile(name: str) -> MapProfile:
    """Get a map profile by name, raising KeyError if unknown."""
    return MAP_PROFILES[name]


def resolve_basemap(name_or_alias: str) -> str:
    """Resolve a basemap alias or return the name unchanged."""
    return BASEMAP_PROVIDERS.get(name_or_alias, name_or_alias)
