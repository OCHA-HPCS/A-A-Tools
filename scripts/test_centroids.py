"""Tests for GIS centroid validation — ensure no coordinates plot outside FSM.

Validates that:
  - All centroid_lat/centroid_lon values fall within FSM bounding box
  - Records with bad GPS (e.g. Pennsylvania) get corrected centroids
  - centroid_source field correctly indicates data origin
  - Original (uncorrected) values are preserved in separate fields
"""

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from analyze_ida import load_ida, si

# FSM bounding box (same as in sheet_gis.py)
FSM_LAT_MIN, FSM_LAT_MAX = 0.0, 15.0
FSM_LON_MIN, FSM_LON_MAX = 130.0, 170.0

BOUNDARIES = ROOT / "data" / "boundaries" / "fsm"
CENTROIDS_CSV = BOUNDARIES / "fsm_adm2_centroids.csv"


def _in_fsm_bbox(lat, lon):
    """Return True if lat/lon falls within the FSM bounding box."""
    return (FSM_LAT_MIN <= lat <= FSM_LAT_MAX and
            FSM_LON_MIN <= lon <= FSM_LON_MAX)


class TestRawGPSValues:
    """Verify we can detect bad GPS values in the raw IDA data."""

    @pytest.fixture(scope="class")
    def sinlaku(self):
        recs = load_ida()
        return [r for r in recs if r["category"] == "Sinlaku"]

    def test_some_gps_values_present(self, sinlaku):
        """At least some records have GPS coordinates."""
        with_gps = [r for r in sinlaku if r.get("lat") and r.get("lon")]
        assert len(with_gps) >= 30, \
            f"Only {len(with_gps)} records have GPS"

    def test_detect_bad_gps_romanum(self, sinlaku):
        """Romanum GPS is known to point to Pennsylvania (41.1°N, -78.8°W)."""
        rom = [r for r in sinlaku
               if r["municipality"].strip() == "Romanum"]
        assert len(rom) >= 1
        r = rom[0]
        lat = float(r["lat"]) if r.get("lat") else None
        if lat is not None:
            lon = float(r["lon"])
            # This should be OUTSIDE FSM bbox — confirming the known issue
            assert not _in_fsm_bbox(lat, lon), \
                "Romanum GPS unexpectedly within FSM — issue may be fixed in source"

    def test_detect_bad_gps_udot(self, sinlaku):
        """Udot GPS is known to point to Pennsylvania (41.1°N, -78.8°W)."""
        udot = [r for r in sinlaku
                if r["municipality"].strip() == "Udot"]
        assert len(udot) >= 1
        r = udot[0]
        lat = float(r["lat"]) if r.get("lat") else None
        if lat is not None:
            lon = float(r["lon"])
            assert not _in_fsm_bbox(lat, lon), \
                "Udot GPS unexpectedly within FSM — issue may be fixed in source"

    def test_most_gps_valid(self, sinlaku):
        """Majority of GPS points should be valid FSM coordinates."""
        valid = 0
        total = 0
        for r in sinlaku:
            if r.get("lat") and r.get("lon"):
                total += 1
                try:
                    lat = float(r["lat"])
                    lon = float(r["lon"])
                    if _in_fsm_bbox(lat, lon):
                        valid += 1
                except ValueError:
                    pass
        assert total > 0
        pct = valid / total * 100
        assert pct >= 90, \
            f"Only {pct:.0f}% of GPS points valid ({valid}/{total})"

    def test_bad_gps_count(self, sinlaku):
        """Exactly 2 records should have bad GPS (Romanum, Udot)."""
        bad = []
        for r in sinlaku:
            if r.get("lat") and r.get("lon"):
                try:
                    lat = float(r["lat"])
                    lon = float(r["lon"])
                    if not _in_fsm_bbox(lat, lon):
                        bad.append(r["municipality"].strip())
                except ValueError:
                    pass
        assert len(bad) == 2, \
            f"Expected 2 bad GPS records, got {len(bad)}: {bad}"
        assert "Romanum" in bad
        assert "Udot" in bad


