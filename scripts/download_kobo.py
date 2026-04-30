"""Download IDA submissions from KoboToolbox API and run the analysis pipeline.

Usage:
    python scripts/download_kobo.py                 # Download + analyse
    python scripts/download_kobo.py --check         # Verify API connectivity only
    python scripts/download_kobo.py --download-only  # Download CSV without analysis
    python scripts/download_kobo.py --sharepoint "C:/Users/Hussain/NDMO/Reports"

Credentials are read from .env (KOBO_SERVER_URL, KOBO_USERNAME, KOBO_PASSWORD).
The script auto-discovers the API token and project UID on first run and
writes them back to .env so subsequent runs are faster.

Output:
    data/events/maila-slb/need-assessment/<csv>    (raw KoBo export)
    data/events/maila-slb/need-assessment/IDA-Analysis-Solomon-<ts>.xlsx
    data/events/maila-slb/need-assessment/IDA-GIS-Export-Solomon-<ts>.xlsx
    <sharepoint_dir>/IDA-Analysis-Solomon-<ts>.xlsx  (if --sharepoint)
"""

import argparse
import json
import os
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH, override=True)

KOBO_SERVER = os.getenv("KOBO_SERVER_URL", "https://kf.kobotoolbox.org")
KOBO_USER = os.getenv("KOBO_USERNAME", "")
KOBO_PASS = os.getenv("KOBO_PASSWORD", "")
KOBO_TOKEN = os.getenv("KOBO_API_TOKEN", "")
KOBO_ASSET = os.getenv("KOBO_ASSET_UID", "")

# Project name substring used to find the right form when UID is not set
PROJECT_NEEDLE = "Initial Damage Assessment"

IDA_DIR = BASE_DIR / "data" / "events" / "maila-slb" / "need-assessment"
KOBO_DATA_DIR = IDA_DIR / "Kobo Data"


# ── helpers ──────────────────────────────────────────────────────────────

def _api(endpoint, *, token=None, method="GET", data=None):
    """Call KoboToolbox API v2. Returns parsed JSON."""
    url = f"{KOBO_SERVER}/api/v2/{endpoint}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    body = json.dumps(data).encode() if data else None
    if body:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body_text = e.read().decode(errors="replace")
        print(f"  HTTP {e.code}: {body_text[:300]}")
        raise


def _download(url, dest, *, token=None):
    """Download a binary file (CSV/XLSX) to *dest*."""
    headers = {}
    if token:
        headers["Authorization"] = f"Token {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)
    return dest


# ── token retrieval ──────────────────────────────────────────────────────

