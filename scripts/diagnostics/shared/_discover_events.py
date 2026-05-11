"""Discover active events from GDACS API.

Usage:
    python scripts/_discover_events.py              # All events
    python scripts/_discover_events.py --hazard TC  # Only tropical cyclones
    python scripts/_discover_events.py --alert Red  # Only red alerts
    python scripts/_discover_events.py --days 7     # Last 7 days only
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

# Add project root to path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from scripts.initial_impact.providers.gdacs import GDACSEventFinder

ALERT_ORDER = {"Red": 0, "Orange": 1, "Green": 2, "": 3}
HAZARD_LABELS = {
    "TC": "Tropical Cyclone",
    "EQ": "Earthquake",
    "FL": "Flood",
    "VO": "Volcano",
    "DR": "Drought",
    "WF": "Wildfire",
}


def parse_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        pass
    try:
        from datetime import date as _date
        d = _date.fromisoformat(date_str)
        return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def age_label(date_str: str | None) -> str:
    dt = parse_date(date_str)
    if not dt:
        return "?"
    delta = datetime.now(timezone.utc) - dt
    if delta.days == 0:
        return "today"
    elif delta.days == 1:
        return "1 day ago"
    elif delta.days < 7:
        return f"{delta.days} days ago"
    elif delta.days < 30:
        return f"{delta.days // 7} weeks ago"
    else:
        return f"{delta.days // 30} months ago"


def main():
    parser = argparse.ArgumentParser(description="Discover active GDACS events")
    parser.add_argument("--hazard", default="TC;EQ;FL;VO;DR;WF",
                        help="Hazard type(s), semicolon-separated (default: all)")
    parser.add_argument("--alert", choices=["Red", "Orange", "Green"],
                        help="Filter by alert level")
    parser.add_argument("--days", type=int, default=None,
                        help="Only show events from last N days")
    args = parser.parse_args()

    finder = GDACSEventFinder()

    since = None
    if args.days:
        since = datetime.now(timezone.utc) - timedelta(days=args.days)

    all_events = finder.find_new_events(args.hazard, since=since, alert_level=args.alert)

    now = datetime.now(timezone.utc)
    print(f"\n{'='*78}")
    print(f" GDACS Event Discovery — {now:%Y-%m-%d %H:%M} UTC")
    print(f"{'='*78}")
    print(f" Total: {len(all_events)} events")
    if args.days:
        print(f" Filter: last {args.days} days")
    if args.alert:
        print(f" Alert filter: {args.alert}")
    print()

    # Group by alert level, then by hazard type, sorted by date
    by_alert = defaultdict(list)
    for e in all_events:
        by_alert[e.alert_level or ""].append(e)

    for alert_level in sorted(by_alert.keys(), key=lambda x: ALERT_ORDER.get(x, 99)):
        events = by_alert[alert_level]
        # Sort by date descending (most recent first)
        events.sort(key=lambda e: parse_date(e.event_date) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

        label = f"{alert_level.upper()} ALERT" if alert_level else "UNKNOWN ALERT"
        print(f" {'─'*78}")
        print(f" {label} ({len(events)} events)")
        print(f" {'─'*78}")

        # Sub-group by hazard type
        by_type = defaultdict(list)
        for e in events:
            by_type[e.hazard_type or "?"].append(e)

        for htype in sorted(by_type.keys()):
            type_events = by_type[htype]
            type_label = HAZARD_LABELS.get(htype, htype)
            print(f"\n   {type_label} ({len(type_events)})")
            print(f"   {'─'*60}")

            for e in type_events:
                countries = ", ".join(e.iso3_list[:3]) if e.iso3_list else "?"
                if len(e.iso3_list) > 3:
                    countries += f" +{len(e.iso3_list)-3}"
                date_str = e.event_date or "?"
                age = age_label(e.event_date)

                print(
                    f"   {e.gdacs_event_id:<9} "
                    f"{(e.event_name or '?'):<30} "
                    f"{date_str:<12} ({age})"
                )
                print(f"             {countries}")

        print()


if __name__ == "__main__":
    main()
