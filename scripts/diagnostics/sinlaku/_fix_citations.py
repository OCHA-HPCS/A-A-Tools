"""
One-time script to replace ChatGPT internal citation tags (citeturnXsearchY, fileciteturnXfileY)
with numbered inline citations [N] matching the source list for the 27 April 2026 SA report.
"""
import re
import sys

INPUT = r"c:\Users\Hussain\Fawad-Software-Projects\A-A-Tools\output\sinlaku-fsm\reports\Humanitarian-SA-Chuuk-State-27042026-17h42CEST-VF.md"

# ── Source mapping ──────────────────────────────────────────────────────────
# ChatGPT "turnX searchY" web-search references → source number
SEARCH_MAP = {
    (0, 0):  8,   # FSM Presidential Emergency Declaration (gov.fm)
    (0, 1):  4,   # ABC Pacific Beat – resource supply / water contamination (16 Apr)
    (0, 4):  5,   # ABC Pacific Beat – infrastructure damage (19 Apr)
    (3, 7):  2,   # ReliefWeb disaster page / NASA (287 km/h)
    (5, 0):  2,   # NASA Earth Observatory
    (5, 5):  20,  # NASA Applied Sciences
    (6, 0):  12,  # FSM Dept of Health and Social Affairs
    (6, 1):  11,  # Vital FSMPC
    (6, 2):  12,  # FSM Dept of Health and Social Affairs
    (7, 0):  2,   # NASA / disaster page
    (7, 9):  14,  # Marianas Press – Guam donation drive
    (8, 0):  10,  # Pacific Island Times
    (10, 2): 11,  # Vital FSMPC – airport refueling
    (12, 0): 6,   # UN System in Micronesia
    (12, 6): 9,   # Pacific Disaster Center
}

# ChatGPT "turnX fileY" connector-file references → source number
FILE_MAP = {
    (1, 0):  17,  # UNDAC Debrief 24 Apr
    (1, 1):  16,  # UNDAC Debrief 23 Apr
    (1, 2):  3,   # CDEOC Situation Report No. 7
    (2, 0):  18,  # UNICEF Pacific emergency supplies
    (2, 1):  13,  # WHO WPRO early recovery
    (2, 2):  19,  # IOM Asia Pacific
    (3, 0):  7,   # Previous SA (24 Apr)
    (5, 11): 21,  # IDA Analytical Workbook
    (6, 1):  1,   # SA Template / IDA severity baseline
}


def _replace_cite_block(match):
    """Replace a citeturnXsearchY... block with [N][M]..."""
    text = match.group(0)
    refs = set()
    for m in re.finditer(r'turn(\d+)search(\d+)', text):
        key = (int(m.group(1)), int(m.group(2)))
        num = SEARCH_MAP.get(key)
        if num:
            refs.add(num)
        else:
            print(f"WARNING: unmapped search citation {key}", file=sys.stderr)
            refs.add(key)  # keep as-is for debugging
    return ''.join(f'[{r}]' for r in sorted(refs))


def _replace_filecite_block(match):
    """Replace a fileciteturnXfileY... block with [N][M]..."""
    text = match.group(0)
    refs = set()
    for m in re.finditer(r'turn(\d+)file(\d+)', text):
        key = (int(m.group(1)), int(m.group(2)))
        num = FILE_MAP.get(key)
        if num:
            refs.add(num)
        else:
            print(f"WARNING: unmapped file citation {key}", file=sys.stderr)
            refs.add(key)
    return ''.join(f'[{r}]' for r in sorted(refs))


def main():
    with open(INPUT, 'r', encoding='utf-8') as f:
        content = f.read()

    # Strip ChatGPT private-use Unicode characters that wrap citations
    # U+E200 = start of citation, U+E201 = end of citation, U+E202 = separator
    content = content.replace('\ue200', '').replace('\ue201', '').replace('\ue202', '')

    # Replace filecite blocks first (longer prefix avoids partial matches)
    content = re.sub(r'filecite(?:turn\d+file\d+)+', _replace_filecite_block, content)
    # Then replace cite blocks
    content = re.sub(r'cite(?:turn\d+search\d+)+', _replace_cite_block, content)

    # Merge adjacent citation brackets separated only by whitespace:  [1] [3] → [1][3]
    content = re.sub(r'\]\s+\[', '][', content)

    # Count remaining un-replaced tags as a sanity check
    leftover_cite = re.findall(r'cite(?:turn\d+search\d+)', content)
    leftover_file = re.findall(r'filecite(?:turn\d+file\d+)', content)
    if leftover_cite or leftover_file:
        print(f"WARNING: {len(leftover_cite)} cite and {len(leftover_file)} filecite tags remain!", file=sys.stderr)

    with open(INPUT, 'w', encoding='utf-8') as f:
        f.write(content)

    # Report
    print("Citation replacement complete.")
    cite_count = len(re.findall(r'\[\d+\]', content))
    print(f"Total inline citation brackets in output: {cite_count}")


if __name__ == '__main__':
    main()