def get_token():
    """Return API token, fetching via username/password if needed."""
    global KOBO_TOKEN
    if KOBO_TOKEN:
        return KOBO_TOKEN

    if not KOBO_USER or not KOBO_PASS:
        sys.exit("Error: KOBO_USERNAME and KOBO_PASSWORD must be set in .env")

    print(f"  Retrieving API token for '{KOBO_USER}'...")
    url = f"{KOBO_SERVER}/token/?format=json"
    # Basic-auth via Authorization header
    import base64
    cred = base64.b64encode(f"{KOBO_USER}:{KOBO_PASS}".encode()).decode()
    req = urllib.request.Request(url, headers={"Authorization": f"Basic {cred}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            obj = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Error: could not retrieve token (HTTP {e.code}). "
                 f"Check KOBO_USERNAME / KOBO_PASSWORD in .env.")

    KOBO_TOKEN = obj.get("token", "")
    if not KOBO_TOKEN:
        sys.exit("Error: token response was empty. Check credentials.")

    # Persist so next run is faster
    set_key(str(ENV_PATH), "KOBO_API_TOKEN", KOBO_TOKEN)
    print(f"  Token saved to .env")
    return KOBO_TOKEN


# ── project discovery ────────────────────────────────────────────────────

def find_asset_uid(token):
    """Return asset UID for the IDA project, auto-discovering if needed."""
    global KOBO_ASSET
    if KOBO_ASSET:
        return KOBO_ASSET

    print(f"  Searching for project containing '{PROJECT_NEEDLE}'...")
    result = _api("assets/?format=json&limit=100", token=token)
    for asset in result.get("results", []):
        name = asset.get("name", "")
        if PROJECT_NEEDLE.lower() in name.lower():
            KOBO_ASSET = asset["uid"]
            print(f"  Found: {name}  (UID: {KOBO_ASSET})")
            set_key(str(ENV_PATH), "KOBO_ASSET_UID", KOBO_ASSET)
            return KOBO_ASSET

    # Print available projects to help user identify the right one
    print("  Available projects:")
    for a in result.get("results", []):
        print(f"    - {a.get('name')}  [{a['uid']}]")
    sys.exit("Error: could not find IDA project. Set KOBO_ASSET_UID in .env manually.")


# ── data download ────────────────────────────────────────────────────────

def _archive_old_csvs():
    """Move all existing CSVs in Kobo Data/ to Kobo Data/archive/, keeping only the latest."""
    archive_dir = KOBO_DATA_DIR / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    csvs = sorted(KOBO_DATA_DIR.glob("Initial_Damage_Assessment_*.csv"),
                  key=lambda p: p.stat().st_mtime)
    # Keep none — the new download will be the latest
    for f in csvs:
        shutil.move(str(f), str(archive_dir / f.name))
    if csvs:
        print(f"  Archived {len(csvs)} previous CSV(s) -> Kobo Data/archive/")


def download_submissions_csv(token, uid):
    """Download all submissions as semicolon-delimited CSV (labels, all versions)."""
    print("  Fetching submission count...")
    meta = _api(f"assets/{uid}/?format=json", token=token)
    n_sub = meta.get("deployment__submission_count", "?")
    print(f"  Project has {n_sub} submissions")

    # Use the v2 data endpoint with CSV format
    ts = datetime.now(timezone(timedelta(hours=2))).strftime("%Y-%m-%d-%H-%M-%S")
    csv_name = (
        f"Initial_Damage_Assessment_-_WX042603_TC_Maila_"
        f"-_all_versions_-_labels_-_{ts}.csv"
    )
    KOBO_DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest = KOBO_DATA_DIR / csv_name

    # Archive previous CSVs into Kobo Data/archive/
    _archive_old_csvs()

    # Create an export via the exports endpoint
    # Settings match the manual KoBo web export: flat labels, all versions
    print("  Creating CSV export...")
    export_payload = {
        "source": f"{KOBO_SERVER}/api/v2/assets/{uid}/",
        "type": "csv",
        "fields_from_all_versions": True,
        "lang": "_default",
        "hierarchy_in_labels": False,
        "group_sep": "/",
        "multiple_select": "both",
    }
    export = _api(f"assets/{uid}/exports/", token=token, method="POST", data=export_payload)
    export_uid = export.get("uid", "")
    if not export_uid:
        sys.exit(f"Error: export creation failed: {export}")

    # Poll until export is complete
    print("  Waiting for export to complete...")
    import time
    for attempt in range(30):
        status = _api(f"assets/{uid}/exports/{export_uid}/?format=json", token=token)
        if status.get("status") == "complete":
            dl_url = status.get("result")
            break
        if status.get("status") == "error":
            sys.exit(f"Error: export failed: {status.get('messages', {})}")
        time.sleep(2)
    else:
        sys.exit("Error: export timed out after 60 s")

    print(f"  Downloading CSV ({n_sub} submissions)...")
    _download(dl_url, dest, token=token)
    print(f"  Saved: {dest.name}")
    return dest


def download_submissions_json(token, uid):
    """Download all submissions as JSON (for direct pipeline use)."""
    print("  Downloading JSON data...")
    all_records = []
    url = f"assets/{uid}/data/?format=json&limit=3000"
    result = _api(url, token=token)
    all_records.extend(result.get("results", []))
    next_url = result.get("next")
    while next_url:
        # next_url is absolute — strip server prefix for our _api helper
        rel = next_url.replace(f"{KOBO_SERVER}/api/v2/", "")
        result = _api(rel, token=token)
        all_records.extend(result.get("results", []))
        next_url = result.get("next")
    print(f"  Retrieved {len(all_records)} records")
    return all_records


# ── column remapping ─────────────────────────────────────────────────────

# Map each C key → a unique header substring to locate the column.
# Substrings must be distinctive enough to match exactly one header.
_HEADER_PATTERNS = {
    "affected":       "affected by Disaster?",
    "assess_type":    "type of assessment",
    "province":       "Which Province",
    "constituency":   "Constituency",
    "ward":           "3.3 ward",
    "village":        "name of the village",
    "lat_comm":       "GPS Location of Community_latitude",
    "lon_comm":       "GPS Location of Community_longitude",
    "lat_hh":         "GPS Location of Household_latitude",
    "lon_hh":         "GPS Location of Household_longitude",
    "assessor":       "Name of Assessor",
    "org":            "Organisation of Assessor",
    "phone":          "Phone Contact of Assessor",
    "assess_date":    "Assessment Date",
    "focal_name":     "Community/Village Focal Point",
    "focal_phone":    "Phone Contact of Community",
    "interviewee":    "Name of person Interviewed",
    "interviewee_role":  "Role of person interviewed",
    "interviewee_age":   "Age group of person interviewed",
    "interviewee_gender":"Gender of person interviewed",
    "total_pop":      "TOTAL Population of Community",
    "total_hh":       "TOTAL Number of Families",
    "total_houses":   "TOTAL number of Dwelling Houses",
    "pop_m_0_5":      "row-Male",
    "pop_f_0_5":      "row-Female",
    "pop_m_5_10":     "row_1-Male",
    "pop_f_5_10":     "row_1-Female",
    "pop_m_10_20":    "row_2-Male",
    "pop_f_10_20":    "row_2-Female",
    "pop_m_20_40":    "row_3-Male",
    "pop_f_20_40":    "row_3-Female",
    "pop_m_40_60":    "row_4-Male",
    "pop_f_40_60":    "row_4-Female",
    "pop_m_60p":      "row_5-Male",
    "pop_f_60p":      "row_5-Female",
    "injured_f":      "injure-Females",
    "injured_m":      "injure-Males",
    "missing_f":      "miss-Females",
    "missing_m":      "miss-Males",
    "dead_f":         "dead-Females",
    "dead_m":         "dead-Males",
    "h_minor_n":      "slight-Number of Houses",
    "h_minor_ppl":    "slight-Estimated",
    "h_moderate_n":   "moderate-Number of Houses",
    "h_moderate_ppl": "moderate-Estimated",
    "h_signif_n":     "significant-Number of Houses",
    "h_signif_ppl":   "significant-Estimated",
    "h_destroyed_n":  "destoyed-Number of Houses",
    "h_destroyed_ppl":"destoyed-Estimated",
    "kitchen_partial":  "kitchens partially",
    "kitchen_destroyed":"kitchens completely",
    "evac_centre_exists":"Evacuation Centre in the Community",
    "evac_ppl_yn":    "People Living in the Evacuation",
    "evac_f_lt1":     "e_less1-Females",
    "evac_m_lt1":     "e_less1-Males",
    "evac_f_1_5":     "e1to5-Females",
    "evac_m_1_5":     "e1to5-Males",
    "evac_f_6_14":    "e6to14yrs-Females",
    "evac_m_6_14":    "e6to14yrs-Males",
    "evac_f_15_24":   "e15to24yrs-Females",
    "evac_m_15_24":   "e15to24yrs-Males",
    "evac_f_25_59":   "e25to59yrs-Females",
    "evac_m_25_59":   "e25to59yrs-Males",
    "evac_f_60p":     "e60plus-Females",
    "evac_m_60p":     "e60plus-Males",
    "evac_type":      "Type of evacuation centre?",
    "evac_women_space":   "separate space for women",
    "evac_children_space":"safe space for children",
    "evac_walk_time": "walk from the evacuation centre",
    "living_elsewhere":"living elsewhere after disaster",
    "hh_f_lt1":       "female-less than 1 yr",
    "hh_f_1_5":       "female-1 to 5 yrs",
    "hh_f_6_14":      "female-6 to 14 yrs",
    "hh_f_15_24":     "female-15 to 24 yrs",
    "hh_f_25_59":     "female-25 to 59 yrs",
    "hh_f_60p":       "female-60 plus",
    "hh_m_lt1":       "male-less than 1 yr",
    "hh_m_1_5":       "male-1 to 5 yrs",
    "hh_m_6_14":      "male-6 to 14 yrs",
    "hh_m_15_24":     "male-15 to 24 yrs",
    "hh_m_25_59":     "male-25 to 59 yrs",
    "hh_m_60p":       "male-60 plus",
    "hh_kitchen_damaged":"cooking material damaged",
    "hh_house_damaged":"main house damaged",
    "disability":     "special assistance because of difficulties",
    "disability_seeing":"Difficulty seeing",
    "disability_hearing":"difficulty hearing",
    "disability_walking":"difficulty walking",
    "disability_remembering":"difficulty remembering",
    "disability_selfcare":"difficulty (with self-care",
    "disability_communicating":"difficulty communicating",
    "pregnant":       "pregnant women",
    "breastfeeding":  "breast-feeding mothers",
    "hh_food_garden_impact":"impact on your food garden",
    "hh_food_source": "main source of food after",
    "hh_meals_day":   "meals a day",
    "hh_income_source":"source of income before",
    "hh_income_affected":"income affected after",
    "hh_market_operating":"markets and shops operating",
    "hh_family_ill":  "family members ill after",
    "hh_family_injured":"family members injured as a result",
    "hh_treatment_where":"go to get treated",
    "hh_health_time": "nearest health facility",
    "hh_water_damaged":"water sources damaged",
    "hh_clean_water": "enough clean water",
    "hh_water_source":"main source of water after",
    "hh_water_walk":  "walk your water source",
    "hh_toilet_type": "usual type of toilet",
    "hh_toilet_access":"access your usual type of toilet",
    "hh_toilet_walk": "walk to the toilet",
    "hh_school_attend":"children able to attend school",
    "hh_school_reason":"main reason for not going to school?",
    "hh_feel_safe":   "feel safe in your village",
    "hh_fear_reasons":"reasons for your fear?",
    "hh_relief_food": "assistance have you received so far?/Food",
    "hh_relief_nfi":  "assistance have you received so far?/Non",
    "hh_relief_water":"assistance have you received so far?/Water",
    "hh_relief_cash": "assistance have you received so far?/Cash",
    "hh_relief_none": "assistance have you received so far?/No relief",
    "hh_provider_govt":"relief assistance?/Government",
    "hh_provider_ngo":"relief assistance?/NGO",
    "hh_provider_rc": "relief assistance?/Red Cross",
    "hh_provider_un": "relief assistance?/UN",
    "hh_provider_wantok":"relief assistance?/Wantoks",
    "hh_provider_none":"relief assistance?/No one",
    "school_functioning":"schools functioning as normal",
    "school_reason":  "schools not functioning, why?",
    "school_reason_materials":"Learning and teaching materials",
    "school_reason_water":"schools not functioning, why?/No water",
    "school_reason_homes":"children are unable",
    "school_reason_building":"School facilities/building damaged",
    "school_reason_road":"unable to access school due to road",
    "school_reason_other":"schools not functioning, why?/Other",
    "school_children_affected":"number of school children affected",
    "health_functioning":"health facilities functioning",
    "health_reason":  "health facilities not functioning, why?",
    "health_reason_building":"health facilities not functioning, why?/Building",
    "health_reason_equip":"Equipment damaged",
    "health_reason_water":"health facilities not functioning, why?/No water",
    "health_reason_elec":"No electricty",
    "health_reason_med":"No medicine",
    "health_reason_road":"No access due to road",
    "health_reason_other":"health facilities not functioning, why?/Other",
    "road_condition": "condition of access roads",
    "church_condition":"condition of church",
    "wharf_condition":"condition of main wharf",
    "water_infra_condition":"communal water source",
    "bridge_condition":"condition of the bridge",
    "food_garden_damage":"Damage to Food Gardens",
    "livestock_affected":"Lifestock Affected",
    "livestock_piggery":"Livestock Affected/Piggery",
    "livestock_poultry":"Livestock Affected/Poultry",
    "livestock_cattle":"Livestock Affected/Cattle",
    "livestock_goat":"Livestock Affected/Goat",
    "cash_crops_affected":"Cash Crops Affected?",
    "cash_coconut":  "Cash Crops Affected/Coconut",
    "cash_cocoa":    "Cash Crops Affected/Cocoa",
    "cash_kava":     "Cash Crops Affected/Kava",
    "cash_vanilla":  "Cash Crops Affected/Vanilla",
    "cash_noni":     "Cash Crops Affected/Noni",
    "cash_ginger":   "Cash Crops Affected/Ginger",
    "fisheries_affected":"Fisheries Activities Affected",
    "fisheries_seaweed":"fisheries activities/Seaweed",
    "fisheries_tilapia":"fisheries activities/Tilapia",
    "crop_livestock_obs":"observation on crops and livestock",
    "svc_health":    "Access to Health Care",
    "svc_education": "Access to Education",
    "svc_water":     "Clean Water Availability",
    "svc_food":      "Food Availability",
    "svc_market":    "Access to Markets",
    "svc_cooking":   "Cooking Utensils",
    "svc_transport": "Transportation",
    "svc_fuel":      "Fuel availability",
    "svc_comms":     "Information and Communication",
    "svc_sanitation":"Sanitation facilities",
    "security_obs":  "security situation",
    "impact_comments":"impact of disaster in the village",
    "uuid":          "_uuid",
    "submission_time":"_submission_time",
}


def remap_columns(csv_path):
    """Read CSV header and build a column index map (1-based) for core.C keys."""
    import csv as csv_mod
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv_mod.reader(f, delimiter=";")
        headers = next(reader)

    new_c = {}
    missing = []
    for key, pattern in _HEADER_PATTERNS.items():
        found = None
        for idx, h in enumerate(headers, 1):
            if pattern in h:
                found = idx
                break
        if found:
            new_c[key] = found
        else:
            missing.append(key)

    if missing:
        print(f"  WARNING: {len(missing)} columns not found in CSV header:")
        for k in missing:
            print(f"    - {k}: pattern '{_HEADER_PATTERNS[k]}'")
    else:
        print(f"  All {len(new_c)} columns mapped successfully")

    return new_c


# ── analysis pipeline ────────────────────────────────────────────────────

def run_analysis(csv_path, sharepoint_dir=None):
    """Run the IDA analysis pipeline using the downloaded CSV.

    Delegates to analyze_ida_maila.main() which handles column remapping
    and workbook generation via ida_maila.core.
    """
    sys.path.insert(0, str(BASE_DIR / "scripts"))
    import ida_maila.core as core_mod
    core_mod.IDA_PATH = csv_path

    from analyze_ida_maila import main as run_main
    run_main(offline=True, sharepoint_dir=sharepoint_dir)


# ── CLI ──────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Download KoBo IDA data and run analysis pipeline")
    parser.add_argument("--check", action="store_true",
                        help="Verify API connectivity and list projects only")
    parser.add_argument("--download-only", action="store_true",
                        help="Download CSV without running analysis")
    parser.add_argument("--sharepoint", type=str, default=None,
                        help="Path to SharePoint sync folder for output copies")
    parser.add_argument("--json", action="store_true",
                        help="Also save raw JSON alongside CSV")
    args = parser.parse_args()

    print("=" * 60)
    print("KoboToolbox IDA Data Pipeline — TC Maila (Solomon Islands)")
    print("=" * 60)
    print(f"  Server: {KOBO_SERVER}")
    print(f"  User:   {KOBO_USER}")

    token = get_token()
    print(f"  Token:  {token[:8]}...")

    if args.check:
        print("\n--- API Connectivity Check ---")
        result = _api("assets/?format=json&limit=20", token=token)
        print(f"  Projects found: {result.get('count', '?')}")
        for a in result.get("results", []):
            marker = " <-- IDA" if PROJECT_NEEDLE.lower() in a.get("name", "").lower() else ""
            print(f"    - {a.get('name')}  [{a['uid']}]{marker}")
        print("\nConnectivity OK.")
        return

    uid = find_asset_uid(token)
    print(f"  Asset:  {uid}")

    csv_path = download_submissions_csv(token, uid)

    # Record download timestamp in ida_tracking.json
    _tracking = IDA_DIR / "ida_tracking.json"
    try:
        import json as _json
        _ts_now = datetime.now(timezone(timedelta(hours=2))).strftime("%Y-%m-%d %H:%M")
        _data = _json.loads(_tracking.read_text()) if _tracking.exists() else {}
        _data["last_download"] = _ts_now
        _tracking.write_text(_json.dumps(_data, indent=2, ensure_ascii=False))
        print(f"  Recorded download timestamp: {_ts_now}")
    except Exception as e:
        print(f"  Warning: could not record download timestamp: {e}")

    if args.json:
        records = download_submissions_json(token, uid)
        json_path = IDA_DIR / csv_path.name.replace(".csv", ".json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
        print(f"  JSON saved: {json_path.name}")

    if args.download_only:
        print("\nDownload complete (--download-only). Skipping analysis.")
        return

    print("\n--- Running IDA Analysis Pipeline ---")
    run_analysis(csv_path, sharepoint_dir=args.sharepoint)
    print("\nDone.")


if __name__ == "__main__":
    main()
