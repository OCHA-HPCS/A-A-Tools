"""Download IDA submissions from KoboToolbox API (FSM / Chuuk — Sinlaku).

Usage:
    python scripts/download_kobo_fsm.py                 # Download + analyse
    python scripts/download_kobo_fsm.py --check         # Verify API connectivity
    python scripts/download_kobo_fsm.py --download-only  # Download CSV only

Credentials are read from .env (KOBO_FSM_* variables).
The script auto-discovers the API token and project UID on first run and
writes them back to .env so subsequent runs are faster.

Output:
    data/events/sinlaku-fsm/needs-assessment/IDA_FSM_<ts>.csv
"""

import argparse
import base64
import csv
import io
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH, override=True)

KOBO_SERVER = os.getenv("KOBO_FSM_SERVER_URL", "https://eu.kobotoolbox.org")
KOBO_USER = os.getenv("KOBO_FSM_USERNAME", "")
KOBO_PASS = os.getenv("KOBO_FSM_PASSWORD", "")
KOBO_TOKEN = os.getenv("KOBO_FSM_API_TOKEN", "")
KOBO_ASSET = os.getenv("KOBO_FSM_ASSET_UID", "")

PROJECT_NEEDLE = "Initial Damage Assessment"

IDA_DIR = BASE_DIR / "data" / "events" / "sinlaku-fsm" / "needs-assessment" / "Kobo Data"

_CEST = timezone(timedelta(hours=2))

# The photo-URL column present in manual exports but absent from API exports.
# We insert a blank column at this position so that all downstream C-dict
# indices (defined for manual-export CSVs) remain correct.
_PHOTO_URL_COL_IDX = 19
_PHOTO_URL_HEADER = (
    "General/gl3/Please capture a photo of the disaster area:_URL"
)


# ── helpers ──────────────────────────────────────────────────────────────

def _api(endpoint, *, token=None, method="GET", data=None):
    """Call KoboToolbox API v2.  Returns parsed JSON."""
    url = (
        f"{KOBO_SERVER}/{endpoint}"
        if endpoint.startswith("api/")
        else endpoint
    )
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    body = json.dumps(data).encode() if data else None
    if body:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def _download_raw(url, *, token=None):
    """Download raw bytes from *url*."""
    headers = {}
    if token:
        headers["Authorization"] = f"Token {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


# ── token ────────────────────────────────────────────────────────────────

