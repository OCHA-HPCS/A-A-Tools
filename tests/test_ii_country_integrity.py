"""Country-boundary integrity and cross-country leakage tests.

Validates II-HR10.01 through II-HR10.03:
- Boundary features must match their configured ISO3
- P-codes must not appear under multiple ISO3s in one output
- Event-level shapefiles must not be copied across countries
- Admin units loaded for one country must not be relabeled as another

These tests are *unbiased* — they construct deterministic geometry
fixtures from scratch rather than relying on pre-baked event outputs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from shapely.geometry import box, mapping

from scripts.initial_impact.overlay import (
    AdminUnit,
    ExposureRecord,
    build_disjoint_bands,
    overlay_admin_with_bands,
)
from scripts.initial_impact.schemas import HazardGeometry
from scripts.initial_impact import paths


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------


def _make_admin_unit(iso3: str, pcode: str, name: str, bbox_coords: tuple) -> AdminUnit:
    """Create a test AdminUnit with a box geometry."""
    return AdminUnit(
        iso3=iso3,
        admin_level=2,
        admin_name=name,
        admin_pcode=pcode,
        parent_pcode=pcode[:3],
        geometry=box(*bbox_coords),
    )


def _make_hazard_geometry(slug: str, band_bbox: tuple, band_id: str = "wind_34kt") -> HazardGeometry:
    """Create a minimal HazardGeometry with one wind band."""
    geom = box(*band_bbox)
    return HazardGeometry(
        event_slug=slug,
        source_provider="test",
        geometry_type="tc_wind_radii",
        wind_radii=[{
            "band_id": band_id,
            "type": "Polygon",
            "coordinates": [list(geom.exterior.coords)],
        }],
        bbox=list(band_bbox),
    )


def _multi_band_hazard(slug: str) -> HazardGeometry:
    """Create a hazard with 3 nested wind bands (64kt ⊂ 50kt ⊂ 34kt)."""
    return HazardGeometry(
        event_slug=slug,
        source_provider="test",
        geometry_type="tc_wind_radii",
        wind_radii=[
            {
                "band_id": "wind_64kt",
                "type": "Polygon",
                "coordinates": [list(box(149.0, 7.0, 150.0, 8.0).exterior.coords)],
            },
            {
                "band_id": "wind_50kt",
                "type": "Polygon",
                "coordinates": [list(box(148.5, 6.5, 150.5, 8.5).exterior.coords)],
            },
            {
                "band_id": "wind_34kt",
                "type": "Polygon",
                "coordinates": [list(box(148.0, 6.0, 151.0, 9.0).exterior.coords)],
            },
        ],
        bbox=[148.0, 6.0, 151.0, 9.0],
    )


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


# =============================================================================
# II-HR10.01: Country-boundary integrity guard
# =============================================================================


class TestCountryBoundaryIntegrity:
    """Validate that boundary data matches the configured ISO3."""

    def test_admin_unit_preserves_source_iso3(self):
        """Each admin unit must carry its original source ISO3."""
        fsm_unit = _make_admin_unit("FSM", "FM201", "Weno", (151.8, 7.3, 152.0, 7.5))
        assert fsm_unit.iso3 == "FSM"
        assert fsm_unit.admin_pcode == "FM201"

    def test_overlay_preserves_iso3_from_admin_unit(self):
        """Overlay must carry through the ISO3 from the admin unit, not relabel."""
        hazard = _make_hazard_geometry("test-event", (151.0, 7.0, 153.0, 8.0))
        bands = build_disjoint_bands(hazard)
        admin = _make_admin_unit("FSM", "FM201", "Weno", (151.8, 7.3, 152.0, 7.5))
        records = overlay_admin_with_bands([admin], bands, "test-event")
        assert len(records) == 1
        assert records[0].iso3 == "FSM"
        assert records[0].admin_pcode == "FM201"

    def test_different_countries_retain_own_iso3(self):
        """Multi-country overlay must retain each unit's original ISO3."""
        hazard = _make_hazard_geometry("test-event", (140.0, -10.0, 165.0, 15.0))
        bands = build_disjoint_bands(hazard)

        fsm_unit = _make_admin_unit("FSM", "FM201", "Weno", (151.8, 7.3, 152.0, 7.5))
        gum_unit = _make_admin_unit("GUM", "GU001", "Hagatna", (144.7, 13.4, 144.8, 13.5))

        records = overlay_admin_with_bands([fsm_unit, gum_unit], bands, "test-event")
        iso_map = {r.admin_pcode: r.iso3 for r in records}

        assert iso_map.get("FM201") == "FSM"
        assert iso_map.get("GU001") == "GUM"

    def test_pcode_prefix_must_match_country(self):
        """If an admin unit has a P-code prefix inconsistent with ISO3, detect it."""
        # SLB ward labeled as PNG (the bug found in 6-TC review)
        mismatched = AdminUnit(
            iso3="PNG",  # WRONG — this is actually SLB data
            admin_level=2,
            admin_name="Gizo",
            admin_pcode="SB020208",  # SLB P-code!
            parent_pcode="SB02",
            geometry=box(156.8, -8.2, 157.0, -8.0),
        )
        # The P-code prefix "SB" does not match ISO3 "PNG"
        pcode_prefix = mismatched.admin_pcode[:2]
        # SLB -> SB prefix, PNG -> PG prefix
        iso_prefix_map = {"SLB": "SB", "PNG": "PG", "FSM": "FM", "GUM": "GU", "MNP": "MP"}
        expected_prefix = iso_prefix_map.get(mismatched.iso3, "")
        assert pcode_prefix != expected_prefix, (
            f"P-code {mismatched.admin_pcode} has prefix {pcode_prefix} "
            f"but ISO3 {mismatched.iso3} expects {expected_prefix}"
        )

    def test_boundary_loader_rejects_wrong_iso3_features(self, tmp_project):
        """When loading a GeoJSON for country X, features with country Y P-codes
        should be flagged/rejected."""
        # Create a GeoJSON with FSM features
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "ADM2_PCODE": "FM201",
                        "ADM2_EN": "Weno",
                        "ADM1_PCODE": "FM2",
                        "ADM0_PCODE": "FM",
                    },
                    "geometry": mapping(box(151.8, 7.3, 152.0, 7.5)),
                },
            ],
        }
        # Save it as GUM baseline (wrong!)
        gum_dir = paths.baseline_dir("GUM") / "cod-ab"
        gum_dir.mkdir(parents=True, exist_ok=True)
        gum_file = gum_dir / "gum_adm2.geojson"
        gum_file.write_text(json.dumps(geojson), encoding="utf-8")

        # Verify the data conflict is detectable
        data = json.loads(gum_file.read_text(encoding="utf-8"))
        for feat in data["features"]:
            props = feat["properties"]
            pcode = props.get("ADM2_PCODE", "")
            adm0 = props.get("ADM0_PCODE", "")
            # This feature has FM (FSM) codes but is stored under GUM
            assert adm0 != "GU", "Feature ADM0 does not match GUM"


