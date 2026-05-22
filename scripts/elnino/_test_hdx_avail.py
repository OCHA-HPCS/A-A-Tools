"""Quick test: check HDX COD-AB and COD-PS availability for Pacific countries."""
import requests
import json

HEADERS = {"User-Agent": "A-A-Tools/1.0"}
COUNTRIES = ["fji", "png", "slb", "vut", "wsm", "ton", "kir", "tuv", "mhl", "fsm", "plw", "phl", "idn", "tls", "vnm", "khm", "mmr", "lao", "tha", "bgd", "npl", "pak"]

print("=" * 80)
print(f"{'ISO3':<5} {'COD-AB':<10} {'COD-PS':<10} {'AB Resources':<15} {'PS Resources'}")
print("-" * 80)

for iso3 in COUNTRIES:
    ab_status = "?"
    ps_status = "?"
    ab_count = 0
    ps_count = 0

    # Check COD-AB
    try:
        r = requests.get(f"https://data.humdata.org/api/3/action/package_show?id=cod-ab-{iso3}", headers=HEADERS, timeout=15)
        if r.status_code == 200 and r.json().get("success"):
            ab_status = "YES"
            resources = r.json()["result"]["resources"]
            ab_count = len(resources)
            # Show shapefile resources
            shp_resources = [res for res in resources if "shp" in res.get("format", "").lower() or "shp" in res.get("name", "").lower()]
            ab_count = len(shp_resources)
        else:
            ab_status = "NO"
    except Exception as e:
        ab_status = f"ERR"

    # Check COD-PS
    try:
        r = requests.get(f"https://data.humdata.org/api/3/action/package_show?id=cod-ps-{iso3}", headers=HEADERS, timeout=15)
        if r.status_code == 200 and r.json().get("success"):
            ps_status = "YES"
            resources = r.json()["result"]["resources"]
            ps_count = len(resources)
        else:
            ps_status = "NO"
    except Exception as e:
        ps_status = f"ERR"

    print(f"{iso3.upper():<5} {ab_status:<10} {ps_status:<10} {ab_count:<15} {ps_count}")

print("=" * 80)
