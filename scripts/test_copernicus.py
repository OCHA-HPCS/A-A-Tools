"""Tests for process_copernicus.py — validate Copernicus EMS satellite damage
data processing: row counts, column renames, spatial join, coordinate fidelity,
summary accuracy, and GeoJSON/CSV consistency.

Run:  pytest scripts/test_copernicus.py -v
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from process_copernicus import (
    DAMAGE_ORDER,
    OUT_DIR,
    SHP_BUILTUP,
    SHP_DIR,
    SHP_OBSERVED,
    SHP_TRANSPORT,
    load_builtup,
    load_observed,
    load_transport,
    spatial_join_admin,
    build_builtup_summary,
    build_observed_summary,
)

PROC = OUT_DIR

# ── Source counts (ground truth from raw shapefiles) ──
EXPECTED_BUILTUP = 413
EXPECTED_TRANSPORT = 354
EXPECTED_OBSERVED = 1206


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def src_builtup():
    return gpd.read_file(SHP_BUILTUP)


@pytest.fixture(scope="module")
def src_transport():
    return gpd.read_file(SHP_TRANSPORT)


@pytest.fixture(scope="module")
def src_observed():
    return gpd.read_file(SHP_OBSERVED)


@pytest.fixture(scope="module")
def builtup():
    return load_builtup()


@pytest.fixture(scope="module")
def transport():
    return load_transport()


@pytest.fixture(scope="module")
def observed():
    return load_observed()


@pytest.fixture(scope="module")
def builtup_joined(builtup):
    return spatial_join_admin(builtup)


@pytest.fixture(scope="module")
def csv_builtup():
    return pd.read_csv(PROC / "copernicus_builtup_damage.csv")


@pytest.fixture(scope="module")
def csv_transport():
    return pd.read_csv(PROC / "copernicus_transport_damage.csv")


@pytest.fixture(scope="module")
def csv_observed():
    return pd.read_csv(PROC / "copernicus_observed_areas.csv")


@pytest.fixture(scope="module")
def geojson_builtup():
    return gpd.read_file(PROC / "copernicus_builtup_damage.geojson")


@pytest.fixture(scope="module")
def summary_json():
    with open(PROC / "copernicus_summary.json") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def summary_builtup():
    return pd.read_csv(PROC / "summary_builtup_damage.csv")


# ---------------------------------------------------------------------------
# 1. Row-count integrity — no rows lost or duplicated
# ---------------------------------------------------------------------------

class TestRowCounts:
    def test_builtup_source_count(self, src_builtup):
        assert len(src_builtup) == EXPECTED_BUILTUP

    def test_builtup_loader_preserves_rows(self, builtup):
        assert len(builtup) == EXPECTED_BUILTUP

    def test_builtup_csv_preserves_rows(self, csv_builtup):
        assert len(csv_builtup) == EXPECTED_BUILTUP

    def test_builtup_geojson_preserves_rows(self, geojson_builtup):
        assert len(geojson_builtup) == EXPECTED_BUILTUP

    def test_transport_source_count(self, src_transport):
        assert len(src_transport) == EXPECTED_TRANSPORT

    def test_transport_csv_preserves_rows(self, csv_transport):
        assert len(csv_transport) == EXPECTED_TRANSPORT

    def test_observed_source_count(self, src_observed):
        assert len(src_observed) == EXPECTED_OBSERVED

    def test_observed_csv_preserves_rows(self, csv_observed):
        assert len(csv_observed) == EXPECTED_OBSERVED


# ---------------------------------------------------------------------------
# 2. Column renames — Copernicus EMS fields mapped correctly
# ---------------------------------------------------------------------------

class TestColumnRenames:
    EXPECTED_BUILTUP_COLS = {
        "object_type", "name", "info", "object_category",
        "damage_grade", "detection_method", "notation",
        "origin_source_id", "damage_source_id", "cd_value",
        "latitude", "longitude",
    }

    EXPECTED_OBSERVED_COLS = {
        "event_type", "observation_type", "detection_method",
        "notation", "damage_source_id", "area_hectares",
    }

    def test_builtup_has_renamed_columns(self, builtup):
        assert self.EXPECTED_BUILTUP_COLS.issubset(builtup.columns)

    def test_builtup_no_old_columns(self, builtup):
        old_names = {"obj_type", "simplified", "damage_gra", "det_method",
                     "or_src_id", "dmg_src_id"}
        assert old_names.isdisjoint(builtup.columns)

    def test_observed_has_renamed_columns(self, observed):
        assert self.EXPECTED_OBSERVED_COLS.issubset(observed.columns)

    def test_observed_no_old_columns(self, observed):
        old_names = {"obj_desc", "det_method", "dmg_src_id"}
        assert old_names.isdisjoint(observed.columns)


# ---------------------------------------------------------------------------
# 3. Damage grade values — no unexpected categories
# ---------------------------------------------------------------------------

class TestDamageGrades:
    VALID_GRADES = {"Destroyed", "Damaged", "Possibly damaged"}

    def test_only_valid_grades(self, builtup):
        actual = set(builtup["damage_grade"].unique())
        assert actual == self.VALID_GRADES

    def test_csv_matches_source_grades(self, csv_builtup, src_builtup):
        assert set(csv_builtup["damage_grade"].unique()) == set(
            src_builtup["damage_gra"].unique()
        )

    def test_grade_counts_match_source(self, builtup, src_builtup):
        for grade in self.VALID_GRADES:
            proc_n = (builtup["damage_grade"] == grade).sum()
            src_n = (src_builtup["damage_gra"] == grade).sum()
            assert proc_n == src_n, f"{grade}: {proc_n} != {src_n}"

    def test_destroyed_count(self, builtup):
        assert (builtup["damage_grade"] == "Destroyed").sum() == 72

    def test_damaged_count(self, builtup):
        assert (builtup["damage_grade"] == "Damaged").sum() == 185

    def test_possibly_damaged_count(self, builtup):
        assert (builtup["damage_grade"] == "Possibly damaged").sum() == 156


# ---------------------------------------------------------------------------
# 4. Object categories — building types preserved
# ---------------------------------------------------------------------------

class TestObjectCategories:
    VALID_CATEGORIES = {"Residential", "Unclassified", "Not Applicable",
                        "Non residential"}

    def test_valid_categories(self, builtup):
        assert set(builtup["object_category"].unique()) == self.VALID_CATEGORIES

    def test_residential_count(self, builtup):
        assert (builtup["object_category"] == "Residential").sum() == 211

    def test_unclassified_count(self, builtup):
        assert (builtup["object_category"] == "Unclassified").sum() == 153


# ---------------------------------------------------------------------------
# 5. Coordinate fidelity — lat/lon match source geometry exactly
# ---------------------------------------------------------------------------

class TestCoordinates:
    def test_latitude_added(self, builtup):
        assert "latitude" in builtup.columns
        assert builtup["latitude"].notna().all()

    def test_longitude_added(self, builtup):
        assert "longitude" in builtup.columns
        assert builtup["longitude"].notna().all()

    def test_lat_matches_geometry(self, builtup):
        assert (builtup["latitude"] == builtup.geometry.y).all()

    def test_lon_matches_geometry(self, builtup):
        assert (builtup["longitude"] == builtup.geometry.x).all()

    def test_all_points_in_chuuk_bbox(self, builtup):
        """All points should be within Chuuk Lagoon area."""
        assert builtup["latitude"].between(7.2, 7.6).all()
        assert builtup["longitude"].between(151.7, 152.0).all()

    def test_csv_coords_match_geojson(self, csv_builtup, geojson_builtup):
        csv_lats = csv_builtup["latitude"].values
        geo_lats = geojson_builtup.geometry.y.values
        assert pytest.approx(csv_lats, abs=1e-5) == geo_lats

    def test_crs_is_4326(self, builtup):
        assert builtup.crs.to_epsg() == 4326


# ---------------------------------------------------------------------------
# 6. Spatial join — admin boundary attribution
# ---------------------------------------------------------------------------

class TestSpatialJoin:
    def test_join_adds_adm1_columns(self, builtup_joined):
        assert "ADM1_PCODE" in builtup_joined.columns
        assert "ADM1NAME" in builtup_joined.columns

    def test_join_preserves_row_count(self, builtup_joined):
        assert len(builtup_joined) == EXPECTED_BUILTUP

    def test_most_points_in_chuuk(self, builtup_joined):
        chuuk_count = (builtup_joined["ADM1NAME"] == "Chuuk").sum()
        assert chuuk_count >= 400, f"Only {chuuk_count} of {EXPECTED_BUILTUP} in Chuuk"

    def test_matched_points_are_chuuk(self, builtup_joined):
        matched = builtup_joined[builtup_joined["ADM1NAME"].notna()]
        assert (matched["ADM1NAME"] == "Chuuk").all()

    def test_unmatched_count_small(self, builtup_joined):
        """Points outside ADM1 polygons (coastal) should be few."""
        nulls = builtup_joined["ADM1NAME"].isna().sum()
        assert nulls <= 15, f"{nulls} unmatched — too many for coastal edge cases"


# ---------------------------------------------------------------------------
# 7. Transport layer
# ---------------------------------------------------------------------------

class TestTransport:
    def test_length_column_added(self, transport):
        assert "length_m" in transport.columns

    def test_all_lengths_positive(self, transport):
        assert (transport["length_m"] > 0).all()

    def test_total_length_reasonable(self, transport):
        total_km = transport["length_m"].sum() / 1000
        assert 50 < total_km < 200, f"Total {total_km:.1f} km outside expected range"

    def test_csv_has_wkt_geometry(self, csv_transport):
        assert "geometry_wkt" in csv_transport.columns
        assert csv_transport["geometry_wkt"].notna().all()

    def test_csv_wkt_starts_with_linestring(self, csv_transport):
        assert csv_transport["geometry_wkt"].str.startswith("LINESTRING").all()


# ---------------------------------------------------------------------------
# 8. Observed area layer
# ---------------------------------------------------------------------------

class TestObservedArea:
    def test_observation_types(self, observed):
        expected = {"Other", "Landslide"}
        assert set(observed["observation_type"].unique()) == expected

    def test_area_column_present(self, observed):
        assert "area_hectares" in observed.columns

    def test_areas_non_negative(self, observed):
        assert (observed["area_hectares"] >= 0).all()

    def test_tree_loss_dominates(self, observed):
        tree = (observed["observation_type"] == "Other").sum()
        assert tree > 1000

    def test_landslide_count(self, observed):
        assert (observed["observation_type"] == "Landslide").sum() == 45


# ---------------------------------------------------------------------------
# 9. Summary CSV tables
# ---------------------------------------------------------------------------

class TestSummaryCSV:
    def test_builtup_summary_has_all_row(self, summary_builtup):
        assert "ALL" in summary_builtup["object_category"].values

    def test_builtup_summary_total_matches(self, summary_builtup):
        all_row = summary_builtup[summary_builtup["object_category"] == "ALL"]
        assert all_row["total"].values[0] == EXPECTED_BUILTUP

    def test_builtup_summary_grade_columns(self, summary_builtup):
        for col in ["destroyed", "damaged", "possibly_damaged"]:
            assert col in summary_builtup.columns

    def test_builtup_summary_grades_sum_to_total(self, summary_builtup):
        all_row = summary_builtup[summary_builtup["object_category"] == "ALL"].iloc[0]
        grade_sum = all_row["destroyed"] + all_row["damaged"] + all_row["possibly_damaged"]
        assert grade_sum == all_row["total"]

    def test_observed_summary_exists(self):
        df = pd.read_csv(PROC / "summary_observed_areas.csv")
        assert len(df) == 2  # Other + Landslide


# ---------------------------------------------------------------------------
# 10. Summary JSON integrity
# ---------------------------------------------------------------------------

class TestSummaryJSON:
    def test_has_required_keys(self, summary_json):
        for key in ["source", "slug", "crs", "bounding_box", "layers"]:
            assert key in summary_json

    def test_source_is_copernicus(self, summary_json):
        assert summary_json["source"] == "Copernicus EMS"

    def test_slug_correct(self, summary_json):
        assert summary_json["slug"] == "sinlaku-fsm"

    def test_crs_correct(self, summary_json):
        assert summary_json["crs"] == "EPSG:4326"

    def test_builtup_count_matches(self, summary_json):
        assert summary_json["layers"]["builtup_points"]["count"] == EXPECTED_BUILTUP

    def test_transport_count_matches(self, summary_json):
        assert summary_json["layers"]["transport_lines"]["count"] == EXPECTED_TRANSPORT

    def test_observed_count_matches(self, summary_json):
        assert summary_json["layers"]["observed_area"]["count"] == EXPECTED_OBSERVED

    def test_damage_breakdown_sums_to_total(self, summary_json):
        bp = summary_json["layers"]["builtup_points"]
        grade_sum = sum(bp["damage_breakdown"].values())
        assert grade_sum == bp["count"]

    def test_bbox_in_chuuk(self, summary_json):
        bb = summary_json["bounding_box"]
        assert 151.7 < bb["min_lon"] < 152.0
        assert 7.2 < bb["min_lat"] < 7.5
        assert bb["max_lon"] > bb["min_lon"]
        assert bb["max_lat"] > bb["min_lat"]

    def test_transport_total_length_positive(self, summary_json):
        length = summary_json["layers"]["transport_lines"]["total_length_m"]
        assert length > 0

    def test_observed_total_area_positive(self, summary_json):
        area = summary_json["layers"]["observed_area"]["total_area_ha"]
        assert area > 0


# ---------------------------------------------------------------------------
# 11. Cross-format consistency
# ---------------------------------------------------------------------------

class TestCrossFormat:
    def test_csv_geojson_same_damage_distribution(self, csv_builtup, geojson_builtup):
        csv_counts = csv_builtup["damage_grade"].value_counts().sort_index()
        geo_counts = geojson_builtup["damage_grade"].value_counts().sort_index()
        assert csv_counts.equals(geo_counts)

    def test_csv_matches_json_destroyed(self, csv_builtup, summary_json):
        csv_n = (csv_builtup["damage_grade"] == "Destroyed").sum()
        json_n = summary_json["layers"]["builtup_points"]["damage_breakdown"]["Destroyed"]
        assert csv_n == json_n

    def test_csv_matches_json_damaged(self, csv_builtup, summary_json):
        csv_n = (csv_builtup["damage_grade"] == "Damaged").sum()
        json_n = summary_json["layers"]["builtup_points"]["damage_breakdown"]["Damaged"]
        assert csv_n == json_n
