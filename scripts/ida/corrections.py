"""Apply post-Kobo data corrections from config/post_kobo_corrections.json.

Corrections are IOM-validated field edits applied AFTER raw KoBo CSV load
but BEFORE deduplication and analysis.  This decouples validated corrections
from the raw data, allowing the pipeline to freeze the KoBo download while
still incorporating field-verified updates.

Supported modes:
  - replace_municipality_totals: Distribute corrected totals across all
    records for a municipality (proportional to original values, or equal
    if originals are all zero).
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_CORRECTIONS_PATH = Path(__file__).resolve().parent.parent.parent / (
    "config/post_kobo_corrections.json")


def load_corrections():
    """Load corrections JSON. Returns list of correction dicts or empty list."""
    try:
        with open(_CORRECTIONS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("corrections", [])
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning("Could not load post-Kobo corrections: %s", e)
        return []


def apply_corrections(records):
    """Apply all post-Kobo corrections to IDA records in place.

    Parameters
    ----------
    records : list[dict]
        IDA records (as returned by load_ida()).  Modified in place.

    Returns
    -------
    list[dict]
        Summary of applied corrections for logging/audit.
    """
    corrections = load_corrections()
    if not corrections:
        return []

    applied = []
    for corr in corrections:
        mode = corr.get("mode", "replace_municipality_totals")
        muni = corr["municipality"].strip().lower()
        fields = corr.get("fields", {})

        if mode == "replace_municipality_totals":
            result = _apply_replace_totals(records, muni, fields, corr)
            applied.append(result)
        else:
            logger.warning("Unknown correction mode '%s' in %s", mode, corr.get("id"))

    return applied


def _apply_replace_totals(records, muni_lower, fields, corr):
    """Replace municipality-level totals by distributing across records.

    For housing fields (h_ok, h_minor, h_major, h_destroyed), the corrected
    total is distributed across matching records.  If only one record exists
    for the municipality, it gets the full corrected value.  If multiple
    records exist, the correction is applied proportionally based on original
    values (or equally if all originals are zero).
    """
    # Find matching Sinlaku records for this municipality
    matching = [r for r in records
                if r.get("category") == "Sinlaku"
                and (r.get("official", "").lower() == muni_lower
                     or r.get("municipality", "").strip().lower() == muni_lower
                     or r.get("municipality_clean", "").lower() == muni_lower)]

    if not matching:
        logger.warning("Correction %s: no records found for municipality '%s'",
                       corr.get("id"), corr["municipality"])
        return {"id": corr.get("id"), "status": "no_match", "records_affected": 0}

    for field, new_total in fields.items():
        # Get original values for proportional distribution
        originals = []
        for r in matching:
            try:
                originals.append(int(float(r.get(field, 0) or 0)))
            except (ValueError, TypeError):
                originals.append(0)

        orig_sum = sum(originals)

        if len(matching) == 1:
            # Single record — assign directly
            matching[0][field] = str(new_total)
        elif orig_sum > 0:
            # Proportional distribution
            remainder = new_total
            for i, r in enumerate(matching):
                if i == len(matching) - 1:
                    # Last record gets remainder to avoid rounding errors
                    r[field] = str(remainder)
                else:
                    share = round(new_total * originals[i] / orig_sum)
                    r[field] = str(share)
                    remainder -= share
        else:
            # All originals zero — distribute equally
            base = new_total // len(matching)
            extra = new_total % len(matching)
            for i, r in enumerate(matching):
                r[field] = str(base + (1 if i < extra else 0))

    logger.info("Correction %s applied: %s → %d records updated",
                corr.get("id"), corr["municipality"], len(matching))
    return {
        "id": corr.get("id"),
        "status": "applied",
        "municipality": corr["municipality"],
        "records_affected": len(matching),
        "fields_updated": list(fields.keys()),
    }
