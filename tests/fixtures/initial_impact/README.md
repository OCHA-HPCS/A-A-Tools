# Initial Impact Test Fixtures

This directory contains small fixture files for unit and integration tests.
No network access is needed to run fixture-based tests.

## Structure

- `gdacs/` — GDACS RSS snippets and GeoJSON responses
- `reliefweb/` — ReliefWeb API response samples
- `hdx/` — HDX dataset search responses
- `geometry/` — Minimal GeoJSON for geometry tests
- `baseline/` — Sample admin boundary files

## Source

Fixtures are derived from real API responses for Typhoon Sinlaku (2026).
They are minimized to contain only the fields needed for parsing tests.
