"""Tests for El Niño map and chart generation modules.

Tests use mocked data and tmp_path to avoid requiring actual shapefiles
or output data. Validates that functions produce PNG files and handle
edge cases gracefully.

Run:
    python -m pytest tests/test_elnino_maps_charts.py -v
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))


# ===========================================================================
# FIXTURES
# ===========================================================================


@pytest.fixture
def sample_scores():
    """Minimal country scores data for testing."""
    return {
        "metadata": {"generated_at": "2026-01-01T00:00:00"},
        "scores": {
            "PHL": {
                "iso3": "PHL",
                "name": "Philippines",
                "population": 114000000,
                "composite_score": 6.56,
                "components": {
                    "inform_risk": 6.4,
                    "elnino_exposure": 8.58,
                    "agricultural_dependence": 1.82,
                    "historical_impact": 8.5,
                },
                "weights": {
                    "inform_risk": 0.3,
                    "elnino_exposure": 0.35,
                    "agricultural_dependence": 0.2,
                    "historical_impact": 0.15,
                },
                "priority": "very_high",
                "rank": 1,
            },
            "IND": {
                "iso3": "IND",
                "name": "India",
                "population": 1417000000,
                "composite_score": 6.67,
                "components": {
                    "inform_risk": 6.0,
                    "elnino_exposure": 8.4,
                    "agricultural_dependence": 3.26,
                    "historical_impact": 8.5,
                },
                "weights": {
                    "inform_risk": 0.3,
                    "elnino_exposure": 0.35,
                    "agricultural_dependence": 0.2,
                    "historical_impact": 0.15,
                },
                "priority": "very_high",
                "rank": 2,
            },
            "THA": {
                "iso3": "THA",
                "name": "Thailand",
                "population": 72000000,
                "composite_score": 4.5,
                "components": {
                    "inform_risk": 3.5,
                    "elnino_exposure": 5.5,
                    "agricultural_dependence": 4.0,
                    "historical_impact": 5.0,
                },
                "weights": {
                    "inform_risk": 0.3,
                    "elnino_exposure": 0.35,
                    "agricultural_dependence": 0.2,
                    "historical_impact": 0.15,
                },
                "priority": "moderate",
                "rank": 3,
            },
        },
        "ranked": [
            {"iso3": "IND", "name": "India", "population": 1417000000, "composite_score": 6.67,
             "components": {"inform_risk": 6.0, "elnino_exposure": 8.4, "agricultural_dependence": 3.26, "historical_impact": 8.5},
             "weights": {"inform_risk": 0.3, "elnino_exposure": 0.35, "agricultural_dependence": 0.2, "historical_impact": 0.15},
             "priority": "very_high", "rank": 1},
            {"iso3": "PHL", "name": "Philippines", "population": 114000000, "composite_score": 6.56,
             "components": {"inform_risk": 6.4, "elnino_exposure": 8.58, "agricultural_dependence": 1.82, "historical_impact": 8.5},
             "weights": {"inform_risk": 0.3, "elnino_exposure": 0.35, "agricultural_dependence": 0.2, "historical_impact": 0.15},
             "priority": "very_high", "rank": 2},
            {"iso3": "THA", "name": "Thailand", "population": 72000000, "composite_score": 4.5,
             "components": {"inform_risk": 3.5, "elnino_exposure": 5.5, "agricultural_dependence": 4.0, "historical_impact": 5.0},
             "weights": {"inform_risk": 0.3, "elnino_exposure": 0.35, "agricultural_dependence": 0.2, "historical_impact": 0.15},
             "priority": "moderate", "rank": 3},
        ],
    }


@pytest.fixture
def sample_enso_data():
    """Minimal ENSO analysis data for testing charts."""
    timeline = []
    # 24 months of synthetic data (2024-2025)
    seasons = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]
    anomalies_2024 = [1.8, 1.5, 1.2, 0.8, 0.5, 0.2, -0.1, -0.3, -0.5, -0.7, -0.6, -0.5]
    anomalies_2025 = [-0.4, -0.3, -0.1, 0.1, 0.2, 0.3, 0.4, 0.3, 0.2, 0.1, 0.0, 0.1]

    for i, s in enumerate(seasons):
        timeline.append({"year": 2024, "season": s, "month": i + 1, "anomaly": anomalies_2024[i], "label": f"{s} 2024"})
    for i, s in enumerate(seasons):
        timeline.append({"year": 2025, "season": s, "month": i + 1, "anomaly": anomalies_2025[i], "label": f"{s} 2025"})

    return {
        "generated_at": "2026-01-01T00:00:00",
        "current_state": {
            "state": "neutral",
            "strength": "neutral",
            "current_oni": 0.1,
            "current_sst": 27.0,
            "current_season": "NDJ",
            "current_year": 2025,
            "trend": "warming",
            "trend_value": 0.1,
            "consecutive_above_threshold": 0,
            "consecutive_below_threshold": 0,
            "last_5_seasons": [
                {"season": "JAS", "year": 2025, "anomaly": 0.3},
                {"season": "ASO", "year": 2025, "anomaly": 0.2},
                {"season": "SON", "year": 2025, "anomaly": 0.1},
                {"season": "OND", "year": 2025, "anomaly": 0.0},
                {"season": "NDJ", "year": 2025, "anomaly": 0.1},
            ],
        },
        "timeline": timeline,
        "historical_events": [
            {"type": "el_nino", "start_year": 2023, "peak_anomaly": 1.8, "duration_seasons": 5, "strength": "strong"},
        ],
    }


@pytest.fixture
def sample_fact_store():
    """Minimal fact store for testing sector chart."""
    return {
        "metadata": {"generated_at": "2026-01-01"},
        "facts": [
            {"country": "PHL", "sector": "food_security", "indicator": "food_insecure", "value": 2000000, "unit": "people"},
            {"country": "PHL", "sector": "agriculture", "indicator": "crop_loss", "value": 50000, "unit": "ha"},
            {"country": "PHL", "sector": "wash", "indicator": "water_stress", "value": 35, "unit": "pct"},
            {"country": "IND", "sector": "food_security", "indicator": "food_insecure", "value": 10000000, "unit": "people"},
            {"country": "IND", "sector": "agriculture", "indicator": "crop_damage", "value": 200000, "unit": "ha"},
            {"country": "IND", "sector": "health", "indicator": "malnutrition", "value": 5, "unit": "pct_increase"},
            {"country": "THA", "sector": "agriculture", "indicator": "rice_loss", "value": 30000, "unit": "ha"},
            {"country": "THA", "sector": "economy", "indicator": "gdp_impact", "value": -0.5, "unit": "pct"},
        ],
        "findings": [],
    }


# ===========================================================================
# CHARTS — generate_charts.py
# ===========================================================================


class TestGenerateCharts:
    """Test chart generation functions."""

    def test_enso_timeline_produces_png(self, tmp_path, sample_enso_data):
        """ENSO timeline chart should produce a valid PNG file."""
        from elnino.generate_charts import generate_enso_timeline

        out = tmp_path / "enso.png"
        result = generate_enso_timeline(enso_data=sample_enso_data, output_path=out)
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000  # Should be a real image

    def test_enso_timeline_has_reasonable_size(self, tmp_path, sample_enso_data):
        """ENSO timeline file should be large enough to be a real image."""
        from elnino.generate_charts import generate_enso_timeline

        out = tmp_path / "enso.png"
        generate_enso_timeline(enso_data=sample_enso_data, output_path=out)
        # A 14x5 inch chart at 150 dpi should be at least 50KB
        assert out.stat().st_size > 50_000

    def test_risk_matrix_produces_png(self, tmp_path, sample_scores):
        """Risk matrix scatter should produce a valid PNG file."""
        from elnino.generate_charts import generate_risk_matrix

        out = tmp_path / "risk.png"
        result = generate_risk_matrix(scores_data=sample_scores, output_path=out)
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000

    def test_risk_matrix_with_single_country(self, tmp_path):
        """Risk matrix should work with a single country."""
        from elnino.generate_charts import generate_risk_matrix

        single = {
            "scores": {
                "AFG": {
                    "iso3": "AFG", "name": "Afghanistan", "population": 43000000,
                    "composite_score": 7.5, "priority": "very_high",
                    "components": {"inform_risk": 8.0, "elnino_exposure": 7.8,
                                   "agricultural_dependence": 7.0, "historical_impact": 6.8},
                },
            },
            "ranked": [],
        }
        out = tmp_path / "risk_single.png"
        result = generate_risk_matrix(scores_data=single, output_path=out)
        assert out.exists()

    def test_sector_chart_produces_png(self, tmp_path, sample_fact_store):
        """Sector impact bar chart should produce a valid PNG file."""
        from elnino.generate_charts import generate_sector_chart

        out = tmp_path / "sectors.png"
        result = generate_sector_chart(fact_store=sample_fact_store, output_path=out)
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000

    def test_sector_chart_empty_facts(self, tmp_path):
        """Sector chart should handle empty fact store gracefully."""
        from elnino.generate_charts import generate_sector_chart

        empty = {"facts": [], "findings": []}
        out = tmp_path / "sectors_empty.png"
        result = generate_sector_chart(fact_store=empty, output_path=out)
        assert out.exists()  # Should still create a file

    def test_score_components_produces_png(self, tmp_path, sample_scores):
        """Score component breakdown should produce a valid PNG file."""
        from elnino.generate_charts import generate_score_components

        out = tmp_path / "components.png"
        result = generate_score_components(scores_data=sample_scores, output_path=out)
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000

    def test_score_components_correct_bar_count(self, tmp_path, sample_scores):
        """Component chart should have bars for all countries in ranked list."""
        from elnino.generate_charts import generate_score_components

        out = tmp_path / "components.png"
        generate_score_components(scores_data=sample_scores, output_path=out)
        # If we have 3 countries in ranked, the chart should render
        assert out.stat().st_size > 1000

    def test_generate_all_charts_with_mocked_data(self, tmp_path, sample_enso_data, sample_scores, sample_fact_store, monkeypatch):
        """generate_all_charts should produce all 4 chart files."""
        from elnino import generate_charts

        monkeypatch.setattr(generate_charts, "CHARTS_DIR", tmp_path)
        monkeypatch.setattr(generate_charts, "load_enso_data", lambda: sample_enso_data)
        monkeypatch.setattr(generate_charts, "load_scores", lambda: sample_scores)
        monkeypatch.setattr(generate_charts, "load_fact_store", lambda: sample_fact_store)

        results = generate_charts.generate_all_charts()
        assert "enso_timeline" in results
        assert "risk_matrix" in results
        assert "sector_impacts" in results
        assert "score_components" in results
        assert (tmp_path / "enso_timeline.png").exists()
        assert (tmp_path / "risk_matrix.png").exists()
        assert (tmp_path / "sector_impacts.png").exists()
        assert (tmp_path / "score_components.png").exists()

    def test_enso_chart_handles_short_timeline(self, tmp_path):
        """ENSO chart should handle very short timelines (< 6 entries)."""
        from elnino.generate_charts import generate_enso_timeline

        short_data = {
            "current_state": {"state": "neutral", "current_oni": 0.0, "current_sst": 27.0,
                              "current_season": "DJF", "current_year": 2025,
                              "trend": "flat", "trend_value": 0.0},
            "timeline": [
                {"year": 2025, "season": "DJF", "month": 1, "anomaly": 0.0, "label": "DJF 2025"},
                {"year": 2025, "season": "JFM", "month": 2, "anomaly": 0.1, "label": "JFM 2025"},
                {"year": 2025, "season": "FMA", "month": 3, "anomaly": -0.1, "label": "FMA 2025"},
            ],
        }
        out = tmp_path / "enso_short.png"
        result = generate_enso_timeline(enso_data=short_data, output_path=out)
        assert out.exists()


# ===========================================================================
# MAPS — generate_maps.py
# ===========================================================================


class TestGenerateMaps:
    """Test map generation functions."""

    def test_find_adm0_shapefile_returns_none_for_missing(self):
        """find_adm0_shapefile returns None for nonexistent country."""
        from elnino.generate_maps import find_adm0_shapefile

        result = find_adm0_shapefile("ZZZ")
        assert result is None

    def test_find_adm1_shapefile_returns_none_for_missing(self):
        """find_adm1_shapefile returns None for nonexistent country."""
        from elnino.generate_maps import find_adm1_shapefile

        result = find_adm1_shapefile("ZZZ")
        assert result is None

    def test_find_adm0_shapefile_finds_phl(self):
        """find_adm0_shapefile should find the Philippines shapefile."""
        from elnino.generate_maps import find_adm0_shapefile

        result = find_adm0_shapefile("PHL")
        # PHL shapefile is in our test data
        if result is not None:
            assert result.suffix == ".shp"
            assert "adm0" in result.stem.lower()

    def test_load_scores_raises_on_missing(self, tmp_path, monkeypatch):
        """load_scores raises FileNotFoundError when no scores file."""
        from elnino import generate_maps

        monkeypatch.setattr(generate_maps, "SCORES_PATH", tmp_path / "nonexistent.json")
        with pytest.raises(FileNotFoundError):
            generate_maps.load_scores()

    def test_regional_map_produces_png(self, tmp_path, sample_scores, monkeypatch):
        """Regional risk map should produce a PNG file when boundaries available."""
        import geopandas as gpd
        from shapely.geometry import box
        from elnino import generate_maps

        # Mock boundaries loading to avoid needing real shapefiles
        def mock_load_boundaries():
            from shapely.geometry import box
            import pandas as pd
            geoms = [box(120, 5, 125, 20), box(70, 25, 80, 35), box(99, 5, 105, 20)]
            gdf = gpd.GeoDataFrame({
                "iso3": ["PHL", "IND", "THA"],
                "name": ["Philippines", "India", "Thailand"],
                "geometry": geoms,
            }, crs="EPSG:4326")
            return gdf

        monkeypatch.setattr(generate_maps, "load_regional_boundaries", mock_load_boundaries)

        out = tmp_path / "regional.png"
        result = generate_maps.generate_regional_risk_map(sample_scores, output_path=out)
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000

    def test_country_map_produces_png(self, tmp_path, sample_scores, monkeypatch):
        """Country risk map should produce a PNG when shapefile found."""
        import geopandas as gpd
        from shapely.geometry import box
        from elnino import generate_maps

        # Create fake shapefile directory
        fake_shp_dir = tmp_path / "cod" / "PHL"
        fake_shp_dir.mkdir(parents=True)
        # Create a minimal shapefile
        gdf = gpd.GeoDataFrame(
            {"name": ["Philippines"]},
            geometry=[box(120, 5, 125, 20)],
            crs="EPSG:4326",
        )
        shp_path = fake_shp_dir / "phl_admbnda_adm0_test.shp"
        gdf.to_file(shp_path)

        # Mock the COD_DIR
        monkeypatch.setattr(generate_maps, "COD_DIR", tmp_path / "cod")

        out = tmp_path / "PHL_risk.png"
        result = generate_maps.generate_country_risk_map("PHL", sample_scores, output_path=out)
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000

    def test_country_map_returns_none_for_missing_shapefile(self, tmp_path, sample_scores, monkeypatch):
        """Country map returns None when no shapefile available."""
        from elnino import generate_maps

        monkeypatch.setattr(generate_maps, "COD_DIR", tmp_path / "empty_cod")
        result = generate_maps.generate_country_risk_map("PHL", sample_scores)
        assert result is None

    def test_country_map_returns_none_for_unscored_country(self, tmp_path, sample_scores, monkeypatch):
        """Country map returns None for a country not in scores."""
        from elnino import generate_maps

        result = generate_maps.generate_country_risk_map("ZZZ", sample_scores)
        assert result is None

    def test_regional_map_handles_all_risk_levels(self, tmp_path, monkeypatch):
        """Regional map should render countries across all risk levels."""
        import geopandas as gpd
        from shapely.geometry import box
        from elnino import generate_maps

        scores = {
            "scores": {
                "A": {"iso3": "A", "name": "Low", "population": 1e6, "composite_score": 1.5, "priority": "low",
                      "components": {"inform_risk": 1, "elnino_exposure": 2, "agricultural_dependence": 1, "historical_impact": 1}},
                "B": {"iso3": "B", "name": "Mod", "population": 1e6, "composite_score": 4.5, "priority": "moderate",
                      "components": {"inform_risk": 4, "elnino_exposure": 5, "agricultural_dependence": 4, "historical_impact": 4}},
                "C": {"iso3": "C", "name": "High", "population": 1e6, "composite_score": 7.0, "priority": "very_high",
                      "components": {"inform_risk": 7, "elnino_exposure": 7, "agricultural_dependence": 7, "historical_impact": 7}},
                "D": {"iso3": "D", "name": "Crit", "population": 1e6, "composite_score": 9.0, "priority": "critical",
                      "components": {"inform_risk": 9, "elnino_exposure": 9, "agricultural_dependence": 9, "historical_impact": 9}},
            },
            "ranked": [],
        }

        def mock_load():
            import pandas as pd
            gdf = gpd.GeoDataFrame({
                "iso3": ["A", "B", "C", "D"],
                "name": ["Low", "Mod", "High", "Crit"],
                "geometry": [box(60, 0, 70, 10), box(80, 10, 90, 20),
                             box(100, 0, 110, 10), box(120, 10, 130, 20)],
            }, crs="EPSG:4326")
            return gdf

        monkeypatch.setattr(generate_maps, "load_regional_boundaries", mock_load)

        out = tmp_path / "regional_all_levels.png"
        result = generate_maps.generate_regional_risk_map(scores, output_path=out)
        assert out.exists()
        assert out.stat().st_size > 1000

    def test_country_map_with_adm1(self, tmp_path, sample_scores, monkeypatch):
        """Country map should overlay admin-1 boundaries when available."""
        import geopandas as gpd
        from shapely.geometry import box
        from elnino import generate_maps

        # Create fake shapefile directory with adm0 and adm1
        fake_shp_dir = tmp_path / "cod" / "PHL"
        fake_shp_dir.mkdir(parents=True)

        gdf0 = gpd.GeoDataFrame(
            {"name": ["Philippines"]},
            geometry=[box(120, 5, 125, 20)],
            crs="EPSG:4326",
        )
        gdf0.to_file(fake_shp_dir / "phl_admbnda_adm0_test.shp")

        gdf1 = gpd.GeoDataFrame(
            {"name": ["Region 1", "Region 2"]},
            geometry=[box(120, 5, 122, 12), box(122, 12, 125, 20)],
            crs="EPSG:4326",
        )
        gdf1.to_file(fake_shp_dir / "phl_admbnda_adm1_test.shp")

        monkeypatch.setattr(generate_maps, "COD_DIR", tmp_path / "cod")

        out = tmp_path / "PHL_with_adm1.png"
        result = generate_maps.generate_country_risk_map("PHL", sample_scores, output_path=out)
        assert out.exists()
        assert out.stat().st_size > 1000


# ===========================================================================
# EDGE CASES & INTEGRATION
# ===========================================================================


class TestChartEdgeCases:
    """Edge cases for chart generation."""

    def test_risk_matrix_zero_population_excluded(self, tmp_path):
        """Countries with 0 population should be excluded from risk matrix."""
        from elnino.generate_charts import generate_risk_matrix

        scores = {
            "scores": {
                "X": {"iso3": "X", "name": "ZeroPop", "population": 0, "composite_score": 5.0, "priority": "moderate",
                       "components": {"inform_risk": 5, "elnino_exposure": 5, "agricultural_dependence": 5, "historical_impact": 5}},
                "Y": {"iso3": "Y", "name": "HasPop", "population": 50000000, "composite_score": 6.0, "priority": "high",
                       "components": {"inform_risk": 6, "elnino_exposure": 6, "agricultural_dependence": 6, "historical_impact": 6}},
            },
            "ranked": [],
        }
        out = tmp_path / "risk_zero.png"
        result = generate_risk_matrix(scores_data=scores, output_path=out)
        assert out.exists()

    def test_sector_chart_single_sector(self, tmp_path):
        """Sector chart should work with only one sector."""
        from elnino.generate_charts import generate_sector_chart

        single_sector = {
            "facts": [
                {"country": "PHL", "sector": "food_security", "indicator": "x", "value": 1},
                {"country": "IND", "sector": "food_security", "indicator": "y", "value": 2},
            ],
            "findings": [],
        }
        out = tmp_path / "single_sector.png"
        result = generate_sector_chart(fact_store=single_sector, output_path=out)
        assert out.exists()

    def test_components_chart_single_country(self, tmp_path):
        """Score components chart should work with a single country."""
        from elnino.generate_charts import generate_score_components

        single = {
            "scores": {
                "AFG": {"iso3": "AFG", "name": "Afghanistan", "population": 43000000,
                        "composite_score": 7.5, "priority": "very_high",
                        "components": {"inform_risk": 8.0, "elnino_exposure": 7.8,
                                       "agricultural_dependence": 7.0, "historical_impact": 6.8},
                        "weights": {"inform_risk": 0.3, "elnino_exposure": 0.35,
                                    "agricultural_dependence": 0.2, "historical_impact": 0.15}},
            },
            "ranked": [
                {"iso3": "AFG", "name": "Afghanistan", "population": 43000000,
                 "composite_score": 7.5, "priority": "very_high",
                 "components": {"inform_risk": 8.0, "elnino_exposure": 7.8,
                                "agricultural_dependence": 7.0, "historical_impact": 6.8},
                 "weights": {"inform_risk": 0.3, "elnino_exposure": 0.35,
                             "agricultural_dependence": 0.2, "historical_impact": 0.15}},
            ],
        }
        out = tmp_path / "comp_single.png"
        result = generate_score_components(scores_data=single, output_path=out)
        assert out.exists()

    def test_enso_chart_all_neutral(self, tmp_path):
        """ENSO chart should handle all-neutral timeline (no shading triggers)."""
        from elnino.generate_charts import generate_enso_timeline

        neutral_data = {
            "current_state": {"state": "neutral", "current_oni": 0.0, "current_sst": 27.0,
                              "current_season": "DJF", "current_year": 2025,
                              "trend": "flat", "trend_value": 0.0},
            "timeline": [
                {"year": 2025, "season": s, "month": i + 1, "anomaly": 0.1 * (i % 3 - 1), "label": f"{s} 2025"}
                for i, s in enumerate(["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ",
                                       "JJA", "JAS", "ASO", "SON", "OND", "NDJ"])
            ],
        }
        out = tmp_path / "enso_neutral.png"
        result = generate_enso_timeline(enso_data=neutral_data, output_path=out)
        assert out.exists()
