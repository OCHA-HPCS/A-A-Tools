"""One-time script to clean Unicode characters from the SA report for easier editing."""

import sys

path = r"c:\Users\Hussain\Fawad-Software-Projects\A-A-Tools\output\sinlaku-fsm\reports\Humanitarian-SA-Chuuk-State-27042026-17h42CEST-VF.md"

text = open(path, encoding="utf-8").read()

replacements = {
    "\u2014": "--",     # EM DASH -> --
    "\u2019": "'",      # RIGHT SINGLE QUOTATION MARK -> apostrophe
    "\u2713": "[x]",    # CHECK MARK -> [x]
    "\u2265": ">=",     # GREATER-THAN OR EQUAL TO
    "\u2192": "->",     # RIGHTWARDS ARROW
}

for old, new in replacements.items():
    count = text.count(old)
    if count:
        text = text.replace(old, new)
        print(f"  Replaced U+{ord(old):04X} ({old!r}) x{count} -> {new!r}")

# Verify remaining non-ASCII (degree sign and en dash are fine to keep)
remaining = set()
for ch in text:
    code = ord(ch)
    if code > 127 and code not in (10, 13):
        remaining.add(f"U+{code:04X} {ch!r}")

print(f"  Remaining non-ASCII: {remaining or 'none except degree/en-dash'}")

with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)

print("  File saved (LF line endings preserved).")