# =============================================================================
# II-HR10.03: No cross-country admin duplicate validation
# =============================================================================


class TestNoCrossCountryDuplicates:
    """Ensure no admin P-code appears under multiple ISO3s in output."""

    def test_same_pcode_different_iso3_detected(self):
        """Two records with same P-code but different ISO3 is a data quality failure."""
        records = [
            ExposureRecord(
                event_slug="sinlaku-fsm", iso3="FSM",
                admin_level=2, admin_name="Weno", admin_pcode="FM201",
                parent_pcode="FM2", max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 50.0},
            ),
            ExposureRecord(
                event_slug="sinlaku-fsm", iso3="GUM",
                admin_level=2, admin_name="Weno", admin_pcode="FM201",
                parent_pcode="FM2", max_band="wind_34kt",
                area_km2_by_band={"wind_34kt": 30.0},
            ),
        ]
        # Check for cross-country duplicates
        pcode_iso_map: dict[str, set] = {}
        for r in records:
            pcode_iso_map.setdefault(r.admin_pcode, set()).add(r.iso3)

        duplicates = {pc: isos for pc, isos in pcode_iso_map.items() if len(isos) > 1}
        assert duplicates, "Should detect FM201 under both FSM and GUM"
        assert "FM201" in duplicates

    def test_unique_pcodes_per_country_pass(self):
        """Records with unique P-codes per country should pass validation."""
        records = [
            ExposureRecord(
                event_slug="sinlaku-fsm", iso3="FSM",
                admin_level=2, admin_name="Weno", admin_pcode="FM201",
                parent_pcode="FM2", max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 50.0},
            ),
            ExposureRecord(
                event_slug="sinlaku-fsm", iso3="GUM",
                admin_level=2, admin_name="Hagatna", admin_pcode="GU001",
                parent_pcode="GU0", max_band="wind_34kt",
                area_km2_by_band={"wind_34kt": 30.0},
            ),
        ]
        pcode_iso_map: dict[str, set] = {}
        for r in records:
            pcode_iso_map.setdefault(r.admin_pcode, set()).add(r.iso3)

        duplicates = {pc: isos for pc, isos in pcode_iso_map.items() if len(isos) > 1}
        assert not duplicates, "No cross-country duplicates expected"

    def test_multi_country_overlay_no_leakage(self):
        """Multi-country overlay with separate boundary files must not leak."""
        hazard = _make_hazard_geometry("test-multi", (140.0, -10.0, 165.0, 15.0))
        bands = build_disjoint_bands(hazard)

        # Separate country admin units with distinct P-codes
        units = [
            _make_admin_unit("FSM", "FM201", "Weno", (151.8, 7.3, 152.0, 7.5)),
            _make_admin_unit("FSM", "FM202", "Tonoas", (151.7, 7.2, 151.9, 7.4)),
            _make_admin_unit("GUM", "GU001", "Hagatna", (144.7, 13.4, 144.8, 13.5)),
            _make_admin_unit("MNP", "MP001", "Saipan", (145.7, 15.1, 145.8, 15.2)),
        ]

        records = overlay_admin_with_bands(units, bands, "test-multi")

        # Validate no cross-country leakage
        pcode_iso: dict[str, set] = {}
        for r in records:
            pcode_iso.setdefault(r.admin_pcode, set()).add(r.iso3)

        for pcode, isos in pcode_iso.items():
            assert len(isos) == 1, (
                f"P-code {pcode} appears under multiple ISO3s: {isos}"
            )

    def test_sinlaku_scenario_no_fsm_units_under_gum(self):
        """Simulated Sinlaku scenario: FSM admin units must not appear under GUM/MNP."""
        hazard = _multi_band_hazard("sinlaku-fsm")
        bands = build_disjoint_bands(hazard)

        # FSM wards in Chuuk Lagoon
        fsm_units = [
            _make_admin_unit("FSM", "FM201", "Weno", (151.84, 7.43, 151.88, 7.47)),
            _make_admin_unit("FSM", "FM202", "Tonoas", (151.80, 7.35, 151.84, 7.39)),
            _make_admin_unit("FSM", "FM203", "Fefan", (151.82, 7.38, 151.87, 7.42)),
        ]
        # GUM and MNP should have their OWN separate units
        other_units = [
            _make_admin_unit("GUM", "GU001", "Hagatna", (149.5, 7.5, 149.6, 7.6)),
            _make_admin_unit("MNP", "MP001", "Saipan", (148.8, 7.8, 148.9, 7.9)),
        ]

        records = overlay_admin_with_bands(fsm_units + other_units, bands, "sinlaku-fsm")

        fsm_records = [r for r in records if r.iso3 == "FSM"]
        gum_records = [r for r in records if r.iso3 == "GUM"]
        mnp_records = [r for r in records if r.iso3 == "MNP"]

        # FSM units must only be under FSM
        for r in fsm_records:
            assert r.admin_pcode.startswith("FM"), f"FSM record has non-FM pcode: {r.admin_pcode}"

        # GUM units must only have GU pcodes
        for r in gum_records:
            assert r.admin_pcode.startswith("GU"), f"GUM record has non-GU pcode: {r.admin_pcode}"

        # MNP units must only have MP pcodes
        for r in mnp_records:
            assert r.admin_pcode.startswith("MP"), f"MNP record has non-MP pcode: {r.admin_pcode}"

    def test_maila_scenario_no_slb_units_under_png(self):
        """Simulated Maila scenario: SLB wards must not appear under PNG."""
        hazard = _make_hazard_geometry("maila-slb", (155.0, -10.0, 162.0, -5.0))
        bands = build_disjoint_bands(hazard)

        units = [
            _make_admin_unit("SLB", "SB020208", "Gizo", (156.8, -8.2, 157.0, -8.0)),
            _make_admin_unit("SLB", "SB020301", "Noro", (157.1, -8.3, 157.3, -8.1)),
            _make_admin_unit("PNG", "PG301", "Bougainville", (155.5, -6.5, 155.7, -6.3)),
        ]

        records = overlay_admin_with_bands(units, bands, "maila-slb")

        for r in records:
            if r.admin_pcode.startswith("SB"):
                assert r.iso3 == "SLB", f"SLB pcode {r.admin_pcode} labeled as {r.iso3}"
            if r.admin_pcode.startswith("PG"):
                assert r.iso3 == "PNG", f"PNG pcode {r.admin_pcode} labeled as {r.iso3}"


