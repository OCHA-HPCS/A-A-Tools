"""Tests for the mapping module — shared helpers, data loading, map generation."""

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # non-interactive backend for CI / headless

import pytest
import geopandas as gpd
import pandas as pd

# Ensure scripts/ is on path
os.chdir(Path(__file__).resolve().parent)

from mapping.core import (
    JIAF_COLORS, JIAF_LABELS, SAT_DAMAGE_COLORS, SSHS_COLORS,
    ADM2_SHP, SEVERITY_CSV, TRACK_CSV, SAT_CSV, SAT_SUMMARY,
    OUTPUT_ROOT, normalize_name,
)
from mapping.boundaries import (
    load_adm2, load_adm1, load_adm0, load_context,
    load_severity, load_population, merge_severity,
)
from mapping.legend import jiaf_legend, sat_damage_legend, sshs_legend
from mapping.labels import add_labels
from mapping.attribution import add_attribution, add_footer, DEFAULT_SOURCES, DEFAULT_DISCLAIMER
from mapping.basemap import (
    add_basemap, add_scalebar, add_north_arrow, add_inset_map,
    TILES_LIGHT, TILES_SAT, TILES_TERRAIN,
)


# ════════════════════════════════════════════════════════════════
# CORE MODULE
# ════════════════════════════════════════════════════════════════

class TestCore:
    def test_jiaf_colors_all_phases(self):
        for p in range(0, 6):
            assert p in JIAF_COLORS

    def test_jiaf_labels_all_phases(self):
        for p in range(0, 6):
            assert p in JIAF_LABELS

    def test_sat_damage_colors_complete(self):
        for grade in ("Destroyed", "Damaged", "Possibly damaged"):
            assert grade in SAT_DAMAGE_COLORS

    def test_sshs_colors_complete(self):
        for cat in ("TD", "TS", "C1", "C2", "C3", "C4", "C5", "EX"):
            assert cat in SSHS_COLORS

    def test_paths_exist(self):
        assert ADM2_SHP.exists(), f"ADM2 SHP not found: {ADM2_SHP}"
        assert SEVERITY_CSV.exists(), f"Severity CSV not found: {SEVERITY_CSV}"
        assert TRACK_CSV.exists(), f"Track CSV not found: {TRACK_CSV}"
        assert SAT_CSV.exists(), f"Sat CSV not found: {SAT_CSV}"
        assert SAT_SUMMARY.exists(), f"Sat summary not found: {SAT_SUMMARY}"

    def test_normalize_piis_penau(self):
        assert normalize_name("Piis-Penau") == "PiisPenau"

    def test_normalize_piis_emwar(self):
        assert normalize_name("Piis-Emwar") == "PiisEmwar"

    def test_normalize_passthrough(self):
        assert normalize_name("Weno") == "Weno"
        assert normalize_name("Tonoas") == "Tonoas"


# ════════════════════════════════════════════════════════════════
# BOUNDARIES MODULE
# ════════════════════════════════════════════════════════════════

class TestBoundaries:
    def test_load_adm2_chuuk(self):
        gdf = load_adm2("Chuuk")
        assert len(gdf) == 40
        assert "ADM2_NAME" in gdf.columns
        assert "ADM2_PCODE" in gdf.columns
        assert "geometry" in gdf.columns

    def test_load_adm2_crs(self):
        gdf = load_adm2()
        assert gdf.crs is not None
        assert gdf.crs.to_epsg() == 4326

    def test_load_adm2_required_columns(self):
        gdf = load_adm2()
        for col in ("ADM2_NAME", "ADM2_PCODE", "ADM1NAME",
                     "MAIN_OUTER", "GROUP", "SUB_GROUP"):
            assert col in gdf.columns, f"Missing column: {col}"

    def test_load_adm1(self):
        gdf = load_adm1()
        assert len(gdf) == 4
        assert "shapeName" in gdf.columns

    def test_load_adm0(self):
        gdf = load_adm0()
        assert len(gdf) >= 1

    def test_load_context(self):
        ctx = load_context()
        assert "guam" in ctx
        assert "cnmi" in ctx
        assert len(ctx["guam"]) >= 1
        assert len(ctx["cnmi"]) >= 1


class TestSeverity:
    def test_load_severity_row_count(self):
        df = load_severity()
        assert len(df) == 40

    def test_load_severity_columns(self):
        df = load_severity()
        for col in ("adm2_name", "adm2_name_shp", "adm2_pcode",
                     "severity_phase"):
            assert col in df.columns, f"Missing: {col}"

    def test_load_severity_phases_valid(self):
        df = load_severity()
        assert df["severity_phase"].between(1, 5).all()

    def test_load_severity_name_normalization(self):
        df = load_severity()
        shp_names = set(df["adm2_name_shp"])
        assert "PiisPenau" in shp_names
        assert "PiisEmwar" in shp_names
        assert "Piis-Penau" not in shp_names

    def test_merge_severity_all_matched(self):
        gdf = load_adm2()
        merged = merge_severity(gdf)
        assert len(merged) == 40
        assert (merged["severity_phase"] > 0).all(), \
            "Some municipalities unmatched after merge"

    def test_merge_severity_phase_range(self):
        merged = merge_severity(load_adm2())
        assert merged["severity_phase"].between(1, 5).all()


class TestPopulation:
    def test_load_population(self):
        df = load_population()
        assert len(df) >= 40  # 75 total FSM, 40 Chuuk
        assert "ADM2_PCODE" in df.columns
        assert "pop_total" in df.columns


# ════════════════════════════════════════════════════════════════
# TRACK DATA
# ════════════════════════════════════════════════════════════════

