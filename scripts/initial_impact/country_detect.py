"""ADM0 country detection from hazard geometry bounding box.

Provides a lightweight ISO3 lookup table for Pacific/Caribbean/Indian-Ocean
small-island and coastal countries commonly affected by tropical cyclones
and other GDACS-reported hazards. For more precise detection use shapely
intersection with actual ADM0 boundaries.

Roadmap ID: II-05.01
"""

from __future__ import annotations

from typing import Any


# Lightweight ADM0 bbox table (approximate): iso3 -> [min_lon, min_lat, max_lon, max_lat]
# Covers countries frequently affected by hazards in GDACS scope.
# Coordinates are approximate territorial extents including EEZ islands.
_ADM0_BBOX: dict[str, list[float]] = {
    # Pacific Islands
    "FSM": [137.2, 0.2, 163.5, 10.1],
    "PLW": [131.0, 2.0, 135.0, 8.2],
    "MHL": [160.8, 4.5, 172.2, 14.8],
    "GUM": [144.5, 13.2, 145.0, 13.7],
    "MNP": [144.8, 14.1, 146.1, 20.6],
    "PHL": [116.9, 4.6, 127.0, 21.2],
    "VUT": [166.5, -20.3, 170.3, -13.1],
    "FJI": [176.8, -21.0, -178.5, -12.5],
    "TON": [-176.2, -22.4, -173.7, -15.5],
    "WSM": [-173.0, -14.1, -171.4, -13.4],
    "SLB": [155.5, -12.3, 170.2, -5.0],
    "PNG": [140.8, -11.7, 160.0, -0.7],
    "TUV": [176.0, -10.8, 180.0, -5.6],
    "KIR": [-175.0, -11.5, 177.0, 5.0],
    "NRU": [166.9, -0.6, 167.0, -0.5],
    "NCL": [163.5, -23.0, 168.2, -19.1],
    "NZL": [166.0, -47.5, 179.0, -34.0],
    "AUS": [112.9, -44.0, 154.0, -10.0],
    # East/Southeast Asia
    "JPN": [122.9, 24.2, 153.0, 45.6],
    "TWN": [119.3, 21.9, 122.1, 25.4],
    "CHN": [73.5, 18.2, 135.1, 53.6],
    "VNM": [102.1, 8.4, 109.5, 23.4],
    "KHM": [102.3, 10.4, 107.6, 14.7],
    "LAO": [100.1, 13.9, 107.7, 22.5],
    "THA": [97.3, 5.6, 105.6, 20.5],
    "MMR": [92.2, 9.6, 101.2, 28.5],
    "BGD": [88.0, 20.7, 92.7, 26.6],
    "IDN": [95.0, -11.0, 141.0, 6.1],
    "MYS": [99.6, 0.8, 119.3, 7.4],
    "BRN": [114.0, 4.0, 115.4, 5.0],
    "TLS": [124.0, -9.5, 127.4, -8.1],
    # Indian Ocean
    "IND": [68.2, 6.7, 97.4, 35.5],
    "LKA": [79.6, 5.9, 81.9, 9.9],
    "MDV": [72.6, -0.7, 73.8, 7.1],
    "MDG": [43.2, -25.6, 50.5, -11.9],
    "MUS": [56.5, -20.6, 63.5, -10.3],
    "MOZ": [30.2, -26.9, 40.8, -10.5],
    "TZA": [29.3, -11.7, 40.5, -1.0],
    "KEN": [33.9, -4.7, 41.9, 5.5],
    "SOM": [40.9, -1.7, 51.4, 12.0],
    "YEM": [42.5, 12.1, 54.5, 19.0],
    "OMN": [51.8, 16.6, 59.8, 26.4],
    "PAK": [60.9, 23.7, 77.8, 37.1],
    "COM": [43.2, -12.5, 44.5, -11.3],
    "SYC": [46.2, -10.2, 56.3, -3.7],
    "MYT": [45.0, -13.0, 45.3, -12.6],
    "REU": [55.2, -21.4, 55.8, -20.9],
    # Caribbean
    "CUB": [-85.0, 19.8, -74.1, 23.3],
    "JAM": [-78.4, 17.7, -76.2, 18.6],
    "HTI": [-74.5, 18.0, -71.6, 20.1],
    "DOM": [-72.0, 17.5, -68.3, 20.0],
    "PRI": [-67.9, 17.9, -65.6, 18.5],
    "TTO": [-62.0, 10.0, -60.5, 11.4],
    "BRB": [-59.7, 13.0, -59.4, 13.3],
    "BHS": [-79.3, 20.9, -72.7, 27.3],
    "DMA": [-61.5, 15.2, -61.2, 15.7],
    "GRD": [-62.0, 11.9, -61.4, 12.3],
    "KNA": [-62.9, 17.1, -62.5, 17.4],
    "LCA": [-61.1, 13.7, -60.9, 14.1],
    "VCT": [-61.5, 12.6, -61.1, 13.4],
    "ATG": [-62.0, 16.9, -61.7, 17.7],
    "ABW": [-70.1, 12.4, -69.9, 12.6],
    "CUW": [-69.2, 12.0, -68.7, 12.4],
    "SXM": [-63.2, 18.0, -63.0, 18.1],
    "BLZ": [-89.2, 15.9, -87.5, 18.5],
    # Central/North America
    "MEX": [-117.1, 14.5, -86.7, 32.7],
    "GTM": [-92.2, 13.7, -88.2, 17.8],
    "HND": [-89.4, 13.0, -83.1, 16.5],
    "NIC": [-87.7, 10.7, -83.1, 15.0],
    "CRI": [-85.9, 8.0, -82.6, 11.2],
    "PAN": [-83.1, 7.2, -77.2, 9.6],
    "USA": [-124.7, 24.5, -66.9, 49.4],
    # Africa (Atlantic / Gulf of Guinea)
    "CPV": [-25.4, 14.8, -22.7, 17.2],
    "SEN": [-17.5, 12.3, -11.4, 16.7],
    "GMB": [-16.8, 13.0, -13.8, 13.8],
    "GNB": [-16.7, 10.9, -13.6, 12.7],
    "GIN": [-15.1, 7.2, -7.6, 12.7],
    "SLE": [-13.3, 6.9, -10.3, 10.0],
    "LBR": [-11.5, 4.3, -7.4, 8.6],
    "CIV": [-8.6, 4.4, -2.5, 10.7],
    "GHA": [-3.3, 4.7, 1.2, 11.2],
    "NGA": [2.7, 4.3, 14.7, 13.9],
    "CMR": [8.5, 1.7, 16.2, 13.1],
    "GAB": [8.7, -3.9, 14.5, 2.3],
}