def get_token():
    """Return API token, fetching via username/password if needed."""
    global KOBO_TOKEN
    if KOBO_TOKEN:
        return KOBO_TOKEN

    if not KOBO_USER or not KOBO_PASS:
        sys.exit("Error: KOBO_FSM_USERNAME and KOBO_FSM_PASSWORD must be set in .env")

    print(f"  Retrieving API token for '{KOBO_USER}'…")
    cred = base64.b64encode(f"{KOBO_USER}:{KOBO_PASS}".encode()).decode()
    url = f"{KOBO_SERVER}/token/?format=json"
    req = urllib.request.Request(url, headers={"Authorization": f"Basic {cred}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        obj = json.loads(resp.read())
    KOBO_TOKEN = obj["token"]
    set_key(str(ENV_PATH), "KOBO_FSM_API_TOKEN", KOBO_TOKEN)
    print(f"  Token saved to .env")
    return KOBO_TOKEN


# ── asset discovery ──────────────────────────────────────────────────────

def find_asset_uid(token):
    """Return asset UID, auto-discovering by project name if needed."""
    global KOBO_ASSET
    if KOBO_ASSET:
        return KOBO_ASSET

    print(f"  Discovering project containing '{PROJECT_NEEDLE}'…")
    result = _api("api/v2/assets/?format=json&limit=50", token=token)
    for asset in result.get("results", []):
        name = asset.get("name", "")
        if PROJECT_NEEDLE.lower() in name.lower() and asset.get("asset_type") == "survey":
            KOBO_ASSET = asset["uid"]
            set_key(str(ENV_PATH), "KOBO_FSM_ASSET_UID", KOBO_ASSET)
            print(f"  Found: {name}  [uid={KOBO_ASSET}]")
            return KOBO_ASSET

    sys.exit(f"Error: No project matching '{PROJECT_NEEDLE}' found.")


# ── CSV export ───────────────────────────────────────────────────────────

def download_csv(token, uid):
    """Create a CSV export via the v2 API, poll, download, and patch columns.

    Returns the Path to the saved CSV and the UTC download timestamp.
    """
    IDA_DIR.mkdir(parents=True, exist_ok=True)

    # Determine language string from asset summary
    asset_info = _api(f"api/v2/assets/{uid}/?format=json", token=token)
    langs = asset_info.get("summary", {}).get("languages", [])
    lang = langs[0] if langs else "_default"
    submissions = asset_info.get("deployment__submission_count", "?")
    print(f"  Submissions: {submissions}  |  Language: {lang}")

    # Create export
    payload = {
        "source": f"{KOBO_SERVER}/api/v2/assets/{uid}/",
        "type": "csv",
        "fields_from_all_versions": True,
        "group_sep": "/",
        "hierarchy_in_labels": True,
        "lang": lang,
        "multiple_select": "both",
    }
    export = _api(f"api/v2/assets/{uid}/exports/", token=token, method="POST", data=payload)
    export_url = export.get("url", "")
    print(f"  Export created — polling for completion…")

    # Poll
    for attempt in range(30):
        time.sleep(2)
        status = _api(export_url, token=token)
        st = status.get("status", "")
        if st == "complete":
            break
        if st == "error":
            sys.exit(f"  Export failed: {status.get('messages', {})}")
    else:
        sys.exit("  Export timed out after 60 s.")

    # Download
    dl_url = status.get("result", "")
    csv_bytes = _download_raw(dl_url, token=token)
    download_ts = datetime.now(_CEST)

    # Parse and patch: insert missing photo-URL column for C-dict compat
    csv_text = csv_bytes.decode("utf-8")
    reader = csv.reader(io.StringIO(csv_text), delimiter=";")
    rows = list(reader)

    for row in rows:
        if row is rows[0]:
            row.insert(_PHOTO_URL_COL_IDX, _PHOTO_URL_HEADER)
        else:
            row.insert(_PHOTO_URL_COL_IDX, "")

    # Write patched CSV
    ts_str = download_ts.strftime("%Y-%m-%d-%H-%M-%S")
    out_name = f"IDA_FSM_{ts_str}.csv"
    out_path = IDA_DIR / out_name

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerows(rows)

    record_count = len(rows) - 1
    print(f"  Saved: {out_path.name}  ({record_count} records, {len(rows[0])} columns)")

    # Update tracking in .env
    set_key(str(ENV_PATH), "KOBO_FSM_LAST_DOWNLOAD", download_ts.isoformat())
    set_key(str(ENV_PATH), "KOBO_FSM_LAST_RECORD_COUNT", str(record_count))
    set_key(str(ENV_PATH), "KOBO_FSM_LAST_CSV", out_path.name)

    return out_path, download_ts, record_count


# ── analysis pipeline ────────────────────────────────────────────────────

def run_analysis(csv_path, download_ts):
    """Run the IDA analysis pipeline using the downloaded CSV."""
    sys.path.insert(0, str(BASE_DIR / "scripts"))
    import ida.core as core_mod

    core_mod.IDA_PATH = csv_path
    core_mod.DOWNLOAD_TS = download_ts

    from analyze_ida import main as run_main
    run_main()


# ── CLI ──────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Download KoBo IDA data and run analysis (FSM / Chuuk)")
    parser.add_argument("--check", action="store_true",
                        help="Verify API connectivity and list projects only")
    parser.add_argument("--download-only", action="store_true",
                        help="Download CSV without running analysis")
    args = parser.parse_args()

    print("=" * 60)
    print("KoboToolbox IDA Pipeline — TC Sinlaku (FSM / Chuuk)")
    print("=" * 60)
    print(f"  Server: {KOBO_SERVER}")
    print(f"  User:   {KOBO_USER}")

    token = get_token()
    print(f"  Token:  {token[:8]}…")

    if args.check:
        print("\n--- API Connectivity Check ---")
        result = _api("api/v2/assets/?format=json&limit=50", token=token)
        print(f"  Projects found: {result.get('count', '?')}")
        for a in result.get("results", []):
            name = a.get("name", "")
            kind = a.get("asset_type", "")
            subs = a.get("deployment__submission_count", 0)
            marker = " <-- IDA" if PROJECT_NEEDLE.lower() in name.lower() else ""
            print(f"    [{kind}] {name}  [{a['uid']}]  subs={subs}{marker}")
        print("\nConnectivity OK.")
        return

    uid = find_asset_uid(token)
    print(f"  Asset:  {uid}")

    csv_path, download_ts, record_count = download_csv(token, uid)

    if args.download_only:
        print(f"\nDownload complete (--download-only).")
        print(f"  File:      {csv_path}")
        print(f"  Records:   {record_count}")
        print(f"  Timestamp: {download_ts.isoformat()}")
        return

    print("\n--- Running IDA Analysis Pipeline ---")
    run_analysis(csv_path, download_ts)
    print("\nDone.")


if __name__ == "__main__":
    main()