class TestTrackData:
    def test_track_csv_loads(self):
        df = pd.read_csv(TRACK_CSV)
        assert len(df) >= 20

    def test_track_csv_columns(self):
        df = pd.read_csv(TRACK_CSV)
        for col in ("lat", "lon", "datetime", "category",
                     "wind_kt", "wind_kmh"):
            assert col in df.columns, f"Missing: {col}"

    def test_track_csv_lat_lon_range(self):
        df = pd.read_csv(TRACK_CSV)
        assert df["lat"].between(-10, 30).all()
        assert df["lon"].between(140, 175).all()


# ════════════════════════════════════════════════════════════════
# SATELLITE DATA
# ════════════════════════════════════════════════════════════════

class TestSatelliteData:
    def test_sat_csv_loads(self):
        df = pd.read_csv(SAT_CSV)
        assert len(df) == 413

    def test_sat_csv_columns(self):
        df = pd.read_csv(SAT_CSV)
        for col in ("latitude", "longitude", "damage_grade",
                     "object_category"):
            assert col in df.columns, f"Missing: {col}"

    def test_sat_damage_grades(self):
        df = pd.read_csv(SAT_CSV)
        grades = set(df["damage_grade"].unique())
        assert grades == {"Destroyed", "Damaged", "Possibly damaged"}

    def test_sat_summary_json(self):
        data = json.loads(SAT_SUMMARY.read_text())
        assert data["layers"]["builtup_points"]["count"] == 413

    def test_sat_coords_in_chuuk(self):
        df = pd.read_csv(SAT_CSV)
        assert df["latitude"].between(7.0, 8.0).all()
        assert df["longitude"].between(151.0, 152.5).all()


# ════════════════════════════════════════════════════════════════
# LEGEND / LABEL / ATTRIBUTION (smoke tests)
# ════════════════════════════════════════════════════════════════

class TestVisualizationHelpers:
    def test_jiaf_legend_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        jiaf_legend(ax)
        assert ax.get_legend() is not None
        plt.close(fig)

    def test_sat_damage_legend_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        sat_damage_legend(ax)
        assert ax.get_legend() is not None
        plt.close(fig)

    def test_sshs_legend_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        sshs_legend(ax)
        assert ax.get_legend() is not None
        plt.close(fig)

    def test_add_labels_smoke(self):
        import matplotlib.pyplot as plt
        gdf = load_adm2()
        fig, ax = plt.subplots()
        gdf.plot(ax=ax)
        add_labels(ax, gdf, adjust=False)
        plt.close(fig)

    def test_add_attribution_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        add_attribution(fig)
        plt.close(fig)

    def test_add_labels_halo_smoke(self):
        import matplotlib.pyplot as plt
        gdf = load_adm2()
        fig, ax = plt.subplots()
        gdf.plot(ax=ax)
        add_labels(ax, gdf, adjust=False, halo=True)
        plt.close(fig)

    def test_add_labels_no_halo_smoke(self):
        import matplotlib.pyplot as plt
        gdf = load_adm2()
        fig, ax = plt.subplots()
        gdf.plot(ax=ax)
        add_labels(ax, gdf, adjust=False, halo=False)
        plt.close(fig)


# ════════════════════════════════════════════════════════════════
# BASEMAP HELPERS
# ════════════════════════════════════════════════════════════════

class TestBasemapHelpers:
    def test_tile_constants_are_strings(self):
        assert isinstance(TILES_LIGHT, str)
        assert isinstance(TILES_SAT, str)
        assert isinstance(TILES_TERRAIN, str)

    def test_add_basemap_no_network(self):
        """add_basemap should not raise even with no internet (alpha=0)."""
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        ax.set_xlim(151.0, 152.0)
        ax.set_ylim(7.0, 8.0)
        # Pass zoom=1 to avoid heavy tile download
        add_basemap(ax, source=TILES_LIGHT, zoom=1, alpha=0.0)
        plt.close(fig)

    def test_add_scalebar_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        ax.set_xlim(151.0, 152.0)
        ax.set_ylim(7.0, 8.0)
        add_scalebar(ax)
        plt.close(fig)

    def test_add_north_arrow_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        add_north_arrow(ax)
        plt.close(fig)

    def test_add_inset_map_smoke(self):
        import matplotlib.pyplot as plt
        context = load_adm1()
        fig, ax = plt.subplots()
        ax.set_xlim(151.0, 152.0)
        ax.set_ylim(7.0, 8.0)
        add_inset_map(fig, ax, context, (151.3, 7.2, 152.0, 7.8))
        assert len(fig.axes) == 2  # main + inset
        plt.close(fig)


# ════════════════════════════════════════════════════════════════
# FOOTER / ATTRIBUTION EXTENDED
# ════════════════════════════════════════════════════════════════

class TestFooter:
    def test_default_sources_constant(self):
        assert "OCHA" in DEFAULT_SOURCES
        assert "Copernicus" in DEFAULT_SOURCES

    def test_default_disclaimer_constant(self):
        assert "United Nations" in DEFAULT_DISCLAIMER

    def test_add_footer_smoke(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        add_footer(fig, map_id="TEST-01")
        plt.close(fig)

    def test_add_footer_custom_sources(self):
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        add_footer(fig, sources="Custom source", disclaimer="Custom disclaimer")
        plt.close(fig)


# ════════════════════════════════════════════════════════════════
# NO HARDCODED SEVERITY (regression guard)
# ════════════════════════════════════════════════════════════════

class TestNoHardcodedSeverity:
    """Ensure the new mapping module never contains hardcoded severity dicts."""

    def test_no_municipality_severity_dict(self):
        import mapping.core
        import mapping.boundaries
        for mod in (mapping.core, mapping.boundaries):
            src = Path(mod.__file__).read_text()
            assert "MUNICIPALITY_SEVERITY" not in src, \
                f"Hardcoded severity dict found in {mod.__file__}"
