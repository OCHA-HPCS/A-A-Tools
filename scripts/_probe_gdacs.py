"""Probe GDACS API to discover correct episode IDs and track URLs."""
import urllib.request
import json

def probe_episodes(event_id):
    url = f"https://www.gdacs.org/gdacsapi/api/events/getepisodes?eventtype=TC&eventid={event_id}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read())
        
        features = data.get("features", [])
        print(f"\n  Event {event_id}: {len(features)} episodes")
        for ep in features:
            props = ep.get("properties", {})
            epid = props.get("episodeid", "?")
            fromdate = props.get("fromdate", "?")
            todate = props.get("todate", "?")
            alertlevel = props.get("alertlevel", "?")
            source = props.get("source", "?")
            name = props.get("name", "?")
            print(f"    episode={epid}, from={fromdate}, to={todate}, alert={alertlevel}, source={source}, name={name}")
        
        if not features:
            print(f"    (no features, keys={list(data.keys())})")
            if len(str(data)) < 2000:
                print(f"    raw: {json.dumps(data, indent=2)[:1000]}")
    except Exception as e:
        print(f"  Event {event_id}: ERROR {e}")


def probe_track_url(event_id, episode_id, source):
    """Try to fetch a track URL and show first 500 chars."""
    url = f"https://www.gdacs.org/contentdata/resources/TC/{event_id}/{source}/{episode_id}/all_inpData.txt"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            text = r.read().decode("utf-8", errors="replace")
        print(f"    {source}/ep{episode_id}: {len(text)} bytes")
        print(f"      Preview: {text[:300]}")
        return True
    except Exception as e:
        print(f"    {source}/ep{episode_id}: {e}")
        return False


print("=" * 60)
print("PROBING GDACS API FOR EPISODE IDS")
print("=" * 60)

for eid in [1001230, 1001234, 1001233]:
    probe_episodes(eid)

# Also try to discover track data with different episode IDs
print("\n" + "=" * 60)
print("PROBING TRACK DATA URLS")
print("=" * 60)

events = [
    (1001230, "MELISSA"),
    (1001234, "FUNG-WONG"),
    (1001233, "KALMAEGI"),
]

for event_id, name in events:
    print(f"\n  {name} ({event_id}):")
    for source in ["JTWC", "RSMC", "NOAA"]:
        for ep in range(1, 60, 5):
            if probe_track_url(event_id, ep, source):
                break
