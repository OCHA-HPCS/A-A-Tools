"""Test ReliefWeb and GDACS API connectivity using .env credentials."""
import json
import os
import urllib.request

from dotenv import load_dotenv

load_dotenv()

appname = os.getenv("RELIEFWEB_API_APPNAME", "")

# === ReliefWeb API ===
print("=== ReliefWeb API Test (V2) ===")
print(f"Appname: {appname[:40]}...")

# ReliefWeb v2 POST with JSON body
rw_url = f"https://api.reliefweb.int/v2/reports?appname={appname}"
body = json.dumps({
    "limit": 2,
    "filter": {"field": "disaster.name", "value": "Typhoon Sinlaku"},
    "fields": {"include": ["title", "date.original", "source.name"]},
}).encode()
try:
    req = urllib.request.Request(rw_url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())
        count = data.get("totalCount", 0)
        print(f"  POST /v2/reports: {count} results, HTTP {resp.status}")
        for d in data.get("data", [])[:3]:
            print(f"  -> {d['fields']['title']}")
except Exception as e:
    print(f"  POST /v2/reports: {e}")

# Also try GET on disasters
try:
    rw_url2 = f"https://api.reliefweb.int/v2/disasters?appname={appname}&limit=1&query[value]=sinlaku"
    req2 = urllib.request.Request(rw_url2)
    with urllib.request.urlopen(req2, timeout=15) as resp:
        data = json.loads(resp.read())
        count = data.get("totalCount", 0)
        print(f"  GET /v2/disasters: {count} results, HTTP {resp.status}")
        for d in data.get("data", [])[:3]:
            print(f"  -> {d['fields']['name']}")
except Exception as e:
    print(f"  GET /v2/disasters: {e}")

print()

# === GDACS API ===
print("=== GDACS API Test ===")

# Events endpoint
try:
    g_url = "https://www.gdacs.org/gdacsapi/api/1.0/Events?eventlist=TC&fromdate=2026-04-08&todate=2026-04-22"
    req3 = urllib.request.Request(g_url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req3, timeout=15) as resp:
        data = json.loads(resp.read())
        features = data.get("features", [])
        print(f"  Events endpoint: {len(features)} TCs, HTTP {resp.status}")
        for f in features:
            p = f.get("properties", {})
            print(f"  -> {p.get('eventid','?')} {p.get('eventname','?')} (wind: {p.get('current_windspeed','?')} km/h)")
except Exception as e:
    print(f"  Events endpoint: {e}")

# GeoJSON track download
try:
    g_url2 = "https://www.gdacs.org/contentdata/resources/TC/1001270/geojson_1001270_16.geojson"
    req4 = urllib.request.Request(g_url2, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req4, timeout=15) as resp:
        raw = resp.read()
        print(f"  GeoJSON track: {len(raw):,} bytes, HTTP {resp.status}")
except Exception as e:
    print(f"  GeoJSON track: {e}")

# JTWC raw data
try:
    g_url3 = "https://www.gdacs.org/contentdata/resources/TC/1001270/JTWC/16/all_inpData.txt"
    req5 = urllib.request.Request(g_url3, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req5, timeout=15) as resp:
        raw = resp.read().decode()
        lines = raw.strip().split("\n")
        print(f"  JTWC raw data: {len(lines)} lines, HTTP {resp.status}")
        print(f"    Header: {lines[0]}")
        print(f"    First:  {lines[1]}")
        print(f"    Last:   {lines[-1]}")
except Exception as e:
    print(f"  JTWC raw data: {e}")

print("\nDone.")
