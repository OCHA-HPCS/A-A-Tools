"""Temp: analyze Copernicus observed areas for landslides."""
import csv
from collections import Counter

with open("data/events/sinlaku-fsm/sat-imagery/processed/copernicus_observed_areas.csv") as f:
    rows = list(csv.DictReader(f))
print(f"Total observed area records: {len(rows)}")
types = Counter(r["event_type"] for r in rows)
obs = Counter(r["observation_type"] for r in rows)
notations = Counter(r["notation"] for r in rows)
print(f"Event types: {dict(types)}")
print(f"Observation types: {dict(obs)}")
print(f"Notations: {dict(notations)}")
ls = [r for r in rows if "landslide" in r["event_type"].lower() or "landslide" in r["observation_type"].lower() or "landslide" in r["notation"].lower()]
print(f"Landslide records: {len(ls)}")
if ls:
    total = sum(float(r["area_hectares"]) for r in ls)
    print(f"Landslide total area: {total:.2f} ha")
tc = [r for r in rows if "tree" in r["notation"].lower()]
total_tc = sum(float(r["area_hectares"]) for r in tc)
print(f"Tree cover loss: {len(tc)} records, {total_tc:.2f} ha")

# Transport damage
with open("data/events/sinlaku-fsm/sat-imagery/processed/copernicus_transport_damage.csv") as f:
    t_rows = list(csv.DictReader(f))
print(f"\nTransport damage records: {len(t_rows)}")
if t_rows:
    print(f"Transport columns: {list(t_rows[0].keys())}")
    t_types = Counter(r.get("damage_grade", "") for r in t_rows)
    print(f"Transport damage grades: {dict(t_types)}")
