"""Extract Chuuk severity data from the Sinlaku final docx."""
from docx import Document

doc = Document(r"output\output-sinlaku\Typhoon_Sinlaku_SA_Improved-VF_20260421-1602CET.docx")

for i, t in enumerate(doc.tables):
    rows = [[c.text.strip() for c in r.cells] for r in t.rows]
    flat = " ".join(c for row in rows for c in row).lower()
    if "chuuk" in flat and any(kw in flat for kw in ["jiaf", "phase", "severity", "extreme"]):
        print(f"=== TABLE {i} ===")
        for row in rows:
            print(" | ".join(row))
        print()
