"""Debug: inspect GDACS geometry format - find ALL Class values."""
import json
from collections import Counter

for eid in ["1001270", "1001234"]:
    path = f"data/validation/{eid}/geometry.geojson"
    try:
        g = json.load(open(path))
    except Exception as e:
        print(f"=== {eid}: ERROR {e}")
        continue

    feats = g.get("features", [])
    print(f"=== Event {eid}: {len(feats)} features ===")

    # Count all Class values
    classes = Counter()
    for f in feats:
        props = f.get("properties", {})
        cls = props.get("Class", "MISSING")
        classes[cls] += 1

    print("  Class distribution:")
    for cls, cnt in classes.most_common():
        print(f"    {cls}: {cnt}")

    # Find any wind-related features
    wind_feats = [f for f in feats if any(
        "wind" in str(v).lower() or "radii" in str(v).lower() or "kt" in str(v).lower()
        for v in f.get("properties", {}).values()
    )]
    print(f"\n  Wind-related features: {len(wind_feats)}")
    for wf in wind_feats[:5]:
        props = wf.get("properties", {})
        print(f"    Class={props.get('Class')} label={props.get('polygonlabel')}")

    # Show a Polygon_Point feature and a non-point feature
    for f in feats:
        props = f.get("properties", {})
        cls = props.get("Class", "")
        if "WindRadii" in cls or "wind" in cls.lower():
            print(f"\n  WIND FEATURE props:")
            print(json.dumps(props, indent=2)[:1500])
            break
        if "Green" in cls or "Orange" in cls or "Red_" in cls:
            print(f"\n  Alert envelope props:")
            print(json.dumps(props, indent=2)[:800])
            break
        if "Line_" in cls:
            print(f"\n  Track line props:")
            print(json.dumps(props, indent=2)[:800])
            break

    print()