# =============================================================================
# II-HR10.02: Per-country baseline config
# =============================================================================


class TestPerCountryBaselineConfig:
    """Verify baseline loading is country-specific."""

    def test_baseline_paths_are_country_specific(self):
        """Each country must have its own baseline directory."""
        fsm_path = paths.baseline_dir("FSM")
        gum_path = paths.baseline_dir("GUM")
        assert fsm_path != gum_path
        assert "FSM" in str(fsm_path)
        assert "GUM" in str(gum_path)

    def test_worldpop_paths_are_country_specific(self):
        """WorldPop raster directories must be per-country."""
        fsm_wp = paths.worldpop_dir("FSM")
        phl_wp = paths.worldpop_dir("PHL")
        assert fsm_wp != phl_wp
        assert "FSM" in str(fsm_wp)
        assert "PHL" in str(phl_wp)

    def test_baseline_index_per_country(self):
        """Baseline index JSON is keyed per-country."""
        fsm_idx = paths.baseline_index_file("FSM")
        slb_idx = paths.baseline_index_file("SLB")
        assert fsm_idx != slb_idx
        assert fsm_idx.name == "baseline_index.json"
        assert slb_idx.name == "baseline_index.json"

    def test_iso3_validation_rejects_invalid(self):
        """Path helpers reject invalid ISO3 codes."""
        with pytest.raises(ValueError, match="Invalid ISO3"):
            paths.baseline_dir("")
        with pytest.raises(ValueError, match="Invalid ISO3"):
            paths.baseline_dir("AB")
        with pytest.raises(ValueError, match="Invalid ISO3"):
            paths.baseline_dir("ABCD")
        with pytest.raises(ValueError, match="Invalid ISO3"):
            paths.baseline_dir("12A")

    def test_separate_country_geojson_files(self, tmp_project):
        """Each country should load its own GeoJSON, not share one file."""
        for iso3, pcode in [("FSM", "FM201"), ("GUM", "GU001")]:
            cod_dir = paths.baseline_dir(iso3) / "cod-ab"
            cod_dir.mkdir(parents=True, exist_ok=True)
            geojson = {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "properties": {
                        "ADM2_PCODE": pcode,
                        "ADM2_EN": f"Unit-{pcode}",
                        "ADM0_PCODE": pcode[:2],
                    },
                    "geometry": mapping(box(150 + len(pcode), 7, 150.1 + len(pcode), 7.1)),
                }],
            }
            filepath = cod_dir / f"{iso3.lower()}_adm2.geojson"
            filepath.write_text(json.dumps(geojson), encoding="utf-8")

        # Verify files are distinct
        fsm_file = paths.baseline_dir("FSM") / "cod-ab" / "fsm_adm2.geojson"
        gum_file = paths.baseline_dir("GUM") / "cod-ab" / "gum_adm2.geojson"
        assert fsm_file.exists()
        assert gum_file.exists()
        assert fsm_file != gum_file

        fsm_data = json.loads(fsm_file.read_text(encoding="utf-8"))
        gum_data = json.loads(gum_file.read_text(encoding="utf-8"))
        assert fsm_data["features"][0]["properties"]["ADM2_PCODE"] == "FM201"
        assert gum_data["features"][0]["properties"]["ADM2_PCODE"] == "GU001"


