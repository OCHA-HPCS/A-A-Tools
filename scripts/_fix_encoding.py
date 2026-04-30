"""Fix encoding corruption from PowerShell Set-Content."""
p = "scripts/_fuel_cost_analysis.py"

# Read as raw bytes
with open(p, "rb") as f:
    raw = f.read()

# Check if BOM present
if raw[:3] == b'\xef\xbb\xbf':
    raw = raw[3:]  # strip BOM

# Decode as utf-8
text = raw.decode("utf-8")

# Fix double-encoded UTF-8 (common when PowerShell writes UTF-8 with BOM then re-reads)
# The pattern "â€"" is em-dash bytes (E2 80 94) re-interpreted as cp1252
replacements = {
    "\u00e2\u20ac\u201c": "\u2014",   # â€" → — (em-dash)
    "\u00e2\u20ac\u201d": "\u2014",   # â€" variant
    "\u00e2\u20ac\u2122": "\u2019",   # â€™ → '
    "\u00e2\u20ac\u0153": "\u201c",   # â€œ → "
    "\u00e2\u20ac\ufffd": "\u201d",   # â€ → "
}

# More reliable: find the actual corrupt sequences
import re
# Common pattern: â€" for em-dash
text = text.replace("â€"", "\u2014")
text = text.replace("â€"", "\u2013")  
text = text.replace("â€™", "\u2019")
text = text.replace("â€œ", "\u201c")
text = text.replace("â€\x9d", "\u201d")

with open(p, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)

# Verify
with open(p, "r", encoding="utf-8") as f:
    content = f.read()
    
bad = content.count("â€")
print(f"Remaining bad sequences: {bad}")
if bad:
    # Find and show context
    for m in re.finditer(r".{10}â€.{10}", content):
        print(f"  ...{m.group()}...")
print("Done")
