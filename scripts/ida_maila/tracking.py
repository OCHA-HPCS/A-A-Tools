"""IDA pipeline run tracking — records each run's key metrics for change-over-time analysis."""

import json
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

_CEST = timezone(timedelta(hours=2))

TRACKING_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "data" / "events" / "maila-slb" / "need-assessment" / "ida_tracking.json"
)


def _load_history():
    if TRACKING_PATH.exists():
        return json.loads(TRACKING_PATH.read_text(encoding="utf-8"))
    return {"runs": []}


def _save_history(data):
    TRACKING_PATH.parent.mkdir(parents=True, exist_ok=True)
    TRACKING_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def record_run(recs, ward_agg, totals, sev_results):
    """Append a snapshot of the current pipeline run to the tracking file.

    Returns a dict with delta information (or None if first run).
    """
    history = _load_history()
    now = datetime.now(_CEST)

    # Province breakdown
    prov_counts = dict(Counter(r["province_clean"] for r in recs))

    # Ward counts
    ward_counts = {w: a["n"] for w, a in ward_agg.items()}

    # Severity summary
    sev_summary = {}
    if sev_results:
        for w, sr in sorted(sev_results.items()):
            sev_summary[w] = {
                "phase": sr["derived"],
                "weighted": round(sr["weighted"], 2),
                "confidence": sr["confidence"],
            }

    snapshot = {
        "timestamp": now.isoformat(),
        "total_records": len(recs),
        "provinces": prov_counts,
        "wards_assessed": len(ward_agg),
        "villages_assessed": len(set(r["village_clean"] for r in recs)),
        "ward_record_counts": ward_counts,
        "metrics": {
            "population": totals["pop"],
            "households": totals["hh"],
            "injured": totals["injured"],
            "missing": totals["missing"],
            "deceased": totals["dead"],
            "houses_total": totals["houses"],
            "houses_damaged": totals["h_total_damaged"],
            "houses_destroyed": totals["h_destroyed"],
        },
        "severity": sev_summary,
    }

    # Compute delta from previous run
    delta = None
    if history["runs"]:
        prev = history["runs"][-1]
        delta = {
            "records_change": snapshot["total_records"] - prev["total_records"],
            "population_change": snapshot["metrics"]["population"] - prev["metrics"]["population"],
            "households_change": snapshot["metrics"]["households"] - prev["metrics"]["households"],
            "houses_damaged_change": snapshot["metrics"]["houses_damaged"] - prev["metrics"]["houses_damaged"],
            "wards_change": snapshot["wards_assessed"] - prev["wards_assessed"],
            "villages_change": snapshot["villages_assessed"] - prev["villages_assessed"],
            "new_provinces": [
                p for p in snapshot["provinces"]
                if p not in prev.get("provinces", {})
            ],
            "new_wards": [
                w for w in snapshot["ward_record_counts"]
                if w not in prev.get("ward_record_counts", {})
            ],
        }

    snapshot["delta_from_previous"] = delta
    history["runs"].append(snapshot)
    _save_history(history)
    return delta
