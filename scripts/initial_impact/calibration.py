"""Confidence calibration from historical event data.

Analyzes ratios between A&A initial impact estimates and GDACS
impact estimates across historical events to derive a calibration
factor. The factor adjusts confidence bands so future estimates
are GDACS-comparable.

Uses the geometric mean of AA/GDACS ratios, consistent with the
approach in scripts/validation/compare.py.

Roadmap ID: II-10.03
"""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import EVENTS_DIR, event_impact_dir
from .schemas import _write_json, _read_json

logger = logging.getLogger(__name__)

HISTORICAL_DIR = EVENTS_DIR / "_historical"
MIN_EVENTS_FOR_CALIBRATION = 3


@dataclass
class CalibrationResult:
    """Result of historical calibration analysis."""

    calibration_factor: float = 1.0
    geometric_mean_ratio: float = 1.0
    event_count: int = 0
    ratios: list[float] = field(default_factory=list)
    note: str = "Insufficient data for calibration"
    category_factors: dict[str, float] = field(default_factory=dict)
    generated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "calibration_factor": self.calibration_factor,
            "geometric_mean_ratio": round(self.geometric_mean_ratio, 3),
            "event_count": self.event_count,
            "ratios": [round(r, 3) for r in self.ratios],
            "note": self.note,
            "category_factors": {
                k: round(v, 3) for k, v in self.category_factors.items()
            },
            "generated_at": self.generated_at,
        }


