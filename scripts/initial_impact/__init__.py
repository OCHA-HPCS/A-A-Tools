"""Initial Impact module for A&A Cell activation workflows.

This module provides event discovery, hazard geometry, country selection,
baseline preparation, exposure estimation, and initial impact products.
"""

__version__ = "0.1.0"

# Load .env at package import so all submodules can use os.getenv()
from dotenv import load_dotenv
from .paths import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=False)
