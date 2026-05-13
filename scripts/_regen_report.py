"""One-time helper: regenerate Gezani report to verify total population row."""
import sys
sys.path.insert(0, ".")

from scripts.initial_impact.report_model import build_report
from scripts.initial_impact.export_markdown import export_markdown
from pathlib import Path

rpt = build_report("gezani-mdg")
print(f"Total exposed: {rpt.headline.exposed_population_total:,}")
print(f"  64kt: {rpt.headline.exposed_population_64kt:,}")
print(f"  50kt: {rpt.headline.exposed_population_50kt:,}")
print(f"  34kt: {rpt.headline.exposed_population_34kt:,}")

out = Path("output/gezani-mdg/reports/Initial Impact/initial_impact_gezani-mdg.md")
export_markdown(rpt, out)
print(f"Report regenerated at: {out}")
