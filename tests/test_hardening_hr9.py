"""Hardening round 9 tests.

HR9: GDACS impact population extraction (per-country/per-buffer), CHD/GDACS
cross-reference integration, source comparison pipeline and report model, and
error handling for API failures.
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# =============================================================================
# HR9.01: GDACS impact population extraction
# =============================================================================


class TestParseImpactPopulation:
    """Tests for GDACSEventFinder._parse_impact_population static method."""

    @pytest.fixture(autouse=True)
    def _import(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder
        self.parse = GDACSEventFinder._parse_impact_population

    def test_extracts_sumpop_from_population_group(self):
        data = {
            "datums": [
                {
                    "alias": "Population",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "SUMPOP50.0", "value": "414587", "valuetype": "Int32"},
                                ]
                            }
                        }
                    ],
                }
            ]
        }
        assert self.parse(data) == 414587

    def test_ignores_non_population_groups(self):
        data = {
            "datums": [
                {
                    "alias": "Wind",
                    "datum": [{"scalars": {"scalar": [{"name": "SUMPOP50.0", "value": "99999"}]}}],
                },
                {
                    "alias": "Population",
                    "datum": [{"scalars": {"scalar": [{"name": "SUMPOP50.0", "value": "42000"}]}}],
                },
            ]
        }
        assert self.parse(data) == 42000

    def test_returns_zero_for_empty_datums(self):
        assert self.parse({"datums": []}) == 0
        assert self.parse({}) == 0

    def test_returns_zero_for_dbnull(self):
        data = {
            "datums": [
                {
                    "alias": "Population",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "SUMPOP50.0", "value": "", "valuetype": "DBNull"},
                                ]
                            }
                        }
                    ],
                }
            ]
        }
        assert self.parse(data) == 0

    def test_handles_missing_scalar_key(self):
        data = {
            "datums": [
                {
                    "alias": "Population",
                    "datum": [{"scalars": {}}],
                }
            ]
        }
        assert self.parse(data) == 0

    def test_handles_non_numeric_value(self):
        data = {
            "datums": [
                {
                    "alias": "Population",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "SUMPOP50.0", "value": "not_a_number"},
                                ]
                            }
                        }
                    ],
                }
            ]
        }
        assert self.parse(data) == 0

    def test_ignores_other_scalar_names(self):
        data = {
            "datums": [
                {
                    "alias": "Population",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "AREA_KM2", "value": "12345"},
                                    {"name": "SUMPOP50.0", "value": "77000"},
                                ]
                            }
                        }
                    ],
                }
            ]
        }
        assert self.parse(data) == 77000


class TestParseCountryPopulation:
    """Tests for GDACSEventFinder._parse_country_population static method."""

    @pytest.fixture(autouse=True)
    def _import(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder
        self.parse = GDACSEventFinder._parse_country_population

    def test_extracts_per_country(self):
        data = {
            "datums": [
                {
                    "alias": "country",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "ISO_3DIGIT", "value": "SLB", "valuetype": "String"},
                                    {"name": "POP_AFFECTED", "value": "60377", "valuetype": "Int32"},
                                ]
                            }
                        },
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "ISO_3DIGIT", "value": "PNG", "valuetype": "String"},
                                    {"name": "POP_AFFECTED", "value": "237023", "valuetype": "Int32"},
                                ]
                            }
                        },
                    ],
                }
            ]
        }
        result = self.parse(data)
        assert result == {"SLB": 60377, "PNG": 237023}

    def test_returns_empty_for_no_country_group(self):
        data = {
            "datums": [
                {"alias": "Population", "datum": [{"scalars": {"scalar": []}}]}
            ]
        }
        assert self.parse(data) == {}

    def test_skips_dbnull_countries(self):
        data = {
            "datums": [
                {
                    "alias": "country",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "ISO_3DIGIT", "value": "FSM", "valuetype": "String"},
                                    {"name": "POP_AFFECTED", "value": "", "valuetype": "DBNull"},
                                ]
                            }
                        },
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "ISO_3DIGIT", "value": "GUM", "valuetype": "String"},
                                    {"name": "POP_AFFECTED", "value": "166535", "valuetype": "Int32"},
                                ]
                            }
                        },
                    ],
                }
            ]
        }
        result = self.parse(data)
        assert "FSM" not in result
        assert result["GUM"] == 166535

    def test_returns_empty_for_empty_datums(self):
        assert self.parse({"datums": []}) == {}
        assert self.parse({}) == {}

    def test_handles_missing_iso3(self):
        data = {
            "datums": [
                {
                    "alias": "country",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "POP_AFFECTED", "value": "5000", "valuetype": "Int32"},
                                ]
                            }
                        },
                    ],
                }
            ]
        }
        assert self.parse(data) == {}

    def test_handles_non_numeric_pop(self):
        data = {
            "datums": [
                {
                    "alias": "country",
                    "datum": [
                        {
                            "scalars": {
                                "scalar": [
                                    {"name": "ISO_3DIGIT", "value": "SLB", "valuetype": "String"},
                                    {"name": "POP_AFFECTED", "value": "bad_val", "valuetype": "String"},
                                ]
                            }
                        },
                    ],
                }
            ]
        }
        assert self.parse(data) == {}


class TestGetImpactPopulation:
    """Tests for GDACSEventFinder.get_impact_population with mocked HTTP."""

    def _make_finder(self, responses: dict):
        """Create a GDACSEventFinder with a mock HTTP getter."""
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder

        def mock_get(url):
            for pattern, body in responses.items():
                if pattern in url:
                    if isinstance(body, Exception):
                        raise body
                    return json.dumps(body) if isinstance(body, dict) else body
            raise ConnectionError(f"Unexpected URL: {url}")

        return GDACSEventFinder(http_getter=mock_get)

    def _event_data_with_impacts(self, buffer_url="http://mock/buffer39"):
        return {
            "properties": {
                "alertlevel": "Orange",
                "severitydata": {"severity": "231.48"},
                "affectedcountries": [{"iso3": "SLB"}, {"iso3": "PNG"}],
                "impacts": [
                    {
                        "source": "JTWC",
                        "resource": {"buffer39": buffer_url},
                    }
                ],
            }
        }

    def _impact_response(self, total=414587, countries=None):
        datums = [
            {
                "alias": "Population",
                "datum": [
                    {
                        "scalars": {
                            "scalar": [
                                {"name": "SUMPOP50.0", "value": str(total)},
                            ]
                        }
                    }
                ],
            }
        ]
        if countries:
            country_datums = []
            for iso3, pop in countries.items():
                country_datums.append({
                    "scalars": {
                        "scalar": [
                            {"name": "ISO_3DIGIT", "value": iso3, "valuetype": "String"},
                            {"name": "POP_AFFECTED", "value": str(pop), "valuetype": "Int32"},
                        ]
                    }
                })
            datums.append({"alias": "country", "datum": country_datums})
        return {"datums": datums}

    def test_full_population_extraction(self):
        impact_body = self._impact_response(414587, {"SLB": 60377, "PNG": 237023})
        finder = self._make_finder({
            "geteventdata": self._event_data_with_impacts("http://mock/buffer39"),
            "buffer39": impact_body,
        })

        result = finder.get_impact_population(1001268, "TC")
        assert result["total"] == 414587
        assert result["by_country"] == {"SLB": 60377, "PNG": 237023}
        assert result["alert_level"] == "Orange"
        assert result["source"] == "JTWC"
        assert "SLB" in result["affected_countries"]

    def test_returns_defaults_on_event_data_failure(self):
        finder = self._make_finder({
            "geteventdata": ConnectionError("timeout"),
        })
        result = finder.get_impact_population(9999, "TC")
        assert result["total"] == 0
        assert result["by_country"] == {}

    def test_handles_missing_impacts(self):
        event_data = {"properties": {"alertlevel": "Green", "impacts": []}}
        finder = self._make_finder({"geteventdata": event_data})
        result = finder.get_impact_population(1234, "TC")
        assert result["total"] == 0
        assert result["alert_level"] == "Green"

    def test_handles_buffer_url_failure(self):
        finder = self._make_finder({
            "geteventdata": self._event_data_with_impacts("http://mock/buffer39"),
            "buffer39": ConnectionError("network error"),
        })
        result = finder.get_impact_population(1234, "TC")
        # Should still have event metadata but zero population
        assert result["total"] == 0
        assert result["alert_level"] == "Orange"

    def test_handles_zero_population(self):
        impact_body = self._impact_response(total=0)
        finder = self._make_finder({
            "geteventdata": self._event_data_with_impacts("http://mock/buffer39"),
            "buffer39": impact_body,
        })
        result = finder.get_impact_population(1234, "TC")
        assert result["total"] == 0


# =============================================================================
# HR9.02/HR9.03: Pipeline cross-reference and report model
# =============================================================================


class TestSourceComparisonPipeline:
    """Tests for _fetch_external_exposure_estimates and report model loading."""

    @pytest.fixture
    def tmp_project(self, tmp_path, monkeypatch):
        """Set up a minimal project structure for pipeline tests."""
        events_dir = tmp_path / "data" / "events" / "test-tc" / "impact"
        events_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "scripts.initial_impact.paths.EVENTS_DIR",
            tmp_path / "data" / "events",
        )
        return tmp_path

    def _write_source_comparison(self, tmp_project, overrides=None):
        """Write a source_comparison.json for testing report model loading."""
        data = {
            "schema_version": "1.0",
            "event_slug": "test-tc",
            "aa_cell": {"population_total": 45000},
            "gdacs": {
                "population_total": 100000,
                "population_country": 30000,
                "population_by_country": {"FSM": 30000, "GUM": 70000},
                "alert_level": "Orange",
                "status": "fetched",
            },
            "chd": {"population_total": 0, "estimates_by_source": {}, "status": "not_found"},
            "comparison": {
                "external_best_estimate": 30000,
                "ratio_aa_to_external": 1.5,
            },
            "warnings": [],
        }
        if overrides:
            for key, val in overrides.items():
                if isinstance(val, dict) and key in data:
                    data[key].update(val)
                else:
                    data[key] = val

        out_path = (
            tmp_project / "data" / "events" / "test-tc" / "impact" / "source_comparison.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return out_path

    def test_report_model_loads_gdacs_country_breakdown(self, tmp_project):
        self._write_source_comparison(tmp_project)
        from scripts.initial_impact.report_model import _load_source_comparison

        comp = _load_source_comparison("test-tc", {})
        assert comp.gdacs_population_total == 100000
        assert comp.gdacs_population_country == 30000
        assert comp.gdacs_population_by_country == {"FSM": 30000, "GUM": 70000}
        assert comp.gdacs_alert_level == "Orange"
        assert comp.state == "matched"

    def test_report_model_no_external_estimate(self, tmp_project):
        self._write_source_comparison(
            tmp_project,
            overrides={
                "gdacs": {"population_total": 0, "status": "fetched"},
                "chd": {"population_total": 0, "status": "fetched"},
            },
        )
        from scripts.initial_impact.report_model import _load_source_comparison

        comp = _load_source_comparison("test-tc", {})
        assert comp.state == "no_external_estimate"

    def test_report_model_not_available(self, tmp_project):
        """No source_comparison.json and no confidence data → not_available."""
        from scripts.initial_impact.report_model import _load_source_comparison

        # Remove the file if it exists
        comp_path = (
            tmp_project / "data" / "events" / "test-tc" / "impact" / "source_comparison.json"
        )
        if comp_path.exists():
            comp_path.unlink()

        comp = _load_source_comparison("test-tc", {})
        assert comp.state == "not_available"

    def test_report_model_chd_only(self, tmp_project):
        self._write_source_comparison(
            tmp_project,
            overrides={
                "gdacs": {"population_total": 0, "status": "error"},
                "chd": {"population_total": 50000, "status": "fetched"},
            },
        )
        from scripts.initial_impact.report_model import _load_source_comparison

        comp = _load_source_comparison("test-tc", {})
        assert comp.state == "matched"
        assert comp.chd_population_total == 50000

    def test_comparison_ratio_computation(self, tmp_project):
        self._write_source_comparison(
            tmp_project,
            overrides={
                "comparison": {
                    "external_best_estimate": 60000,
                    "ratio_aa_to_external": 0.75,
                    "ratio_aa_to_gdacs_country": 1.5,
                    "ratio_aa_to_gdacs_total": 0.45,
                },
            },
        )
        from scripts.initial_impact.report_model import _load_source_comparison

        comp = _load_source_comparison("test-tc", {})
        assert comp.ratio == pytest.approx(0.75, abs=0.01)


# =============================================================================
# HR9.04: GDACS error handling edge cases
# =============================================================================


class TestGDACSErrorHandling:
    """Edge-case error handling for GDACS impact endpoints."""

    def test_malformed_json_response(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder

        def bad_json_getter(url):
            if "geteventdata" in url:
                return "not valid json {{"
            raise ConnectionError("unexpected")

        finder = GDACSEventFinder(http_getter=bad_json_getter)
        result = finder.get_impact_population(1234, "TC")
        # get_event_data returns None on JSON parse error → returns defaults
        assert result["total"] == 0

    def test_event_data_missing_properties(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder

        def getter(url):
            if "geteventdata" in url:
                return json.dumps({"no_properties_key": True})
            raise ConnectionError("unexpected")

        finder = GDACSEventFinder(http_getter=getter)
        result = finder.get_impact_population(1234, "TC")
        assert result["total"] == 0
        assert result["alert_level"] == ""

    def test_empty_impacts_list(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder

        def getter(url):
            return json.dumps({
                "properties": {
                    "alertlevel": "Red",
                    "impacts": [],
                    "affectedcountries": [],
                }
            })

        finder = GDACSEventFinder(http_getter=getter)
        result = finder.get_impact_population(1234, "TC")
        assert result["total"] == 0
        assert result["alert_level"] == "Red"

    def test_impact_resource_missing_buffer_keys(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder

        def getter(url):
            if "geteventdata" in url:
                return json.dumps({
                    "properties": {
                        "impacts": [
                            {"source": "X", "resource": {"something_else": "http://x"}}
                        ],
                    }
                })
            raise ConnectionError("unexpected")

        finder = GDACSEventFinder(http_getter=getter)
        result = finder.get_impact_population(1234, "TC")
        assert result["total"] == 0

    def test_multiple_buffers_first_nonzero_used_as_total(self):
        from scripts.initial_impact.providers.gdacs import GDACSEventFinder

        call_count = {"n": 0}

        def getter(url):
            if "geteventdata" in url:
                return json.dumps({
                    "properties": {
                        "impacts": [
                            {
                                "source": "JTWC",
                                "resource": {
                                    "buffer39": "http://mock/buf39",
                                    "buffer74": "http://mock/buf74",
                                },
                            }
                        ],
                    }
                })
            if "buf39" in url:
                return json.dumps({
                    "datums": [
                        {
                            "alias": "Population",
                            "datum": [{"scalars": {"scalar": [
                                {"name": "SUMPOP50.0", "value": "500000"},
                            ]}}],
                        }
                    ]
                })
            if "buf74" in url:
                return json.dumps({
                    "datums": [
                        {
                            "alias": "Population",
                            "datum": [{"scalars": {"scalar": [
                                {"name": "SUMPOP50.0", "value": "150000"},
                            ]}}],
                        }
                    ]
                })
            raise ConnectionError("unexpected")

        finder = GDACSEventFinder(http_getter=getter)
        result = finder.get_impact_population(1234, "TC")
        # buffer39 comes first → its value becomes the total
        assert result["total"] == 500000
        assert result["by_buffer"]["buffer39"] == 500000
        assert result["by_buffer"]["buffer74"] == 150000


# =============================================================================
# HR9.05: CHD adapter failure resilience
# =============================================================================


class TestCHDFailureResilience:
    """Tests for CHD adapter handling of network errors and malformed data."""

    def test_lookup_storm_not_found(self):
        from scripts.initial_impact.providers.chd import lookup_storm

        # Provide a getter that returns an empty array
        result = lookup_storm(
            event_id=99999,
            name="NonexistentStorm",
            http_getter=lambda url: "[]",
        )
        assert result == []

    def test_lookup_storm_network_failure(self):
        from scripts.initial_impact.providers.chd import lookup_storm

        def failing_getter(url):
            raise ConnectionError("timeout")

        result = lookup_storm(
            event_id=1234,
            http_getter=failing_getter,
        )
        assert result == []

    def test_lookup_storm_malformed_json(self):
        from scripts.initial_impact.providers.chd import lookup_storm

        result = lookup_storm(
            event_id=1234,
            http_getter=lambda url: "{invalid json",
        )
        assert result == []

    def test_fetch_chd_exposure_returns_records(self):
        from scripts.initial_impact.providers.chd import fetch_chd_exposure

        mock_data = json.dumps([
            {
                "event_id": 1001268,
                "episode_id": 100,
                "sid": "S1",
                "storm_id": "ST1",
                "name": "MAILA",
                "season": 2026,
                "genesis_basin": "WP",
                "alert_level": "Orange",
                "source": "GDACS",
                "iso3": "SLB",
                "country_name": "Solomon Islands",
                "pop_34kt_adam": 50000,
                "pop_50kt_adam": 30000,
                "pop_64kt_adam": 10000,
            }
        ])

        records = fetch_chd_exposure(http_getter=lambda url: mock_data)
        assert len(records) >= 1
        assert records[0].iso3 == "SLB"
        assert records[0].pop_34kt_adam == 50000

    def test_fetch_chd_exposure_empty_response(self):
        from scripts.initial_impact.providers.chd import fetch_chd_exposure

        records = fetch_chd_exposure(http_getter=lambda url: "[]")
        assert records == []


# =============================================================================
# HR9.06: Source comparison edge cases
# =============================================================================


class TestSourceComparisonEdgeCases:
    """Edge cases in comparison metric computation."""

    def test_zero_external_no_ratio(self):
        """When external estimate is 0, ratio should not be computed."""
        comparison = {}
        aa_total = 50000
        gdacs_total = 0
        gdacs_country = 0
        chd_total = 0

        external_best = max(gdacs_country if gdacs_country > 0 else gdacs_total, chd_total)
        comp_metrics = {
            "aa_cell_total": aa_total,
            "gdacs_total": gdacs_total,
            "gdacs_country": gdacs_country,
            "chd_total": chd_total,
            "external_best_estimate": external_best,
        }
        if external_best > 0:
            comp_metrics["ratio_aa_to_external"] = round(aa_total / external_best, 3)

        assert "ratio_aa_to_external" not in comp_metrics
        assert comp_metrics["external_best_estimate"] == 0

    def test_country_preferred_over_total(self):
        """Country-specific GDACS figure preferred for comparison."""
        gdacs_total = 500000
        gdacs_country = 60000
        gdacs_comparable = gdacs_country if gdacs_country > 0 else gdacs_total
        assert gdacs_comparable == 60000

    def test_fallback_to_total_when_no_country(self):
        """Falls back to GDACS total when country figure is 0."""
        gdacs_total = 272944
        gdacs_country = 0
        gdacs_comparable = gdacs_country if gdacs_country > 0 else gdacs_total
        assert gdacs_comparable == 272944

    def test_chd_chosen_when_higher_than_gdacs_country(self):
        """external_best_estimate uses max of GDACS country and CHD."""
        gdacs_country = 30000
        chd_total = 80000
        gdacs_comparable = gdacs_country
        external_best = max(gdacs_comparable, chd_total)
        assert external_best == 80000

    def test_report_source_comparison_dataclass_defaults(self):
        """ReportSourceComparison initializes with sensible defaults."""
        from scripts.initial_impact.report_model import ReportSourceComparison

        comp = ReportSourceComparison()
        assert comp.state == "not_available"
        assert comp.gdacs_population_total == 0
        assert comp.gdacs_population_country == 0
        assert comp.gdacs_population_by_country == {}
        assert comp.chd_population_total == 0
        assert comp.ratio is None

    def test_report_source_comparison_with_by_country(self):
        """ReportSourceComparison stores per-country data correctly."""
        from scripts.initial_impact.report_model import ReportSourceComparison

        comp = ReportSourceComparison(
            state="matched",
            gdacs_population_total=414587,
            gdacs_population_country=60377,
            gdacs_population_by_country={"SLB": 60377, "PNG": 237023},
        )
        assert comp.gdacs_population_by_country["SLB"] == 60377
        assert len(comp.gdacs_population_by_country) == 2
