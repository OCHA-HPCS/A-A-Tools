"""COD-PS (Common Operational Dataset - Population Statistics) adjustment.

Provides official/census population figures per admin1 for calibrating
WorldPop raster estimates.  WorldPop's 1km (and even 100m) constrained
grids systematically undercount small-island nations because many
islets fall between pixels.

Algorithm  (standard dasymetric proportional fitting):
    For each admin1 unit:
        wp_raw   = WorldPop zonal sum within that admin1 boundary
        codps    = official census population for admin1
        factor   = codps / wp_raw   (clamped to [0.5, 10])
        adjusted = wp_raw * factor

This preserves WorldPop's *spatial distribution* (where people live
within the admin1) while scaling the magnitude to match official stats.

Data sources:
    - FSM 2023 Census (stats.gov.fm)
    - GUM / MNP / MHL / PLW: US Census Bureau Pacific Island Areas
    - PHL: PSA 2020 Census
    - For countries without entries, no adjustment is applied (factor=1).

Roadmap ID: II-HR4.01
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Official population by country -> admin1 name -> population
# Keys are uppercase ISO3. Admin1 names must match geoBoundaries shapeName.
# Year indicates census/estimate vintage.
# ---------------------------------------------------------------------------

_COD_PS_REGISTRY: dict[str, dict[str, Any]] = {
    "FSM": {
        "year": 2023,
        "source": "FSM 2023 Census (stats.gov.fm)",
        "total": 75_817,
        "admin1": {
            "Yap":     10_739,
            "Chuuk":   33_885,
            "Pohnpei": 26_102,
            "Kosrae":   5_092,
        },
    },
    "GUM": {
        "year": 2020,
        "source": "US Census Bureau 2020 Decennial - Guam",
        "total": 153_836,
        "admin1": {
            "Guam": 153_836,
        },
    },
    "MNP": {
        "year": 2020,
        "source": "US Census Bureau 2020 Decennial - CNMI",
        "total": 47_329,
        "admin1": {
            "Northern Islands": 7,
            "Saipan":  43_385,
            "Tinian":   2_044,
            "Rota":     1_893,
        },
    },
    "MHL": {
        "year": 2021,
        "source": "RMI 2021 Census",
        "total": 42_050,
        "admin1": {
            "Majuro":     27_797,
            "Kwajalein":   9_614,
        },
    },
    "PLW": {
        "year": 2020,
        "source": "Palau 2020 Census",
        "total": 17_957,
        "admin1": {
            "Koror": 11_754,
        },
    },
}

# Minimum and maximum scale factors to prevent extreme corrections
_FACTOR_MIN = 0.5
_FACTOR_MAX = 10.0


def get_codps(iso3: str) -> dict[str, Any] | None:
    """Return COD-PS entry for a country, or None if not available."""
    return _COD_PS_REGISTRY.get(iso3.upper())


def list_countries() -> list[str]:
    """Return list of ISO3 codes with COD-PS data."""
    return list(_COD_PS_REGISTRY.keys())


def compute_scale_factors(
    iso3: str,
    worldpop_by_admin1: dict[str, float],
) -> dict[str, float]:
    """Compute per-admin1 scale factors from COD-PS vs WorldPop raw sums.

    Args:
        iso3: Country ISO3 code.
        worldpop_by_admin1: Dict mapping admin1 name -> raw WorldPop
            zonal population sum within that admin1 boundary.

    Returns:
        Dict mapping admin1 name -> scale factor (1.0 if no COD-PS data
        or if WorldPop sum is zero for that unit).
    """
    codps = get_codps(iso3)
    if codps is None:
        return {name: 1.0 for name in worldpop_by_admin1}

    official = codps["admin1"]
    factors: dict[str, float] = {}

    for name, wp_pop in worldpop_by_admin1.items():
        # Try exact match first, then case-insensitive
        cod_pop = official.get(name)
        if cod_pop is None:
            for k, v in official.items():
                if k.lower() == name.lower():
                    cod_pop = v
                    break

        if cod_pop is None or wp_pop <= 0:
            factors[name] = 1.0
            continue

        raw_factor = cod_pop / wp_pop
        clamped = max(_FACTOR_MIN, min(_FACTOR_MAX, raw_factor))
        if abs(raw_factor - clamped) > 0.01:
            logger.warning(
                "COD-PS factor clamped for %s/%s: %.3f -> %.3f "
                "(COD-PS=%d, WorldPop=%d)",
                iso3, name, raw_factor, clamped, cod_pop, int(wp_pop),
            )
        factors[name] = clamped

    logger.info(
        "COD-PS scale factors for %s: %s",
        iso3,
        {k: round(v, 3) for k, v in factors.items()},
    )
    return factors


def adjust_population(
    raw_pop: float,
    admin1_name: str,
    scale_factors: dict[str, float],
) -> float:
    """Apply COD-PS scale factor to a raw WorldPop population value.

    Args:
        raw_pop: Raw WorldPop zonal sum (for some geometry clipped to admin1).
        admin1_name: The admin1 unit name (must match scale_factors key).
        scale_factors: Dict from compute_scale_factors().

    Returns:
        Adjusted population value.
    """
    factor = scale_factors.get(admin1_name, 1.0)
    return raw_pop * factor
