"""One-time script to update chuuk_severity.csv with IDA data (14 municipalities)."""
import csv
from pathlib import Path

sev_path = Path(__file__).parent.parent / "data/events/sinlaku-fsm/severity/chuuk_severity.csv"
rows = list(csv.DictReader(open(sev_path, encoding="utf-8")))

# IDA-based updates: pcode -> (new_phase, new_label, source_append, justification_append)
updates = {
    "FM210": (5, "Phase 5 – Extreme impact / critical conditions",
              "; IDA (KoboToolbox, 21 Apr 2026)",
              "; IDA (21 Apr): ALL 655 houses destroyed, 2 dead, 1000 sick, 277 displaced, food <1 week, Weak coping -- upgraded from Phase 4"),
    "FM211": (5, "Phase 5 – Extreme impact / critical conditions",
              "; IDA (KoboToolbox, 20 Apr 2026)",
              "; IDA (20 Apr): 26 houses destroyed + 46 major damage (41% of 178 HH), 290 displaced, no health access, Weak coping -- upgraded from Phase 4"),
    "FM217": (4, "Phase 4 – High impact",
              "; IDA (KoboToolbox, 19-21 Apr 2026)",
              "; IDA (19-21 Apr): 1 dead, 3 missing, no health access (village 1 of 2 submissions); 3 houses destroyed, food 2 weeks -- upgraded from Phase 3"),
    "FM219": (3, "Phase 3 – Moderate impact",
              "; IDA (KoboToolbox, 21 Apr 2026)",
              "; IDA (21 Apr): 1 house destroyed, 25 minor damage, 4 displaced, Moderate coping -- confirms Phase 3"),
    "FM220": (3, "Phase 3 – Moderate impact",
              "; IDA (KoboToolbox, 20 Apr 2026)",
              "; IDA (20 Apr): no housing damage, 0 displaced, food 3 weeks, Moderate coping -- confirms Phase 3"),
    "FM225": (3, "Phase 3 – Moderate impact",
              "; IDA (KoboToolbox, 19 Apr 2026)",
              "; IDA (19 Apr): 4 minor damage, 0 displaced, food 1 week, no safe water, Moderate coping -- confirms Phase 3"),
    "FM227": (3, "Phase 3 – Moderate impact",
              "; IDA (KoboToolbox, 19 Apr 2026)",
              "; IDA (19 Apr): 3 minor damage, 0 displaced, food 2 weeks, Moderate coping -- confirms Phase 3"),
    "FM230": (3, "Phase 3 – Moderate impact",
              "; IDA (KoboToolbox, 21 Apr 2026)",
              "; IDA (21 Apr): 4 minor damage, 44 displaced, food 2 weeks, safe water (2 weeks), Strong coping -- confirms Phase 3"),
    "FM232": (4, "Phase 4 – High impact",
              "; IDA (KoboToolbox, 21-22 Apr 2026)",
              "; IDA (21-22 Apr): 9 destroyed + 15 major (75% of 32 HH), 66 displaced, food 1 week, Strong coping -- upgraded from Phase 3"),
    "FM234": (4, "Phase 4 – High impact",
              "; IDA (KoboToolbox, 21 Apr 2026)",
              "; IDA (21 Apr): 9 destroyed + 10 major (61% of 31 HH), 51 displaced, food <1 week, Strong coping -- upgraded from Phase 3"),
    "FM235": (4, "Phase 4 – High impact",
              "; IDA (KoboToolbox, 21 Apr 2026)",
              "; IDA (21 Apr): 8 destroyed + 32 major (69% of 58 HH), 126 displaced, 36 sick, food 2 weeks -- upgraded from Phase 3"),
    "FM236": (5, "Phase 5 – Extreme impact / critical conditions",
              "; IDA (KoboToolbox, 19 Apr 2026)",
              "; IDA (19 Apr): 1 destroyed + 8 major, 109 displaced (50% of pop), food <1 week, Moderate coping -- confirms Phase 5"),
    "FM207": (5, "Phase 5 – Extreme impact / critical conditions",
              "; IDA (KoboToolbox, 22 Apr 2026)",
              "; IDA (22 Apr): 150 destroyed + 120 major (73% of 530 HH), 1779 displaced, 127 sick, food <1 week, no health access -- confirms Phase 5"),
    "FM208": (5, "Phase 5 – Extreme impact / critical conditions",
              "; IDA (KoboToolbox, 22 Apr 2026)",
              "; IDA (22 Apr): 12 destroyed + 27 major (42% of 92 HH), 79 displaced, 1 dead, food <1 week, no health access -- confirms Phase 5"),
}

changed = 0
confirmed = 0
for row in rows:
    pcode = row["adm2_pcode"]
    if pcode in updates:
        new_phase, new_label, src_append, just_append = updates[pcode]
        old_phase = int(row["severity_phase"])
        row["severity_phase"] = str(new_phase)
        row["severity_label"] = new_label
        row["source"] = row["source"] + src_append
        row["justification"] = row["justification"] + just_append
        if old_phase != new_phase:
            changed += 1
            print(f"  UPGRADED: {row['adm2_name']} ({pcode}) {old_phase} -> {new_phase}")
        else:
            confirmed += 1
            print(f"  CONFIRMED: {row['adm2_name']} ({pcode}) Phase {new_phase}")

with open(sev_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"\nUpdated {sev_path}")
print(f"Municipalities upgraded: {changed}")
print(f"Municipalities confirmed: {confirmed}")
print(f"Total with IDA data: {len(updates)}")