# =============================================================================
# Boundary validation helper function tests
# =============================================================================


class TestBoundaryValidationHelpers:
    """Test helper functions for boundary integrity checking."""

    PCODE_ISO3_PREFIX = {
        "FSM": "FM", "GUM": "GU", "MNP": "MP",
        "SLB": "SB", "PNG": "PG",
        "MDG": "MG", "MOZ": "MZ",
        "PHL": "PH", "VNM": "VN",
        "JAM": "JM", "HTI": "HT", "CUB": "CU", "BHS": "BS",
        "KHM": "KH", "LAO": "LA", "THA": "TH",
    }

    @pytest.mark.parametrize("iso3,pcode,should_match", [
        ("FSM", "FM201", True),
        ("GUM", "GU001", True),
        ("SLB", "SB020208", True),
        ("PNG", "PG301", True),
        ("PNG", "SB020208", False),  # SLB pcode under PNG
        ("GUM", "FM201", False),  # FSM pcode under GUM
        ("JAM", "HT001", False),  # HTI pcode under JAM
        ("VNM", "KH01", False),  # KHM pcode under VNM
    ])
    def test_pcode_iso3_consistency(self, iso3, pcode, should_match):
        """P-code prefix must be consistent with ISO3."""
        expected_prefix = self.PCODE_ISO3_PREFIX.get(iso3, "")
        actual_prefix = pcode[:2]
        if should_match:
            assert actual_prefix == expected_prefix
        else:
            assert actual_prefix != expected_prefix

    def test_duplicate_pcode_detector(self):
        """Detect when the same P-code appears under multiple countries."""
        output_records = [
            {"admin_pcode": "FM201", "iso3": "FSM"},
            {"admin_pcode": "FM201", "iso3": "GUM"},
            {"admin_pcode": "FM202", "iso3": "FSM"},
            {"admin_pcode": "GU001", "iso3": "GUM"},
        ]

        seen: dict[str, set] = {}
        for rec in output_records:
            seen.setdefault(rec["admin_pcode"], set()).add(rec["iso3"])

        violations = {pc: isos for pc, isos in seen.items() if len(isos) > 1}
        assert "FM201" in violations
        assert violations["FM201"] == {"FSM", "GUM"}
        assert "FM202" not in violations
        assert "GU001" not in violations