def detect_countries_from_bbox(
    bbox: list[float],
    extra_iso3: list[str] | None = None,
) -> list[dict]:
    """Detect candidate ISO3 countries whose territory intersects the given bbox.

    Args:
        bbox: [min_lon, min_lat, max_lon, max_lat] of hazard geometry.
        extra_iso3: Additional ISO3 hints from event metadata.

    Returns:
        List of dicts with keys: iso3, reason (str list), overlap_type.
    """
    if not bbox or len(bbox) < 4:
        # No bbox → just use extra hints
        results = []
        for iso3 in (extra_iso3 or []):
            results.append({
                "iso3": iso3.upper(),
                "reasons": ["event_metadata"],
                "overlap_type": "metadata_hint",
            })
        return results

    b_min_lon, b_min_lat, b_max_lon, b_max_lat = bbox

    results: list[dict] = []
    seen: set[str] = set()

    for iso3, abbox in _ADM0_BBOX.items():
        a_min_lon, a_min_lat, a_max_lon, a_max_lat = abbox

        if _bbox_intersects(
            b_min_lon, b_min_lat, b_max_lon, b_max_lat,
            a_min_lon, a_min_lat, a_max_lon, a_max_lat,
        ):
            overlap = _classify_overlap(
                b_min_lon, b_min_lat, b_max_lon, b_max_lat,
                a_min_lon, a_min_lat, a_max_lon, a_max_lat,
            )
            results.append({
                "iso3": iso3,
                "reasons": ["bbox_intersection"],
                "overlap_type": overlap,
            })
            seen.add(iso3)

    # Add metadata-only hints
    for iso3 in (extra_iso3 or []):
        iso = iso3.upper()
        if iso not in seen:
            results.append({
                "iso3": iso,
                "reasons": ["event_metadata"],
                "overlap_type": "metadata_hint",
            })
            seen.add(iso)
        else:
            # Enrich existing entry with metadata reason
            for r in results:
                if r["iso3"] == iso:
                    if "event_metadata" not in r["reasons"]:
                        r["reasons"].append("event_metadata")

    return results


def _bbox_intersects(
    a_min_lon: float,
    a_min_lat: float,
    a_max_lon: float,
    a_max_lat: float,
    b_min_lon: float,
    b_min_lat: float,
    b_max_lon: float,
    b_max_lat: float,
) -> bool:
    """Check if two bounding boxes intersect (standard non-antimeridian case)."""
    if a_max_lon < b_min_lon or b_max_lon < a_min_lon:
        return False
    if a_max_lat < b_min_lat or b_max_lat < a_min_lat:
        return False
    return True


def _classify_overlap(
    h_min_lon: float,
    h_min_lat: float,
    h_max_lon: float,
    h_max_lat: float,
    c_min_lon: float,
    c_min_lat: float,
    c_max_lon: float,
    c_max_lat: float,
) -> str:
    """Classify overlap between hazard bbox and country bbox."""
    # Check if hazard fully contains country
    if h_min_lon <= c_min_lon and h_min_lat <= c_min_lat and h_max_lon >= c_max_lon and h_max_lat >= c_max_lat:
        return "country_contained"
    # Check if country fully contains hazard
    if c_min_lon <= h_min_lon and c_min_lat <= h_min_lat and c_max_lon >= h_max_lon and c_max_lat >= h_max_lat:
        return "hazard_contained"
    return "partial"
