"""COD-PS (Common Operational Dataset - Population Statistics) adjustment.

This module re-exports COD-PS logic from the production initial_impact
module. Validation code should import from here for backward compatibility,
but the canonical implementation lives in:
    scripts/initial_impact/baseline/codps_adjust.py

Roadmap ID: II-HR4.01 (dependency direction fix)
"""

from scripts.initial_impact.baseline.codps_adjust import (  # noqa: F401
    adjust_population,
    compute_scale_factors,
    get_codps,
    list_countries,
)
