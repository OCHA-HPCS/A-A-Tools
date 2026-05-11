"""Validation pipeline CLI.

Usage:
    python -m scripts.validation.run collect --from 2025-05-01 --to 2026-05-01
    python -m scripts.validation.run validate [--skip-precipitation]
    python -m scripts.validation.run full --from 2025-05-01 --to 2026-05-01
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
VALIDATION_DIR = DATA_DIR / "validation"
WORLDPOP_CACHE = DATA_DIR / "validation" / "worldpop_cache"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("validation")


def cmd_collect(args):
    """Collect historical TC events from GDACS."""
    from .gdacs_collector import collect_pacific_tc_events

    logger.info("Collecting Pacific TC events from %s to %s", args.from_date, args.to_date)
    events = collect_pacific_tc_events(
        from_date=args.from_date,
        to_date=args.to_date,
        output_dir=VALIDATION_DIR,
        delay=args.delay,
    )
    logger.info("Collected %d events", len(events))

    # Summary
    with_geom = sum(1 for e in events if e.get("has_geometry"))
    with_impact = sum(1 for e in events if e.get("has_impact"))
    print(f"\nCollection complete:")
    print(f"  Total events: {len(events)}")
    print(f"  With geometry: {with_geom}")
    print(f"  With impact data: {with_impact}")
    print(f"  Output: {VALIDATION_DIR / 'gdacs_events.json'}")


def cmd_validate(args):
    """Run validation comparison on collected events."""
    from .compare import run_validation

    events_index = VALIDATION_DIR / "gdacs_events.json"
    if not events_index.exists():
        print(f"Error: No collected events found at {events_index}")
        print("Run 'collect' first: python -m scripts.validation.run collect --from 2025-05-01 --to 2026-05-01")
        sys.exit(1)

    logger.info("Running validation on collected events")
    report = run_validation(
        events_index=events_index,
        validation_dir=VALIDATION_DIR,
        worldpop_cache=WORLDPOP_CACHE,
        skip_precipitation=args.skip_precipitation,
    )

    print(f"\nValidation complete:")
    print(f"  Total events: {report.total_events}")
    print(f"  With geometry: {report.events_with_geometry}")
    print(f"  With both estimates: {report.events_with_both_estimates}")
    if report.events_with_both_estimates > 0:
        print(f"  Mean A&A/GDACS ratio: {report.mean_ratio}")
        print(f"  Median ratio: {report.median_ratio}")
        print(f"  Mean absolute diff: {report.mean_absolute_diff:,}")
        print(f"  Calibration factor: {report.calibration_factor}")
        print(f"  Note: {report.calibration_note}")
    print(f"  Report: {VALIDATION_DIR / 'comparison_report.json'}")


def cmd_full(args):
    """Run full pipeline: collect + validate."""
    cmd_collect(args)
    cmd_validate(args)


def main():
    parser = argparse.ArgumentParser(
        description="A&A Cell Exposure Model Validation Pipeline",
    )
    sub = parser.add_subparsers(dest="command", help="Command to run")

    # collect
    p_collect = sub.add_parser("collect", help="Collect GDACS TC events")
    p_collect.add_argument("--from", dest="from_date", required=True, help="Start date YYYY-MM-DD")
    p_collect.add_argument("--to", dest="to_date", required=True, help="End date YYYY-MM-DD")
    p_collect.add_argument("--delay", type=float, default=1.0, help="Seconds between API calls")

    # validate
    p_validate = sub.add_parser("validate", help="Run validation on collected events")
    p_validate.add_argument("--skip-precipitation", action="store_true",
                            help="Skip precipitation data fetch")

    # full
    p_full = sub.add_parser("full", help="Collect + validate in one run")
    p_full.add_argument("--from", dest="from_date", required=True, help="Start date YYYY-MM-DD")
    p_full.add_argument("--to", dest="to_date", required=True, help="End date YYYY-MM-DD")
    p_full.add_argument("--delay", type=float, default=1.0, help="Seconds between API calls")
    p_full.add_argument("--skip-precipitation", action="store_true",
                        help="Skip precipitation data fetch")

    args = parser.parse_args()

    if args.command == "collect":
        cmd_collect(args)
    elif args.command == "validate":
        cmd_validate(args)
    elif args.command == "full":
        cmd_full(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
