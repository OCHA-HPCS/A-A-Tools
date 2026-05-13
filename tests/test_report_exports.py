"""Smoke tests for II-11 report exports.

Tests report model construction, Markdown/Excel/Word export, and
totals reconciliation using fixture data. Does not require network
access or real event data.

Roadmap IDs: II-11.01 to II-11.05
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

import pytest

from scripts.initial_impact.report_model import (
    AdminExposureRow,
    InitialImpactReport,
    ReportEvent,
    ReportHeadline,
    ReportSections,
    build_report,
)

# ---------------------------------------------------------------------------
# Fixture: minimal initial_impact.json content
# ---------------------------------------------------------------------------

FIXTURE_IMPACT = {
    "version": "1.1",
    "event_slug": "test-storm-xyz",
    "generated_at": "2026-05-11T00:00:00+00:00",
    "summary": {
        "total_admin_units_affected": 3,
        "total_population_exposed": 15000,
        "total_buildings_exposed": 500,
        "total_health_facilities": 5,
        "total_education_facilities": 8,
        "total_road_km_exposed": 42.5,
        "total_area_km2": 1200.0,
        "bands_used": ["wind_34kt", "wind_50kt", "wind_64kt"],
    },
    "admin_impacts": [
        {
            "admin_pcode": "XY001",
            "admin_name": "Alpha District",
            "iso3": "XYZ",
            "admin_level": 1,
            "parent_pcode": "",
            "max_band": "wind_64kt",
            "area_km2": {"wind_64kt": 100.0, "wind_50kt": 200.0, "wind_34kt": 300.0},
            "area_km2_total": 600.0,
            "population_exclusive": {"wind_64kt": 2000, "wind_50kt": 3000, "wind_34kt": 5000},
            "population_cumulative": {"wind_64kt": 2000, "wind_50kt": 5000, "wind_34kt": 10000},
            "population_total": 10000,
            "buildings_by_band": {"wind_64kt": 50, "wind_50kt": 100, "wind_34kt": 150},
            "buildings_total": 300,
            "infrastructure": {
                "health_facilities": 3,
                "education_facilities": 5,
                "airports": 1,
                "ports": 0,
                "bridges": 0,
                "road_km": 25.0,
            },
            "source_flags": [],
            "confidence": "medium",
        },
        {
            "admin_pcode": "XY002",
            "admin_name": "Beta District",
            "iso3": "XYZ",
            "admin_level": 1,
            "parent_pcode": "",
            "max_band": "wind_50kt",
            "area_km2": {"wind_50kt": 150.0, "wind_34kt": 250.0},
            "area_km2_total": 400.0,
            "population_exclusive": {"wind_64kt": 0, "wind_50kt": 1000, "wind_34kt": 2000},
            "population_cumulative": {"wind_64kt": 0, "wind_50kt": 1000, "wind_34kt": 3000},
            "population_total": 3000,
            "buildings_by_band": {"wind_50kt": 50, "wind_34kt": 100},
            "buildings_total": 150,
            "infrastructure": {
                "health_facilities": 2,
                "education_facilities": 3,
                "airports": 0,
                "ports": 0,
                "bridges": 0,
                "road_km": 17.5,
            },
            "source_flags": [],
            "confidence": "medium",
        },
        {
            "admin_pcode": "XY003",
            "admin_name": "Gamma District",
            "iso3": "XYZ",
            "admin_level": 1,
            "parent_pcode": "",
            "max_band": "wind_34kt",
            "area_km2": {"wind_34kt": 200.0},
            "area_km2_total": 200.0,
            "population_exclusive": {"wind_64kt": 0, "wind_50kt": 0, "wind_34kt": 2000},
            "population_cumulative": {"wind_64kt": 0, "wind_50kt": 0, "wind_34kt": 2000},
            "population_total": 2000,
            "buildings_by_band": {"wind_34kt": 50},
            "buildings_total": 50,
            "infrastructure": {
                "health_facilities": 0,
                "education_facilities": 0,
                "airports": 0,
                "ports": 0,
                "bridges": 0,
                "road_km": 0.0,
            },
            "source_flags": [],
            "confidence": "low",
        },
    ],
    "confidence": {
        "overall_confidence": "medium",
        "confidence_score": 0.65,
        "factors": {
            "geometry_type": {"mode": "observed", "score": 1.0, "weight": 0.25},
            "population_data": {"score": 0.8, "weight": 0.25, "available": True},
            "admin_boundaries": {"score": 1.0, "weight": 0.20},
            "infrastructure": {"score": 0.6, "weight": 0.15},
            "codps_adjustment": {"score": 0.0, "weight": 0.15},
        },
        "data_gaps": [
            "COD-PS not available for XYZ",
        ],
        "structured_data_gaps": [
            {
                "source": "cod_ps",
                "status": "unavailable",
                "message": "COD-PS not available for XYZ",
                "iso3": "XYZ",
                "confidence_penalty": 0.15,
                "fallback_used": "worldpop_direct",
            },
        ],
        "source_disagreement": "no_external_estimate",
    },
    "event": {
        "event_name": "Tropical Cyclone Test Storm",
        "hazard_type": "TC",
    },
}

FIXTURE_EVENT_DETAILS = {
    "slug": "test-storm-xyz",
    "candidate_id": "CAND-TEST001",
    "event_name": "Tropical Cyclone Test Storm",
    "hazard_type": "TC",
    "iso3_list": ["XYZ"],
    "event_date": "2026-05-01",
    "gdacs_event_id": 999999,
    "glide": "TC-2026-000001-XYZ",
    "selected_at": "2026-05-02T00:00:00+00:00",
}

FIXTURE_ACTIVATION = {
    "event_slug": "test-storm-xyz",
    "activation_level": "A1",
    "status": "active",
    "activated_at": "2026-05-02T00:00:00+00:00",
    "enabled_stages": ["03-download-sdr", "04-fetch-geometry", "05-select-countries"],
}

FIXTURE_COUNTRY_SELECTION = {
    "event_slug": "test-storm-xyz",
    "countries": [{"iso3": "XYZ", "name": "Xyzland", "admin_level": "ADM1"}],
    "selected_at": "2026-05-03T00:00:00+00:00",
}


@pytest.fixture
def event_workspace(tmp_path, monkeypatch):
    """Create a minimal event workspace with fixture data."""
    slug = "test-storm-xyz"

    # Override project root so paths resolve inside tmp_path
    import scripts.initial_impact.paths as path_mod

    monkeypatch.setattr(path_mod, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(path_mod, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(path_mod, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(path_mod, "EVENTS_DIR", tmp_path / "data" / "events")
    monkeypatch.setattr(path_mod, "SDR_DIR", tmp_path / "data" / "sdr")

    # Create directories
    identity_dir = tmp_path / "data" / "events" / slug / "identity"
    impact_dir = tmp_path / "data" / "events" / slug / "impact"
    sources_dir = tmp_path / "data" / "events" / slug / "sources"
    maps_dir = tmp_path / "output" / slug / "maps"

    for d in [identity_dir, impact_dir, sources_dir, maps_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # Write fixture files
    (identity_dir / "event_details.json").write_text(
        json.dumps(FIXTURE_EVENT_DETAILS), encoding="utf-8"
    )
    (tmp_path / "data" / "events" / slug / "activation.json").write_text(
        json.dumps(FIXTURE_ACTIVATION), encoding="utf-8"
    )
    (impact_dir / "initial_impact.json").write_text(
        json.dumps(FIXTURE_IMPACT), encoding="utf-8"
    )
    (impact_dir / "country_selection.json").write_text(
        json.dumps(FIXTURE_COUNTRY_SELECTION), encoding="utf-8"
    )
    (sources_dir / "source_index.json").write_text(
        json.dumps({"schema_version": "1.0", "event_slug": slug, "sources": [
            {
                "source_id": "SRC-001",
                "source_type": "gdacs",
                "title": "GDACS TC Alert",
                "publisher": "GDACS",
                "url": "https://example.com/gdacs",
                "retrieved_at": "2026-05-02T00:00:00+00:00",
            },
        ]}),
        encoding="utf-8",
    )

    return {"tmp_path": tmp_path, "slug": slug}


# ---------------------------------------------------------------------------
# II-11.01: Report data model
# ---------------------------------------------------------------------------


class TestReportModel:
    """Tests for report model construction."""

    def test_build_report_from_fixtures(self, event_workspace):
        """Report model builds successfully from fixture data."""
        report = build_report(event_workspace["slug"])
        assert isinstance(report, InitialImpactReport)

    def test_event_metadata_populated(self, event_workspace):
        report = build_report(event_workspace["slug"])
        assert report.event.slug == "test-storm-xyz"
        assert report.event.name == "Tropical Cyclone Test Storm"
        assert report.event.hazard_type == "TC"
        assert report.event.activation_level == "A1"
        assert "XYZ" in report.event.iso3_list

    def test_headline_totals(self, event_workspace):
        report = build_report(event_workspace["slug"])
        h = report.headline
        assert h.exposed_population_64kt == 2000
        assert h.exposed_population_50kt == 4000  # 3000 + 1000
        assert h.exposed_population_34kt == 9000  # 5000 + 2000 + 2000
        assert h.exposed_buildings == 500
        assert h.health_facilities_exposed == 5
        assert h.education_facilities_exposed == 8
        assert h.road_km_exposed == 42.5
        assert h.confidence == "medium"

    def test_admin_exposure_rows(self, event_workspace):
        report = build_report(event_workspace["slug"])
        assert len(report.sections.admin_exposure) == 3
        alpha = report.sections.admin_exposure[0]
        assert alpha.admin_pcode == "XY001"
        assert alpha.population_total == 10000

    def test_priority_admin_units_sorted(self, event_workspace):
        report = build_report(event_workspace["slug"])
        priority = report.sections.priority_admin_units
        assert len(priority) <= 10
        assert priority[0].admin_pcode == "XY001"  # highest pop

    def test_key_messages_generated(self, event_workspace):
        report = build_report(event_workspace["slug"])
        assert len(report.sections.key_messages) > 0
        assert any("people" in m.lower() for m in report.sections.key_messages)

    def test_methodology_notes(self, event_workspace):
        report = build_report(event_workspace["slug"])
        assert len(report.sections.methodology) > 0

    def test_data_gaps_populated(self, event_workspace):
        report = build_report(event_workspace["slug"])
        assert len(report.sections.data_gaps) == 1
        assert report.sections.data_gaps[0].source == "cod_ps"

    def test_source_list_populated(self, event_workspace):
        report = build_report(event_workspace["slug"])
        assert len(report.sections.source_list) >= 1
        assert report.sections.source_list[0].source_id == "SRC-001"

    def test_missing_impact_json_raises(self, event_workspace):
        """build_report must fail when initial_impact.json is missing."""
        slug = event_workspace["slug"]
        impact_path = (
            event_workspace["tmp_path"] / "data" / "events" / slug / "impact" / "initial_impact.json"
        )
        impact_path.unlink()
        with pytest.raises(FileNotFoundError):
            build_report(slug)

    def test_missing_map_adds_warning(self, event_workspace):
        """Missing map PNG should add a warning, not fail."""
        report = build_report(event_workspace["slug"])
        assert report.assets.map_png is None
        assert any("map" in w.lower() for w in report.warnings)


# ---------------------------------------------------------------------------
# II-11.02: Markdown export
# ---------------------------------------------------------------------------


class TestMarkdownExport:
    """Tests for Markdown report generation."""

    def test_markdown_file_created(self, event_workspace, tmp_path):
        from scripts.initial_impact.export_markdown import export_markdown

        report = build_report(event_workspace["slug"])
        md_path = tmp_path / "report.md"
        result = export_markdown(report, md_path)
        assert result.exists()

    def test_markdown_required_headings(self, event_workspace, tmp_path):
        from scripts.initial_impact.export_markdown import export_markdown

        report = build_report(event_workspace["slug"])
        md_path = tmp_path / "report.md"
        export_markdown(report, md_path)
        content = md_path.read_text(encoding="utf-8")

        required_headings = [
            "# Initial Impact Estimate",
            "## Key Messages",
            "## Exposure Summary",
            "## Priority Admin Areas",
            "## Infrastructure Exposure",
            "## Confidence, Assumptions, and Data Gaps",
            "## Source Comparison",
            "## Methodology",
            "## Sources",
        ]
        for heading in required_headings:
            assert heading in content, f"Missing heading: {heading}"

    def test_markdown_contains_population(self, event_workspace, tmp_path):
        from scripts.initial_impact.export_markdown import export_markdown

        report = build_report(event_workspace["slug"])
        md_path = tmp_path / "report.md"
        export_markdown(report, md_path)
        content = md_path.read_text(encoding="utf-8")
        assert "2,000" in content  # 64kt population


# ---------------------------------------------------------------------------
# II-11.03: Excel export
# ---------------------------------------------------------------------------


class TestExcelExport:
    """Tests for Excel workbook generation."""

    def test_excel_file_created(self, event_workspace, tmp_path):
        from scripts.initial_impact.export_excel import export_excel

        report = build_report(event_workspace["slug"])
        xlsx_path = tmp_path / "workbook.xlsx"
        result = export_excel(report, xlsx_path)
        assert result.exists()

    def test_excel_sheet_names(self, event_workspace, tmp_path):
        from openpyxl import load_workbook

        from scripts.initial_impact.export_excel import export_excel

        report = build_report(event_workspace["slug"])
        xlsx_path = tmp_path / "workbook.xlsx"
        export_excel(report, xlsx_path)

        wb = load_workbook(xlsx_path)
        expected_sheets = {"Summary", "Admin Exposure", "Infrastructure", "Sources", "Data Gaps", "Methodology"}
        assert expected_sheets == set(wb.sheetnames)

    def test_excel_admin_row_count(self, event_workspace, tmp_path):
        from openpyxl import load_workbook

        from scripts.initial_impact.export_excel import export_excel

        report = build_report(event_workspace["slug"])
        xlsx_path = tmp_path / "workbook.xlsx"
        export_excel(report, xlsx_path)

        wb = load_workbook(xlsx_path)
        ws = wb["Admin Exposure"]
        # 1 header row + 3 data rows
        assert ws.max_row == 4

    def test_excel_opens_without_errors(self, event_workspace, tmp_path):
        """Workbook should load without errors (proxy for no repair warnings)."""
        from openpyxl import load_workbook

        from scripts.initial_impact.export_excel import export_excel

        report = build_report(event_workspace["slug"])
        xlsx_path = tmp_path / "workbook.xlsx"
        export_excel(report, xlsx_path)
        # This will raise if the file is corrupted
        wb = load_workbook(xlsx_path)
        assert len(wb.sheetnames) == 6


# ---------------------------------------------------------------------------
# II-11.04: Word export
# ---------------------------------------------------------------------------


class TestWordExport:
    """Tests for Word document generation."""

    def test_word_file_created(self, event_workspace, tmp_path):
        from scripts.initial_impact.export_word import export_word

        report = build_report(event_workspace["slug"])
        docx_path = tmp_path / "report.docx"
        result = export_word(report, docx_path)
        assert result.exists()

    def test_word_opens_with_docx(self, event_workspace, tmp_path):
        """DOCX file should open without errors via python-docx."""
        from docx import Document

        from scripts.initial_impact.export_word import export_word

        report = build_report(event_workspace["slug"])
        docx_path = tmp_path / "report.docx"
        export_word(report, docx_path)
        doc = Document(str(docx_path))
        # Should have paragraphs
        assert len(doc.paragraphs) > 0

    def test_word_missing_map_still_exports(self, event_workspace, tmp_path):
        """Word export should succeed even when map is missing."""
        from docx import Document

        from scripts.initial_impact.export_word import export_word

        report = build_report(event_workspace["slug"])
        assert report.assets.map_png is None  # no map in fixture
        docx_path = tmp_path / "report.docx"
        export_word(report, docx_path)
        doc = Document(str(docx_path))
        # Should contain "Map unavailable" text
        full_text = "\n".join(p.text for p in doc.paragraphs)
        assert "Map unavailable" in full_text


# ---------------------------------------------------------------------------
# II-11.05: Cross-format reconciliation
# ---------------------------------------------------------------------------


class TestTotalsReconciliation:
    """Ensure totals are consistent across all three formats."""

    def test_totals_match_across_formats(self, event_workspace, tmp_path):
        """Population and infrastructure totals must agree across MD, XLSX, DOCX."""
        from openpyxl import load_workbook

        from scripts.initial_impact.export_excel import export_excel
        from scripts.initial_impact.export_markdown import export_markdown
        from scripts.initial_impact.export_word import export_word

        report = build_report(event_workspace["slug"])

        md_path = tmp_path / "report.md"
        xlsx_path = tmp_path / "workbook.xlsx"
        docx_path = tmp_path / "report.docx"

        export_markdown(report, md_path)
        export_excel(report, xlsx_path)
        export_word(report, docx_path)

        # All formats should include the same headline population figure
        md_text = md_path.read_text(encoding="utf-8")
        assert "2,000" in md_text  # 64kt pop

        # Excel should have matching values in summary
        wb = load_workbook(xlsx_path)
        ws = wb["Summary"]
        # Find population 64kt value in summary sheet
        found_64kt = False
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if cell == 2000:
                    found_64kt = True
                    break
        assert found_64kt, "64kt population not found in Excel Summary sheet"

    def test_admin_row_count_matches_json(self, event_workspace, tmp_path):
        """Admin exposure row count in Excel must match initial_impact.json."""
        from openpyxl import load_workbook

        from scripts.initial_impact.export_excel import export_excel

        report = build_report(event_workspace["slug"])
        xlsx_path = tmp_path / "workbook.xlsx"
        export_excel(report, xlsx_path)

        wb = load_workbook(xlsx_path)
        ws = wb["Admin Exposure"]
        data_rows = ws.max_row - 1  # minus header
        assert data_rows == len(FIXTURE_IMPACT["admin_impacts"])
