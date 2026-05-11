"""Pytest configuration for A-A-Tools test suite."""

import sys
from pathlib import Path

# Add project root to Python path so 'scripts.initial_impact' is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