def compute_calibration(
    historical_dir: Path | None = None,
) -> CalibrationResult:
    """Compute calibration factor from historical event comparisons.

    Loads historical_events.json, finds events that have both AA
    and GDACS population estimates, computes the geometric mean
    of their ratios, and derives a calibration factor.

    Args:
        historical_dir: Override historical data directory.

    Returns:
        CalibrationResult with factor and metadata.
    """
    hist_dir = historical_dir or HISTORICAL_DIR
    index_path = hist_dir / "historical_events.json"

    if not index_path.exists():
        logger.warning("No historical_events.json at %s", index_path)
        return CalibrationResult(
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    index = _read_json(index_path)
    events = index.get("events", [])
    logger.info("Loaded %d historical events", len(events))

    # Collect AA/GDACS ratios from per-event comparison files
    ratios: list[float] = []
    sids_ratios: list[float] = []
    large_ratios: list[float] = []

    sids_codes = {
        "FSM", "MHL", "PLW", "GUM", "MNP", "KIR", "TUV",
        "NRU", "TON", "WSM", "SLB", "VUT", "FJI",
    }

    for evt in events:
        event_id = str(evt.get("event_id", ""))
        if not event_id:
            continue

        # Try to load source_comparison.json from the event directory
        comp_path = hist_dir / event_id / "source_comparison.json"
        if not comp_path.exists():
            # Also check impact dir pattern
            slug = evt.get("slug", "")
            if slug:
                comp_path = event_impact_dir(slug) / "source_comparison.json"

        if not comp_path.exists():
            continue

        try:
            comp = _read_json(comp_path)
        except Exception as e:
            logger.debug("Skip comparison %s: %s", comp_path, e)
            continue

        ratio = comp.get("ratio_aa_to_gdacs", 0.0)
        if ratio <= 0:
            continue

        ratios.append(ratio)

        # Categorize by affected countries
        iso3_list = evt.get("iso3_list", evt.get("countries", []))
        if isinstance(iso3_list, str):
            iso3_list = [iso3_list]
        is_sids = any(c.upper() in sids_codes for c in iso3_list)
        if is_sids:
            sids_ratios.append(ratio)
        else:
            large_ratios.append(ratio)

    # Compute overall calibration factor
    result = CalibrationResult(
        event_count=len(ratios),
        ratios=ratios,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )

    if len(ratios) >= MIN_EVENTS_FOR_CALIBRATION:
        geo_mean = _geometric_mean(ratios)
        factor = round(1.0 / geo_mean, 3) if geo_mean > 0 else 1.0
        result.calibration_factor = factor
        result.geometric_mean_ratio = geo_mean
        result.note = (
            f"Based on {len(ratios)} events. "
            f"AA/GDACS geometric mean ratio = {round(geo_mean, 3)}. "
            f"Apply calibration_factor to AA estimates for GDACS-comparable values."
        )
    else:
        result.note = (
            f"Only {len(ratios)} events with both estimates "
            f"(need {MIN_EVENTS_FOR_CALIBRATION}). Using factor=1.0."
        )

    # Category-specific factors
    if len(sids_ratios) >= MIN_EVENTS_FOR_CALIBRATION:
        result.category_factors["sids"] = round(
            1.0 / _geometric_mean(sids_ratios), 3
        )
    if len(large_ratios) >= MIN_EVENTS_FOR_CALIBRATION:
        result.category_factors["non_sids"] = round(
            1.0 / _geometric_mean(large_ratios), 3
        )

    logger.info(
        "Calibration: factor=%.3f from %d events",
        result.calibration_factor, result.event_count,
    )
    return result


def write_calibration(
    result: CalibrationResult,
    output_dir: Path | None = None,
) -> Path:
    """Write calibration result to JSON.

    Args:
        result: CalibrationResult to persist.
        output_dir: Override output directory. Default: data/events/_historical/.

    Returns:
        Path to written calibration.json.
    """
    out_dir = output_dir or HISTORICAL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "calibration.json"
    _write_json(result.to_dict(), out_path)
    logger.info("Wrote calibration.json to %s", out_path)
    return out_path


def load_calibration(
    calibration_dir: Path | None = None,
) -> CalibrationResult | None:
    """Load existing calibration from disk.

    Args:
        calibration_dir: Directory containing calibration.json.

    Returns:
        CalibrationResult or None if not found.
    """
    cal_dir = calibration_dir or HISTORICAL_DIR
    cal_path = cal_dir / "calibration.json"
    if not cal_path.exists():
        return None

    data = _read_json(cal_path)
    return CalibrationResult(
        calibration_factor=data.get("calibration_factor", 1.0),
        geometric_mean_ratio=data.get("geometric_mean_ratio", 1.0),
        event_count=data.get("event_count", 0),
        ratios=data.get("ratios", []),
        note=data.get("note", ""),
        category_factors=data.get("category_factors", {}),
        generated_at=data.get("generated_at", ""),
    )


def apply_calibration_to_confidence(
    confidence_score: float,
    calibration_factor: float,
    comparison_ratio: float | None = None,
) -> float:
    """Adjust confidence score using calibration data.

    If calibration shows systematic bias (factor far from 1.0),
    reduce confidence to reflect that the model has known estimation drift.

    Args:
        confidence_score: Raw weighted confidence score (0-1).
        calibration_factor: From CalibrationResult.
        comparison_ratio: AA/GDACS ratio for this event (if available).

    Returns:
        Adjusted confidence score (0-1).
    """
    if calibration_factor == 1.0:
        return confidence_score

    # Deviation from perfect calibration (factor=1.0)
    deviation = abs(1.0 - calibration_factor)

    # Penalty: larger deviation → larger confidence reduction
    # Max penalty: 0.15 (when deviation ≥ 0.5, i.e., factor ≤ 0.5 or ≥ 1.5)
    penalty = min(deviation * 0.3, 0.15)

    adjusted = max(0.0, confidence_score - penalty)

    logger.debug(
        "Calibration adjustment: %.2f → %.2f (factor=%.3f, penalty=%.3f)",
        confidence_score, adjusted, calibration_factor, penalty,
    )
    return adjusted


def _geometric_mean(values: list[float]) -> float:
    """Compute geometric mean of positive values."""
    positive = [v for v in values if v > 0]
    if not positive:
        return 1.0
    log_sum = sum(math.log(v) for v in positive)
    return math.exp(log_sum / len(positive))
