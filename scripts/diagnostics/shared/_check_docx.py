"""Quick check of docx for artifacts."""
import re, sys
from docx import Document

doc = Document(sys.argv[1])
print(f"Paragraphs: {len(doc.paragraphs)}, Tables: {len(doc.tables)}")

puc = re.compile(r"[\ue000-\uf8ff]")
filecite = re.compile(r"[\ue200-\ue2ff]*filecite[\ue200-\ue2ff]*turn\d+file\d+[\ue200-\ue2ff]*", re.IGNORECASE)
fc = pc = 0
for p in doc.paragraphs:
    fc += len(filecite.findall(p.text))
    pc += len(puc.findall(p.text))
for t in doc.tables:
    for r in t.rows:
        for c in r.cells:
            for p in c.paragraphs:
                fc += len(filecite.findall(p.text))
                pc += len(puc.findall(p.text))
print(f"Filecite artifacts: {fc}, PUC chars: {pc}")

old_labels = ["Stress", "Severe", "Extreme", "Catastrophic", "Crisis", "Emergency", "Catastrophe"]
for i, t in enumerate(doc.tables):
    for r in t.rows:
        for c in r.cells:
            txt = c.text
            for lbl in old_labels:
                if lbl in txt and "Stressed" not in txt:
                    print(f"  Table {i}: old label '{lbl}' in: {txt[:80]}")
