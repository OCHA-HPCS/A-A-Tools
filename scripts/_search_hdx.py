"""Search HDX API for COD-AB boundary datasets."""
import urllib.request
import json

countries = {"JAM": "jamaica", "PHL": "philippines", "VNM": "viet-nam"}

for iso3, name in countries.items():
    url = f"https://data.humdata.org/api/3/action/package_search?q=cod-ab+{name}&rows=3"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
        results = data.get("result", {}).get("results", [])
        print(f"\n{iso3} ({name}): {len(results)} datasets")
        for ds in results[:2]:
            print(f"  Dataset: {ds['name']}")
            print(f"  Title: {ds['title']}")
            for res in ds.get("resources", []):
                fmt = res.get("format", "").upper()
                if fmt in ("SHP", "ZIP", "ZIPPED SHAPEFILE"):
                    print(f"    SHP: {res['name']}")
                    print(f"    URL: {res['url']}")
    except Exception as e:
        print(f"{iso3}: ERROR {e}")