class TestCentroidReferenceFile:
    """Validate the ADM2 centroid reference CSV."""

    def test_centroids_csv_exists(self):
        assert CENTROIDS_CSV.exists(), \
            f"Missing: {CENTROIDS_CSV}"

    def test_centroids_csv_has_chuuk(self):
        """Should have all 40 Chuuk municipalities."""
        with open(CENTROIDS_CSV, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        chuuk = [r for r in rows if r["adm1_pcode"] == "FM2"]
        assert len(chuuk) == 40, \
            f"Expected 40 Chuuk centroids, got {len(chuuk)}"

    def test_centroids_all_in_fsm(self):
        """All reference centroids must be within FSM bbox."""
        with open(CENTROIDS_CSV, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                lat = float(row["centroid_lat"])
                lon = float(row["centroid_lon"])
                assert _in_fsm_bbox(lat, lon), \
                    f"{row['adm2_name']} ({row['adm2_pcode']}): " \
                    f"lat={lat}, lon={lon} outside FSM"

    def test_centroids_have_75_rows(self):
        """Should have all 75 FSM municipalities."""
        with open(CENTROIDS_CSV, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 75, f"Expected 75 rows, got {len(rows)}"

    def test_known_centroids_reasonable(self):
        """Spot-check: Weno should be roughly 7.44°N, 151.85°E."""
        with open(CENTROIDS_CSV, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["adm2_pcode"] == "FM201":  # Weno
                    lat = float(row["centroid_lat"])
                    lon = float(row["centroid_lon"])
                    assert 7.3 <= lat <= 7.5, f"Weno lat={lat}"
                    assert 151.7 <= lon <= 152.0, f"Weno lon={lon}"
                    return
        pytest.fail("FM201 (Weno) not found in centroids CSV")


class TestGISExportCentroids:
    """Validate centroid fields in the GIS export output.

    These tests run the pipeline and check the Excel output.
    """

    @pytest.fixture(scope="class")
    def gis_ws(self):
        """Generate Excel and return the GIS_Export worksheet."""
        from analyze_ida import main
        main()
        from openpyxl import load_workbook
        from ida.core import GIS_OUT_PATH
        # Use the static-name output
        static_path = GIS_OUT_PATH.parent / "IDA_GIS_Export.xlsx"
        if static_path.exists():
            path = static_path
        else:
            path = GIS_OUT_PATH
        wb = load_workbook(path, read_only=True)
        ws = wb["GIS_Export"]
        yield ws
        wb.close()

    @pytest.fixture(scope="class")
    def gis_rows(self, gis_ws):
        """Parse GIS export into list of dicts."""
        ws = gis_ws
        headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
        rows = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] is None:
                break
            rows.append(dict(zip(headers, row)))
        return rows

    def test_has_centroid_fields(self, gis_rows):
        """GIS export should have validated + original + source fields."""
        if not gis_rows:
            pytest.skip("No GIS rows")
        r = gis_rows[0]
        assert "centroid_lat" in r
        assert "centroid_lon" in r
        assert "centroid_lat_original" in r
        assert "centroid_lon_original" in r
        assert "centroid_source" in r

    def test_validated_centroids_all_in_fsm(self, gis_rows):
        """All validated centroid_lat/lon must be within FSM bbox."""
        for r in gis_rows:
            lat = r.get("centroid_lat")
            lon = r.get("centroid_lon")
            if lat is not None and lon is not None:
                assert _in_fsm_bbox(float(lat), float(lon)), \
                    f"{r['adm2_name']} ({r['adm2_pcode']}): " \
                    f"centroid_lat={lat}, centroid_lon={lon} OUTSIDE FSM"

    def test_romanum_corrected(self, gis_rows):
        """Romanum should have corrected centroid, not Pennsylvania."""
        rom = [r for r in gis_rows if r.get("adm2_name") == "Romanum"]
        assert len(rom) == 1
        r = rom[0]
        lat = r["centroid_lat"]
        lon = r["centroid_lon"]
        assert lat is not None
        assert _in_fsm_bbox(float(lat), float(lon)), \
            f"Romanum validated centroid still bad: {lat}, {lon}"
        # Original should preserve the bad value
        lat_orig = r.get("centroid_lat_original")
        if lat_orig is not None:
            assert not _in_fsm_bbox(float(lat_orig),
                                    float(r["centroid_lon_original"])), \
                "Romanum original should be the bad Pennsylvania value"
        # Source should indicate correction
        assert "corrected" in str(r.get("centroid_source", "")).lower()

    def test_udot_corrected(self, gis_rows):
        """Udot should have corrected centroid, not Pennsylvania."""
        udot = [r for r in gis_rows if r.get("adm2_name") == "Udot"]
        assert len(udot) == 1
        r = udot[0]
        lat = r["centroid_lat"]
        lon = r["centroid_lon"]
        assert lat is not None
        assert _in_fsm_bbox(float(lat), float(lon)), \
            f"Udot validated centroid still bad: {lat}, {lon}"
        assert "corrected" in str(r.get("centroid_source", "")).lower()

    def test_weno_gps_source(self, gis_rows):
        """Weno has valid GPS — source should be 'gps'."""
        weno = [r for r in gis_rows if r.get("adm2_name") == "Weno"]
        assert len(weno) == 1
        r = weno[0]
        src = str(r.get("centroid_source", ""))
        assert "gps" in src.lower(), \
            f"Weno centroid_source should be gps, got: {src}"
        # Validated and original should be the same for good GPS
        assert r["centroid_lat"] == r.get("centroid_lat_original") or \
            abs(float(r["centroid_lat"]) -
                float(r["centroid_lat_original"])) < 0.001

    def test_no_municipality_without_centroid(self, gis_rows):
        """All Chuuk municipalities should have a centroid (from GPS or polygon)."""
        chuuk = [r for r in gis_rows
                 if str(r.get("adm1_pcode", "")) == "FM2"]
        missing = [r["adm2_name"] for r in chuuk
                   if r.get("centroid_lat") is None]
        assert len(missing) == 0, \
            f"Municipalities without centroids: {missing}"
