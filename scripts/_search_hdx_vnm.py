"""Search HDX for Vietnam COD-AB."""
import urllib.request
import json

queries = [
    "cod-ab+vietnam",
    "administrative+boundaries+vietnam",
    "cod-ab-vnm",
]

for q in queries:
    url = f"https://data.humdata.org/api/3/action/package_search?q={q}&rows=5"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
        results = data.get("result", {}).get("results", [])
        print(f"\nQuery '{q}': {len(results)} results")
        for ds in results:
            name = ds["name"]
            title = ds["title"]
            has_shp = any(r.get("format", "").upper() in ("SHP", "ZIP", "ZIPPED SHAPEFILE") for r in ds.get("resources", []))
            if has_shp or "cod" in name.lower() or "boundary" in title.lower() or "admin" in title.lower():
                print(f"  {name}: {title}")
                for res in ds.get("resources", []):
                    fmt = res.get("format", "").upper()
                    if fmt in ("SHP", "ZIP", "ZIPPED SHAPEFILE"):
                        print(f"    SHP: {res['name']}")
                        print(f"    URL: {res['url']}")
    except Exception as e:
        print(f"Query '{q}': ERROR {e}")

# Also try direct package show
print("\n\nTrying package_show for cod-ab-vnm...")
try:
    url = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-vnm"
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read())
    ds = data.get("result", {})
    print(f"  Title: {ds.get('title')}")
    for res in ds.get("resources", []):
        fmt = res.get("format", "").upper()
        if fmt in ("SHP", "ZIP", "ZIPPED SHAPEFILE"):
            print(f"    SHP: {res['name']}")
            print(f"    URL: {res['url']}")
except Exception as e:
    print(f"  ERROR: {e}")
