"""Pytest configuration for A-A-Tools test suite."""

import sys
from pathlib import Path

import pytest

# Add project root to Python path so 'scripts.initial_impact' is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Add scripts/ so ida_maila package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


@pytest.fixture(scope="session")
def recs():
    from ida_maila.core import load_ida
    return load_ida()


@pytest.fixture(scope="session")
def ward_agg(recs):
    from ida_maila.core import aggregate_by_ward
    return aggregate_by_ward(recs)


@pytest.fixture(scope="session")
def totals(recs):
    from ida_maila.core import compute_totals
    return compute_totals(recs)


@pytest.fixture(scope="session")
def sev_results(recs):
    from ida_maila.severity import compute_severity
    return compute_severity(recs)
