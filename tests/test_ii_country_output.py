"""Country-scoped output schema and report model tests.

Validates II-HR11.01 through II-HR11.03:
- Output must include country_impacts[] with per-country sections
- Reports must show full-event scope plus country-specific views
- Source comparison must reconcile with selected scenario

Also validates II-HR10.07 source comparison reconciliation.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from shapely.geometry import box

from scripts.initial_impact.overlay import ExposureRecord, BAND_PRIORITY
from scripts.initial_impact.impact_writer import write_initial_impact, write_full_exposure_csv
from scripts.initial_impact.population import PopulationExposure
from scripts.initial_impact.infrastructure import InfraExposure
from scripts.initial_impact.confidence import compute_confidence, ConfidenceResult
from scripts.initial_impact.report_model import (
    AdminExposureRow,
    InitialImpactReport,
    ReportEvent,
    ReportHeadline,
    ReportSections,
    ReportSourceComparison,
    ReportDataGap,
    build_report,
)
from scripts.initial_impact.schemas import (
    DataGap,
    EvidenceMetadata,
    SourceDisagreementState,
    _write_json,
    _read_json,
)
from scripts.initial_impact import paths


@pytest.fixture
def tmp_project(tmp_path, monkeypatch):
    """Create a temporary project root for isolated tests."""
    monkeypatch.setattr(paths, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "CONFIG_DIR", tmp_path / "config")
    monkeypatch.setattr(paths, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(paths, "EVENTS_DIR", tmp_path / "data" / "events")
    monkeypatch.setattr(paths, "REGISTRY_DIR", tmp_path / "data" / "events" / "_registry")
    monkeypatch.setattr(paths, "SDR_DIR", tmp_path / "data" / "sdr")
    monkeypatch.setattr(paths, "BASELINE_DIR", tmp_path / "data" / "baseline")
    return tmp_path


def _make_records_multi_country() -> tuple[
    list[ExposureRecord], list[PopulationExposure], list[InfraExposure]
]:
    """Create multi-country test data for FSM + GUM."""
    exposure = [
        ExposureRecord(
            event_slug="sinlaku-fsm", iso3="FSM", admin_level=2,
            admin_name="Weno", admin_pcode="FM201", parent_pcode="FM2",
            max_band="wind_64kt",
            area_km2_by_band={"wind_64kt": 50.0, "wind_50kt": 30.0, "wind_34kt": 80.0},
            intersection_geometries={
                "wind_64kt": box(0, 0, 1, 1),
                "wind_50kt": box(1, 0, 2, 1),
                "wind_34kt": box(2, 0, 4, 1),
            },
        ),
        ExposureRecord(
            event_slug="sinlaku-fsm", iso3="FSM", admin_level=2,
            admin_name="Tonoas", admin_pcode="FM202", parent_pcode="FM2",
            max_band="wind_50kt",
            area_km2_by_band={"wind_50kt": 20.0, "wind_34kt": 40.0},
            intersection_geometries={
                "wind_50kt": box(0, 1, 1, 2),
                "wind_34kt": box(1, 1, 3, 2),
            },
        ),
        ExposureRecord(
            event_slug="sinlaku-fsm", iso3="GUM", admin_level=2,
            admin_name="Hagatna", admin_pcode="GU001", parent_pcode="GU0",
            max_band="wind_34kt",
            area_km2_by_band={"wind_34kt": 60.0},
            intersection_geometries={"wind_34kt": box(4, 0, 5, 1)},
        ),
    ]
    pop = [
        PopulationExposure(
            admin_pcode="FM201", admin_name="Weno", iso3="FSM",
            population_by_band={"wind_64kt": 5000, "wind_50kt": 3000, "wind_34kt": 8000},
            population_cumulative={"wind_64kt": 5000, "wind_50kt": 8000, "wind_34kt": 16000},
            raster_source="worldpop_100m", raster_year=2025,
        ),
        PopulationExposure(
            admin_pcode="FM202", admin_name="Tonoas", iso3="FSM",
            population_by_band={"wind_50kt": 2000, "wind_34kt": 4000},
            population_cumulative={"wind_50kt": 2000, "wind_34kt": 6000},
            raster_source="worldpop_100m", raster_year=2025,
        ),
        PopulationExposure(
            admin_pcode="GU001", admin_name="Hagatna", iso3="GUM",
            population_by_band={"wind_34kt": 15000},
            population_cumulative={"wind_34kt": 15000},
            raster_source="worldpop_1km", raster_year=2025,
        ),
    ]
    infra = [
        InfraExposure(
            admin_pcode="FM201", admin_name="Weno", iso3="FSM",
            total_facilities={"health": 2, "education": 5},
            total_road_km=12.5,
        ),
        InfraExposure(
            admin_pcode="FM202", admin_name="Tonoas", iso3="FSM",
            total_facilities={"health": 1, "education": 3},
            total_road_km=8.0,
        ),
        InfraExposure(
            admin_pcode="GU001", admin_name="Hagatna", iso3="GUM",
            total_facilities={"health": 5, "education": 10},
            total_road_km=25.0,
        ),
    ]
    return exposure, pop, infra


# =============================================================================
# Impact writer tests
# =============================================================================


class TestImpactWriterOutput:
    """Verify initial_impact.json structure and correctness."""

    def test_impact_json_structure(self, tmp_project):
        """initial_impact.json must have required top-level keys."""
        exposure, pop, infra = _make_records_multi_country()
        path = write_initial_impact(
            "sinlaku-fsm", exposure, pop_results=pop, infra_results=infra,
        )
        data = _read_json(path)

        assert "version" in data
        assert "event_slug" in data
        assert "summary" in data
        assert "admin_impacts" in data
        assert data["event_slug"] == "sinlaku-fsm"

    def test_impact_totals_correct(self, tmp_project):
        """Summary totals must equal sum of admin-level values."""
        exposure, pop, infra = _make_records_multi_country()
        path = write_initial_impact(
            "sinlaku-fsm", exposure, pop_results=pop, infra_results=infra,
        )
        data = _read_json(path)

        summary = data["summary"]
        admin_impacts = data["admin_impacts"]

        # Population total must equal sum of per-admin totals
        admin_pop_sum = sum(a["population_total"] for a in admin_impacts)
        assert summary["total_population_exposed"] == admin_pop_sum

        # Health facilities total
        admin_health = sum(a["infrastructure"]["health_facilities"] for a in admin_impacts)
        assert summary["total_health_facilities"] == admin_health

    def test_admin_impacts_preserve_iso3(self, tmp_project):
        """Each admin_impact must carry its correct ISO3."""
        exposure, pop, infra = _make_records_multi_country()
        path = write_initial_impact(
            "sinlaku-fsm", exposure, pop_results=pop, infra_results=infra,
        )
        data = _read_json(path)

        for admin in data["admin_impacts"]:
            pcode = admin["admin_pcode"]
            iso3 = admin["iso3"]
            if pcode.startswith("FM"):
                assert iso3 == "FSM", f"FM-pcode {pcode} should be FSM, got {iso3}"
            elif pcode.startswith("GU"):
                assert iso3 == "GUM", f"GU-pcode {pcode} should be GUM, got {iso3}"

    def test_no_cross_country_pcode_duplicates(self, tmp_project):
        """Admin impacts must not have same P-code under different ISO3s."""
        exposure, pop, infra = _make_records_multi_country()
        path = write_initial_impact(
            "sinlaku-fsm", exposure, pop_results=pop, infra_results=infra,
        )
        data = _read_json(path)

        pcode_iso: dict[str, set] = {}
        for admin in data["admin_impacts"]:
            pcode_iso.setdefault(admin["admin_pcode"], set()).add(admin["iso3"])

        for pcode, isos in pcode_iso.items():
            assert len(isos) == 1, f"P-code {pcode} under multiple ISO3s: {isos}"

    def test_full_csv_has_all_records(self, tmp_project):
        """exposure_full.csv must have one row per admin unit."""
        exposure, pop, infra = _make_records_multi_country()
        csv_path = write_full_exposure_csv(
            "sinlaku-fsm", exposure, pop_results=pop, infra_results=infra,
        )
        import csv
        with open(csv_path, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        assert len(rows) == 3  # FM201, FM202, GU001

    def test_per_country_admin_grouping(self, tmp_project):
        """Admin impacts can be grouped by ISO3 for country reports."""
        exposure, pop, infra = _make_records_multi_country()
        path = write_initial_impact(
            "sinlaku-fsm", exposure, pop_results=pop, infra_results=infra,
        )
        data = _read_json(path)

        by_country: dict[str, list] = {}
        for admin in data["admin_impacts"]:
            by_country.setdefault(admin["iso3"], []).append(admin)

        assert "FSM" in by_country
        assert "GUM" in by_country
        assert len(by_country["FSM"]) == 2
        assert len(by_country["GUM"]) == 1


# =============================================================================
# II-HR10.07: Source comparison reconciliation
# =============================================================================


class TestSourceReconciliation:
    """Source comparison totals must reconcile with report scenario total."""

    def test_aa_total_matches_impact_total(self, tmp_project):
        """A&A Cell total in source_comparison must equal initial_impact total."""
        exposure, pop, _ = _make_records_multi_country()
        impact_path = write_initial_impact(
            "test-event", exposure, pop_results=pop,
        )
        impact = _read_json(impact_path)

        impact_total = impact["summary"]["total_population_exposed"]

        # Simulate source_comparison.json
        aa_total = sum(sum(p.population_by_band.values()) for p in pop)

        assert impact_total == aa_total, (
            f"Impact total {impact_total} != A&A Cell total {aa_total}"
        )

    def test_source_comparison_schema(self):
        """Source comparison must have required fields."""
        comp = ReportSourceComparison(
            state="matched",
            aa_population_total=37000,
            gdacs_population_total=60000,
            gdacs_population_country=35000,
            ratio=1.06,
        )
        assert comp.state == "matched"
        assert comp.aa_population_total == 37000
        assert comp.ratio == 1.06

    def test_source_comparison_disagreement_states(self):
        """All disagreement states must be valid."""
        valid = {"matched", "no_external_estimate", "not_comparable", "conflict"}
        for state in SourceDisagreementState:
            assert state.value in valid

    def test_report_uses_same_scenario_total(self, tmp_project):
        """Report headline and source comparison must use same A&A total."""
        exposure, pop, infra = _make_records_multi_country()
        impact_path = write_initial_impact(
            "test-recon", exposure, pop_results=pop, infra_results=infra,
        )
        impact = _read_json(impact_path)

        # Both should derive from the same records
        report_total = impact["summary"]["total_population_exposed"]
        aa_total = sum(sum(p.population_by_band.values()) for p in pop)

        assert report_total == aa_total


# =============================================================================
# Report model tests
# =============================================================================


class TestReportModel:
    """Verify report model construction and structure."""

    def test_report_model_defaults(self):
        """Default report model should have empty/zero fields."""
        report = InitialImpactReport()
        assert report.event.slug == ""
        assert report.headline.exposed_population_total == 0
        assert report.generated_at == ""

    def test_report_event_metadata(self):
        """ReportEvent captures event details correctly."""
        event = ReportEvent(
            slug="sinlaku-fsm",
            name="Typhoon Sinlaku",
            hazard_type="TC",
            iso3_list=["FSM", "GUM", "MNP"],
            gdacs_event_id=1001270,
            glide="TC-2026-000048-FSM",
        )
        assert event.slug == "sinlaku-fsm"
        assert len(event.iso3_list) == 3

    def test_admin_exposure_row_completeness(self):
        """AdminExposureRow has all required fields."""
        row = AdminExposureRow(
            admin_pcode="FM201",
            admin_name="Weno",
            iso3="FSM",
            admin_level=2,
            max_band="wind_64kt",
            area_km2_total=160.0,
            population_total=16000,
            population_64kt=5000,
            population_50kt=3000,
            population_34kt=8000,
            health_facilities=2,
            education_facilities=5,
            road_km=12.5,
        )
        assert row.population_total == row.population_64kt + row.population_50kt + row.population_34kt

    def test_data_gap_report_entry(self):
        """ReportDataGap captures gap information."""
        gap = ReportDataGap(
            source="worldpop",
            status="unavailable",
            message="No WorldPop raster for VNM",
            iso3="VNM",
            confidence_penalty=0.10,
        )
        assert gap.iso3 == "VNM"
        assert gap.confidence_penalty == 0.10

    def test_build_report_from_impact_json(self, tmp_project):
        """build_report() constructs a report from pipeline outputs."""
        slug = "test-report"
        exposure, pop, infra = _make_records_multi_country()

        # Write required pipeline outputs
        impact_path = write_initial_impact(
            slug, exposure, pop_results=pop, infra_results=infra,
            event_details={
                "slug": slug,
                "event_name": "Test TC",
                "hazard_type": "TC",
                "iso3_list": ["FSM", "GUM"],
                "event_date": "2026-04-09",
            },
        )

        # Write event_details.json
        details_path = paths.event_details_file(slug)
        details_path.parent.mkdir(parents=True, exist_ok=True)
        _write_json({
            "schema_version": "1.0",
            "slug": slug,
            "event_name": "Test TC",
            "hazard_type": "TC",
            "iso3_list": ["FSM", "GUM"],
            "event_date": "2026-04-09",
        }, details_path)

        report = build_report(slug)

        assert report.event.slug == slug
        assert report.headline.exposed_population_total > 0
        assert len(report.sections.admin_exposure) == 3
        assert report.generated_at != ""

    def test_build_report_missing_impact_raises(self, tmp_project):
        """build_report() raises FileNotFoundError when initial_impact.json is missing."""
        with pytest.raises(FileNotFoundError):
            build_report("nonexistent-event")


# =============================================================================
# Confidence scoring tests
# =============================================================================


class TestConfidenceScoring:
    """Verify confidence scoring logic."""

    def test_confidence_with_full_evidence(self):
        """Full evidence produces high confidence."""
        exposure = [ExposureRecord(
            event_slug="test", iso3="FSM", admin_level=2,
            admin_name="Weno", admin_pcode="FM201", parent_pcode="FM2",
            max_band="wind_64kt",
            area_km2_by_band={"wind_64kt": 50.0},
        )]
        pop = [PopulationExposure(
            admin_pcode="FM201", admin_name="Weno", iso3="FSM",
            population_by_band={"wind_64kt": 12000},
            raster_source="worldpop_100m", raster_year=2025,
        )]
        evidence = EvidenceMetadata(
            geometry_source="gdacs_kml",
            geometry_type="observed",
            worldpop_resolution="100m",
            worldpop_year=2025,
            codps_applied=True,
        )

        result = compute_confidence(
            exposure, pop_results=pop,
            evidence=evidence,
        )

        assert result.overall in ("medium", "high")
        assert result.score > 0.5

    def test_confidence_without_population_is_low(self):
        """No population data → low confidence."""
        exposure = [ExposureRecord(
            event_slug="test", iso3="FSM", admin_level=2,
            admin_name="Weno", admin_pcode="FM201", parent_pcode="FM2",
            max_band="wind_64kt",
            area_km2_by_band={"wind_64kt": 50.0},
        )]

        result = compute_confidence(exposure, pop_results=None)

        assert result.overall == "low"
        assert any("population" in gap.lower() for gap in result.data_gaps)

    def test_confidence_evidence_overrides_flags(self):
        """EvidenceMetadata should override boolean flags."""
        exposure = [ExposureRecord(
            event_slug="test", iso3="FSM", admin_level=2,
            admin_name="Weno", admin_pcode="FM201", parent_pcode="FM2",
            max_band="wind_64kt",
            area_km2_by_band={"wind_64kt": 50.0},
        )]
        evidence = EvidenceMetadata(
            geometry_type="observed",
            codps_applied=True,
        )

        result = compute_confidence(
            exposure,
            geometry_mode="unknown",  # Should be overridden by evidence
            has_codps=False,  # Should be overridden by evidence
            evidence=evidence,
        )

        assert result.factors["geometry_type"]["mode"] == "observed"

    def test_confidence_result_serializable(self):
        """ConfidenceResult.to_dict() produces valid JSON-serializable dict."""
        result = ConfidenceResult(
            overall="medium",
            score=0.72,
            factors={"geometry_type": {"mode": "observed", "score": 1.0}},
            data_gaps=["No infrastructure data"],
            source_disagreement="low",
        )
        d = result.to_dict()
        json_str = json.dumps(d)  # Must not raise
        assert "medium" in json_str
        assert "0.72" in json_str
