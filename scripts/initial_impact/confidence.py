"""Confidence and data-gap scoring for initial impact estimates.

Scores each impact estimate based on evidence quality — NOT humanitarian
severity. Factors include population data recency, hazard geometry type,
admin boundary source, infrastructure availability, and COD-PS adjustment.

Roadmap IDs: II-09.02, II-HR4.02
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .overlay import ExposureRecord, BAND_PRIORITY
from .population import PopulationExposure
from .infrastructure import InfraExposure
from .schemas import DataGap, EvidenceMetadata, SourceDisagreementState

logger = logging.getLogger(__name__)


@dataclass
class ConfidenceResult:
    """Confidence assessment for an event impact estimate."""

    overall: str = "low"  # low | medium | high
    score: float = 0.0  # 0.0 to 1.0
    factors: dict[str, dict[str, Any]] = field(default_factory=dict)
    data_gaps: list[str] = field(default_factory=list)
    structured_gaps: list[dict] = field(default_factory=list)
    source_disagreement: str = "unknown"  # low | medium | high | unknown | no_external_estimate
    evidence: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        result = {
            "overall_confidence": self.overall,
            "confidence_score": round(self.score, 2),
            "factors": self.factors,
            "data_gaps": self.data_gaps,
            "source_disagreement": self.source_disagreement,
        }
        if self.structured_gaps:
            result["structured_data_gaps"] = self.structured_gaps
        if self.evidence:
            result["evidence"] = self.evidence
        return result


# Factor weights (sum to 1.0)
_WEIGHTS = {
    "geometry_type": 0.25,
    "population_data": 0.25,
    "admin_boundaries": 0.20,
    "infrastructure": 0.15,
    "codps_adjustment": 0.15,
}


def compute_confidence(
    exposure_records: list[ExposureRecord],
    pop_results: list[PopulationExposure] | None = None,
    infra_results: list[InfraExposure] | None = None,
    geometry_mode: str = "unknown",
    has_codps: bool = False,
    comparison_ratio: float | None = None,
    evidence: EvidenceMetadata | None = None,
) -> ConfidenceResult:
    """Compute confidence score for an initial impact estimate.

    Args:
        exposure_records: Overlay exposure records.
        pop_results: Population exposure results (None = missing).
        infra_results: Infrastructure exposure results (None = missing).
        geometry_mode: "observed", "best_track", "forecast", or "unknown".
            Overridden by evidence.geometry_type if evidence is provided.
        has_codps: Whether COD-PS dasymetric adjustment was applied.
            Overridden by evidence.codps_applied if evidence is provided.
        comparison_ratio: AA/GDACS ratio if available.
            Overridden by evidence.comparison_ratio if evidence is provided.
        evidence: Explicit evidence metadata (II-HR4.02). When provided,
            overrides the boolean flags above for more accurate scoring.

    Returns:
        ConfidenceResult with overall level, score, factors, and gaps.
    """
    # Use evidence metadata when available (HR4.02)
    if evidence:
        geometry_mode = evidence.geometry_type or geometry_mode
        has_codps = evidence.codps_applied
        if evidence.comparison_ratio is not None:
            comparison_ratio = evidence.comparison_ratio

    factors: dict[str, dict[str, Any]] = {}
    gaps: list[str] = []
    structured_gaps: list[dict] = []

    # 1. Geometry type factor
    geom_scores = {"observed": 1.0, "best_track": 0.9, "forecast": 0.5, "unknown": 0.3}
    geom_score = geom_scores.get(geometry_mode, 0.3)
    factors["geometry_type"] = {
        "mode": geometry_mode,
        "score": geom_score,
        "weight": _WEIGHTS["geometry_type"],
    }
    if evidence:
        factors["geometry_type"]["source"] = evidence.geometry_source
    if geometry_mode == "forecast":
        gap_msg = "Forecast-only geometry — positions and intensities may change"
        gaps.append(gap_msg)
        structured_gaps.append(DataGap(
            source="hazard_geometry", status="forecast_only",
            message=gap_msg, confidence_penalty=0.15,
        ).to_dict())
    elif geometry_mode == "unknown":
        gap_msg = "Geometry source type unknown"
        gaps.append(gap_msg)
        structured_gaps.append(DataGap(
            source="hazard_geometry", status="unknown",
            message=gap_msg, confidence_penalty=0.10,
        ).to_dict())

    # 2. Population data factor
    pop_score = 0.0
    pop_info: dict[str, Any] = {"available": False}
    if pop_results:
        has_pop = any(sum(p.population_by_band.values()) > 0 for p in pop_results)
        if has_pop:
            pop_score = 0.8
            pop_info["available"] = True
            # Check year recency — prefer evidence metadata
            years = [p.raster_year for p in pop_results if p.raster_year > 0]
            if evidence and evidence.worldpop_year:
                years = [evidence.worldpop_year]
            if years:
                latest = max(years)
                pop_info["latest_year"] = latest
                if latest >= 2024:
                    pop_score = 1.0
                elif latest >= 2020:
                    pop_score = 0.8
                else:
                    pop_score = 0.6
                    gap_msg = f"Population data from {latest} — may be outdated"
                    gaps.append(gap_msg)
                    structured_gaps.append(DataGap(
                        source="worldpop", status="stale",
                        message=gap_msg, confidence_penalty=0.05,
                    ).to_dict())
            if evidence and evidence.worldpop_resolution:
                pop_info["resolution"] = evidence.worldpop_resolution
            # Check coverage
            countries_with_pop = {p.iso3 for p in pop_results if sum(p.population_by_band.values()) > 0}
            countries_total = {r.iso3 for r in exposure_records}
            missing_pop = countries_total - countries_with_pop
            if missing_pop:
                pop_score *= 0.7
                gap_msg = f"No population raster for: {', '.join(sorted(missing_pop))}"
                gaps.append(gap_msg)
                for iso3 in sorted(missing_pop):
                    structured_gaps.append(DataGap(
                        source="worldpop", status="unavailable",
                        message=f"No WorldPop raster available for {iso3}",
                        iso3=iso3, confidence_penalty=0.10,
                    ).to_dict())
                pop_info["missing_countries"] = sorted(missing_pop)
        else:
            gaps.append("Population rasters loaded but returned zero values")
    else:
        gap_msg = "No population data — exposure is area-only"
        gaps.append(gap_msg)
        structured_gaps.append(DataGap(
            source="worldpop", status="unavailable",
            message=gap_msg, confidence_penalty=0.25,
        ).to_dict())

    factors["population_data"] = {
        "score": pop_score,
        "weight": _WEIGHTS["population_data"],
        **pop_info,
    }

    # 3. Admin boundaries factor
    admin_score = 0.0
    admin_info: dict[str, Any] = {}
    countries_in_records = {r.iso3 for r in exposure_records}
    has_admin = len(exposure_records) > 0 and any(r.admin_pcode for r in exposure_records)
    if has_admin:
        admin_score = 0.8
        admin_info["source"] = evidence.cod_ab_source if evidence and evidence.cod_ab_source else "cod-ab"
        if evidence and evidence.cod_ab_level:
            admin_info["level"] = evidence.cod_ab_level
        # Check for pcode completeness
        missing_pcode = [r for r in exposure_records if not r.admin_pcode]
        if missing_pcode:
            admin_score = 0.6
            gaps.append(f"{len(missing_pcode)} admin units missing pcodes")
        else:
            admin_score = 1.0
    else:
        if exposure_records:
            admin_score = 0.4
            admin_info["source"] = "geoboundaries_or_fallback"
            gap_msg = "Admin boundaries may be from fallback source (not COD-AB)"
            gaps.append(gap_msg)
            structured_gaps.append(DataGap(
                source="cod_ab", status="unavailable",
                message=gap_msg, confidence_penalty=0.10,
                fallback_used="geoboundaries",
            ).to_dict())
        else:
            gap_msg = "No admin boundary data available"
            gaps.append(gap_msg)
            structured_gaps.append(DataGap(
                source="cod_ab", status="unavailable",
                message=gap_msg, confidence_penalty=0.20,
            ).to_dict())

    factors["admin_boundaries"] = {
        "score": admin_score,
        "weight": _WEIGHTS["admin_boundaries"],
        **admin_info,
    }

    # 4. Infrastructure factor
    infra_score = 0.0
    infra_info: dict[str, Any] = {"available": False}
    if infra_results:
        has_infra = any(
            i.total_facilities or i.total_road_km > 0
            for i in infra_results
        )
        if has_infra:
            infra_score = 0.8
            infra_info["available"] = True
            if evidence and evidence.infrastructure_source:
                infra_info["source"] = evidence.infrastructure_source
            if evidence and evidence.infrastructure_layers:
                infra_info["layers"] = evidence.infrastructure_layers
            else:
                # Detect from results
                layers_present = set()
                for i in infra_results:
                    for layer, count in (i.total_facilities or {}).items():
                        if count > 0:
                            layers_present.add(layer)
                    if i.total_road_km > 0:
                        layers_present.add("roads")
                infra_info["layers"] = sorted(layers_present)
            if len(infra_info.get("layers", [])) >= 3:
                infra_score = 1.0
        else:
            gaps.append("Infrastructure data loaded but no features found in affected area")
    else:
        gap_msg = "No infrastructure exposure data"
        gaps.append(gap_msg)
        # Determine status from evidence
        infra_status = "unavailable"
        if evidence and evidence.infrastructure_source is None:
            infra_status = "unavailable"
        structured_gaps.append(DataGap(
            source="osm", status=infra_status,
            message=gap_msg, confidence_penalty=0.10,
        ).to_dict())

    factors["infrastructure"] = {
        "score": infra_score,
        "weight": _WEIGHTS["infrastructure"],
        **infra_info,
    }

    # 5. COD-PS adjustment factor
    codps_score = 0.5  # neutral baseline
    codps_info: dict[str, Any] = {"applied": has_codps}
    if has_codps:
        codps_score = 1.0
        codps_info["note"] = "Census-calibrated dasymetric adjustment applied"
        if evidence and evidence.codps_countries:
            codps_info["countries_applied"] = evidence.codps_countries
    else:
        # Not a hard gap — many countries don't need it
        sids_in_event = countries_in_records & {
            "FSM", "MHL", "PLW", "GUM", "MNP", "KIR", "TUV",
            "NRU", "TON", "WSM", "SLB", "VUT", "FJI",
        }
        if sids_in_event:
            codps_score = 0.3
            gap_msg = (
                f"SIDS countries without COD-PS adjustment: {', '.join(sorted(sids_in_event))} "
                "— population may be undercounted"
            )
            gaps.append(gap_msg)
            structured_gaps.append(DataGap(
                source="cod_ps", status="unavailable",
                message=gap_msg, confidence_penalty=0.15,
                fallback_used="worldpop_raw",
            ).to_dict())
        else:
            codps_score = 0.7  # OK for non-SIDS

    factors["codps_adjustment"] = {
        "score": codps_score,
        "weight": _WEIGHTS["codps_adjustment"],
        **codps_info,
    }

    # Compute weighted score
    total = sum(
        factors[k]["score"] * factors[k]["weight"]
        for k in _WEIGHTS
    )

    # Source disagreement — use evidence state model if available (HR4.02)
    disagreement = "unknown"
    if evidence and evidence.source_disagreement != "unknown":
        disagreement = evidence.source_disagreement
        if evidence.chd_status == "no_external_estimate":
            disagreement = SourceDisagreementState.NO_EXTERNAL_ESTIMATE.value
    elif comparison_ratio is not None:
        if 0.7 <= comparison_ratio <= 1.5:
            disagreement = "low"
        elif 0.4 <= comparison_ratio <= 2.5:
            disagreement = "medium"
        else:
            disagreement = "high"
            gaps.append(
                f"High source disagreement: AA/GDACS ratio = {comparison_ratio:.2f}"
            )

    # Include evidence-reported data gaps
    if evidence and evidence.data_gaps:
        for eg in evidence.data_gaps:
            if eg not in structured_gaps:
                structured_gaps.append(eg)

    # Map score to level
    if total >= 0.80:
        level = "high"
    elif total >= 0.45:
        level = "medium"
    else:
        level = "low"

    return ConfidenceResult(
        overall=level,
        score=total,
        factors=factors,
        data_gaps=gaps,
        structured_gaps=structured_gaps,
        source_disagreement=disagreement,
        evidence=evidence.to_dict() if evidence else {},
    )
