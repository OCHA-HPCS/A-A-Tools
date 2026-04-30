"""Record-level quality flags for TC Maila IDA records.

Flags are applied in-place to each record dict (``r["flags"]``).
Adapted from the Sinlaku/Chuuk quality flags to Solomon Islands context.
"""

from collections import Counter

from .core import si, WARD_CONSTITUENCY


def apply_quality_flags(records):
    """Apply record-level quality flags in place and return ward counts.

    Flags applied:
        DUPLICATE          — same ward+village+date appears >1 time
        NO_DATE            — assessment date is empty
        LOW_SAMPLE_SIZE    — only one assessment for the ward
        HIGH_POP_RATIO     — population/HH ratio >15
        DEAD_GT_POP        — deaths exceed reported population
        DISP_GT_POP        — displaced exceeds reported population
        HOUSES_GT_3xHH     — total houses > 3× households
        FEMALE_GT_POP      — female count exceeds reported population
        MALE_GT_POP        — male count exceeds reported population
        GENDER_SUM_MISMATCH — female+male != population (diff > 2)
        MISSING_CORE_TOTALS — population or households value missing
        GPS_MISSING         — no GPS coordinates recorded
        GPS_BOGUS           — GPS outside Solomon Islands bounding box
    """
    # Track duplicate keys and ward counts
    seen = Counter()
    ward_counts = Counter()
    for r in records:
        seen[(r["ward_clean"].lower(), r["village_clean"].lower(),
              str(r.get("date_parsed", "")))] += 1
        ward_counts[r["ward_clean"]] += 1

    dup_keys = {k for k, v in seen.items() if v > 1}

    for r in records:
        flags = []
        key = (r["ward_clean"].lower(), r["village_clean"].lower(),
               str(r.get("date_parsed", "")))

        pop = si(r.get("total_pop"))
        hh = si(r.get("total_hh"))
        dead = r.get("dead_total", 0)
        injured = r.get("injured_total", 0)
        h_minor = r.get("h_minor", 0)
        h_moderate = r.get("h_moderate", 0)
        h_significant = r.get("h_significant", 0)
        h_destroyed = r.get("h_destroyed", 0)
        houses_total = h_minor + h_moderate + h_significant + h_destroyed

        # Duplicate: exact ward+village+date key
        if key in dup_keys:
            flags.append("DUPLICATE")

        # Missing date
        if not r.get("date_parsed"):
            flags.append("NO_DATE")

        # Low sample size (only 1 record in this ward)
        if ward_counts[r["ward_clean"]] < 2:
            flags.append("LOW_SAMPLE_SIZE")

        # Population / household ratio
        if pop and hh and hh > 0 and pop / hh > 15:
            flags.append("HIGH_POP_RATIO")

        # Deaths exceed population
        if pop and dead > pop:
            flags.append("DEAD_GT_POP")

        # Displaced exceeds population
        disp_pop = si(r.get("displaced_pop")) or 0
        if pop and disp_pop > pop:
            flags.append("DISP_GT_POP")

        # Houses > 3× households
        if hh and houses_total > 0 and houses_total > hh * 3:
            flags.append("HOUSES_GT_3xHH")

        # Gender checks
        female = si(r.get("female"))
        male = si(r.get("male"))
        if female is not None and pop and female > pop:
            flags.append("FEMALE_GT_POP")
        if male is not None and pop and male > pop:
            flags.append("MALE_GT_POP")
        if (pop and female is not None and male is not None
                and abs(pop - (female + male)) > 2):
            flags.append("GENDER_SUM_MISMATCH")

        # Missing core totals
        if pop is None or hh is None:
            flags.append("MISSING_CORE_TOTALS")

        # GPS checks
        lat = r.get("lat")
        lon = r.get("lon")
        if lat is None or lon is None:
            flags.append("GPS_MISSING")
        else:
            # Solomon Islands bounding box: lat -13 to -4, lon 155 to 170
            if not (-13.0 <= lat <= -4.0 and 155.0 <= lon <= 170.0):
                flags.append(f"GPS_BOGUS({lat:.2f},{lon:.2f})")

        r["flags"] = "; ".join(flags)

    return ward_counts
