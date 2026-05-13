"""Run the fung-wong overlay step standalone with error reporting."""
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.initial_impact.run_pipeline import EVENTS, run_overlay, _load_admin_from_baseline

config = EVENTS["fungwong-phl"]
slug = "fungwong-phl"

# First check how many admin units
try:
    admins = _load_admin_from_baseline(slug, config)
    print(f"Admin units loaded: {len(admins)}")
except Exception as e:
    traceback.print_exc()
    sys.exit(1)

# Now run overlay
try:
    result = run_overlay(slug, config)
    print(f"Overlay result: {result}")
except Exception as e:
    traceback.print_exc()
