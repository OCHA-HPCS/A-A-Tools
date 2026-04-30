"""Compare two KoBo CSV downloads to identify missing/added records."""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
NA = BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment"

OLD = NA / "IDA_FSM_2026-04-28-16-34-00.csv"
NEW = NA / "IDA_FSM_2026-04-29-12-14-59.csv"


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter=";"))
    return rows[0], rows[1:]


h_old, old = load(OLD)
h_new, new = load(NEW)

print("=" * 70)
print("KoBo Download Comparison")
print("=" * 70)
print(f"OLD: {OLD.name}  =>  {len(old)} records, {len(h_old)} columns")
print(f"NEW: {NEW.name}  =>  {len(new)} records, {len(h_new)} columns")
print(f"DIFF: {len(old) - len(new)} records fewer in new download")
print()

# Find key columns
col_map = {}
for i, h in enumerate(h_old):
    hl = h.lower()
    if "_uuid" in hl:
        col_map["uuid"] = i
    if "_id" == h:
        col_map["id"] = i
    if i == 5 and "state" in hl:
        col_map["state"] = i
    elif "state" in hl and "state" not in col_map and i < 10:
        col_map["state"] = i
    if "municipality" in hl and i < 10:
        col_map["muni"] = i
    if "today" in hl or ("date" in hl and i < 10):
        col_map.setdefault("date", i)
    if "disaster" in hl and "name" in hl:
        col_map["disaster"] = i

uid_col = col_map.get("uuid") or col_map.get("id")
print(f"Key columns: {col_map}")
print(f"Using column {uid_col} ({h_old[uid_col]}) as unique ID")
print()

# Build UUID sets
old_by_uid = {}
for r in old:
    if uid_col < len(r) and r[uid_col]:
        old_by_uid[r[uid_col]] = r

new_by_uid = {}
for r in new:
    if uid_col < len(r) and r[uid_col]:
        new_by_uid[r[uid_col]] = r

missing = set(old_by_uid) - set(new_by_uid)
added = set(new_by_uid) - set(old_by_uid)
common = set(old_by_uid) & set(new_by_uid)

print(f"Common records (in both): {len(common)}")
print(f"MISSING from new (deleted on KoBo?): {len(missing)}")
print(f"ADDED in new (new submissions?): {len(added)}")
print()

# Detail missing records
if missing:
    print("-" * 70)
    print("MISSING RECORDS (in old, NOT in new):")
    print("-" * 70)
    si = col_map.get("state", 5)
    mi = col_map.get("muni", 6)
    di = col_map.get("date", 8)
    dsi = col_map.get("disaster", 9)
    for uid in sorted(missing):
        r = old_by_uid[uid]
        st = r[si] if si < len(r) else "?"
        mn = r[mi] if mi < len(r) else "?"
        dt = r[di] if di < len(r) else "?"
        dis = r[dsi] if dsi < len(r) else "?"
        print(f"  {uid[:16]}.. | {st:12s} | {mn:20s} | {dt:12s} | {dis}")

# Detail added records
if added:
    print()
    print("-" * 70)
    print("ADDED RECORDS (in new, NOT in old):")
    print("-" * 70)
    si = col_map.get("state", 5)
    mi = col_map.get("muni", 6)
    di = col_map.get("date", 8)
    dsi = col_map.get("disaster", 9)
    for uid in sorted(added):
        r = new_by_uid[uid]
        st = r[si] if si < len(r) else "?"
        mn = r[mi] if mi < len(r) else "?"
        dt = r[di] if di < len(r) else "?"
        dis = r[dsi] if dsi < len(r) else "?"
        print(f"  {uid[:16]}.. | {st:12s} | {mn:20s} | {dt:12s} | {dis}")

# Check if any common records changed
print()
print("-" * 70)
print("DATA CHANGES in common records:")
print("-" * 70)
changed = 0
for uid in sorted(common):
    old_r = old_by_uid[uid]
    new_r = new_by_uid[uid]
    diffs = []
    for ci in range(min(len(old_r), len(new_r))):
        if old_r[ci] != new_r[ci]:
            col_name = h_old[ci] if ci < len(h_old) else f"col{ci}"
            # Truncate long values
            ov = old_r[ci][:40] if old_r[ci] else ""
            nv = new_r[ci][:40] if new_r[ci] else ""
            diffs.append(f"{col_name}: '{ov}' -> '{nv}'")
    if diffs:
        changed += 1
        if changed <= 10:
            st = old_r[col_map.get("state", 5)]
            mn = old_r[col_map.get("muni", 6)]
            print(f"  {uid[:12]}.. ({st}/{mn}): {len(diffs)} field(s) changed")
            for d in diffs[:5]:
                print(f"    {d}")
            if len(diffs) > 5:
                print(f"    ... and {len(diffs)-5} more")

print(f"\nTotal changed records: {changed} out of {len(common)} common")

# Sinlaku-specific breakdown
print()
print("=" * 70)
print("SINLAKU-SPECIFIC BREAKDOWN:")
print("=" * 70)
dsi = col_map.get("disaster", 9)
old_sinlaku = [r for r in old if dsi < len(r) and "sinlaku" in r[dsi].lower()]
new_sinlaku = [r for r in new if dsi < len(r) and "sinlaku" in r[dsi].lower()]
print(f"Old Sinlaku records: {len(old_sinlaku)}")
print(f"New Sinlaku records: {len(new_sinlaku)}")
print(f"Sinlaku diff: {len(old_sinlaku) - len(new_sinlaku)}")

if missing:
    missing_sinlaku = [uid for uid in missing
                       if dsi < len(old_by_uid[uid])
                       and "sinlaku" in old_by_uid[uid][dsi].lower()]
    print(f"Missing Sinlaku records: {len(missing_sinlaku)}")
    missing_other = [uid for uid in missing if uid not in missing_sinlaku]
    print(f"Missing non-Sinlaku records: {len(missing_other)}")

# Check KoBo submission count from .env
print()
print("=" * 70)
print("KOBO .env TRACKING:")
print("=" * 70)
from dotenv import dotenv_values
env = dotenv_values(BASE / ".env")
print(f"KOBO_FSM_LAST_DOWNLOAD: {env.get('KOBO_FSM_LAST_DOWNLOAD', 'n/a')}")
print(f"KOBO_FSM_LAST_RECORD_COUNT: {env.get('KOBO_FSM_LAST_RECORD_COUNT', 'n/a')}")
print(f"KOBO_FSM_LAST_CSV: {env.get('KOBO_FSM_LAST_CSV', 'n/a')}")
