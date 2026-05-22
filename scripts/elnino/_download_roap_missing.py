"""Download COD data for the 9 ROAP countries missing from initial download."""
import subprocess
import sys

PYTHON = sys.executable
MISSING = ["BTN", "CHN", "IND", "JPN", "MYS", "MDV", "MNG", "PRK", "LKA"]

for iso3 in MISSING:
    print(f"\n{'='*40} {iso3} {'='*40}")
    subprocess.run(
        [PYTHON, "scripts/elnino/download_cod.py", "--country", iso3, "--type", "both"],
        cwd=r"c:\Users\Hussain\Fawad-Software-Projects\A-A-Tools",
    )

print("\n\nDone — all 9 ROAP countries processed.")
