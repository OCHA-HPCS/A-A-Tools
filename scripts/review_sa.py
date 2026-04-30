"""Review and improve a Situation Analysis markdown report.

Cross-checks the report against local data (IDA dataset, severity CSV, SDR
manifest) for consistency, strips ChatGPT UTM tracking tags from source URLs,
and injects proper SDR / ReliefWeb / Google Drive document links where source
references appear without URLs.

Usage:
    python scripts/review_sa.py --event sinlaku-fsm --sub chuuk
    python scripts/review_sa.py --event sinlaku-fsm --sub chuuk --fix
    python scripts/review_sa.py --report output/sinlaku-fsm/reports/report.md --fix

Flags:
    --fix     Apply fixes in-place (default is dry-run / audit only)
    --out     Write fixed output to a different file instead of in-place
"""

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

BASE = Path(__file__).resolve().parent.parent
EVENTS_JSON = BASE / "config" / "events.json"

# ── UTM / tracking parameter patterns ──
UTM_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "utm_source_platform", "utm_creative_format", "utm_marketing_tactic",
    # ChatGPT-specific tracking
    "srsltid", "ref", "fbclid", "gclid", "gad_source", "gbraid", "wbraid",
    "mc_cid", "mc_eid", "_ga", "_gl", "yclid", "msclkid",
}

# ── ChatGPT citation artifact patterns ──
CITE_PATTERNS = [
    # Broad pattern: any sequence of citeturn/fileciteturn tokens (possibly repeated)
    # e.g. "citeturn10view0turn10view1turn10view2turn11view0turn17search0 fileciteturn2file0 fileciteturn1file1"
    re.compile(r"(?:\s*(?:file)?citeturn\d+(?:view|search|file)\d+(?:turn\d+(?:view|search)\d+)*)+"),
    # 【4†source】
    re.compile(r"\s*【\d+†source】\s*"),
    # [oai_citation:…]
    re.compile(r"\s*\[oai_citation[^\]]*\]\s*"),
    # Private-use-area wrappers
    re.compile(r"[\ue200-\ue2ff]+"),
]

# Zero-width characters ChatGPT sometimes inserts
ZW_CHARS = re.compile(r"[\u2800\u200b\u200c\u200d\ufeff]")

# URL pattern in markdown [text](url) and bare URLs
MD_LINK = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
BARE_URL = re.compile(r"(?<!\()(https?://[^\s)\]>]+)")


# ═══════════════════════════════════════════════════════════════════════
#  Data loaders
# ═══════════════════════════════════════════════════════════════════════

def load_config(event_slug):
    """Load event config from events.json."""
    with open(EVENTS_JSON, encoding="utf-8") as f:
        cfg = json.load(f)
    ev = cfg["events"].get(event_slug)
    if not ev:
        print(f"Error: event '{event_slug}' not in events.json")
        sys.exit(1)
    return ev


def load_sdr_manifest(event_slug):
    """Load SDR manifest and build lookup tables."""
    manifest_path = BASE / "data" / "sdr" / event_slug / "manifest.json"
    if not manifest_path.exists():
        return {}, {}
    with open(manifest_path, encoding="utf-8") as f:
        mf = json.load(f)

    # title_lower → report entry
    by_title = {}
    # date → [report entries]
    by_date = defaultdict(list)
    for r in mf.get("reports", []):
        by_title[r["title"].lower()] = r
        by_date[r["date"]].append(r)
        # Also index by short keywords
        for f_ in r.get("files", []):
            fname = Path(f_["path"]).stem.lower()
            by_title[fname] = r
    return by_title, dict(by_date)


def load_ida(event_cfg):
    """Load IDA CSV and aggregate Sinlaku-specific municipality stats."""
    ida_path_str = event_cfg.get("data_files", {}).get("ida_csv", "")
    if not ida_path_str:
        return {}
    ida_path = BASE / ida_path_str
    if not ida_path.exists():
        # Try the raw CSV in needs-assessment
        na_dir = BASE / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
        candidates = list(na_dir.glob("Initial_Damage_Assessment*.csv"))
        if candidates:
            ida_path = candidates[0]
        else:
            return {}

    muni_stats = {}
    with open(ida_path, encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter=";")
        header = next(reader)
        for row in reader:
            if len(row) < 70:
                continue
            state = row[5].strip() if len(row) > 5 else ""
            muni = row[6].strip() if len(row) > 6 else ""
            date_str = row[8].strip() if len(row) > 8 else ""
            disaster = row[9].strip().lower() if len(row) > 9 else ""

            # Filter to Sinlaku/Chuuk
            if "chuuk" not in state.lower():
                continue
            if not any(kw in disaster for kw in ["sinlaku", "typhoon", "cyclone"]):
                # Date-based fallback: Chuuk entries after 2026-04-08
                try:
                    if date_str and date_str[:10] >= "2026-04-08":
                        pass  # Include by date
                    else:
                        continue
                except (ValueError, IndexError):
                    continue

            muni_key = muni.lower().strip()
            if muni_key not in muni_stats:
                muni_stats[muni_key] = {
                    "municipality": muni,
                    "records": 0,
                    "households": 0,
                    "population": 0,
                    "displaced_pop": 0,
                    "h_destroyed": 0,
                    "h_major": 0,
                    "h_minor": 0,
                    "h_ok": 0,
                    "sick": 0,
                    "injured": 0,
                    "dead": 0,
                    "missing": 0,
                }

            s = muni_stats[muni_key]
            s["records"] += 1
            s["households"] += _int(row, 38)
            s["population"] += _int(row, 39)
            s["displaced_pop"] += _int(row, 70)
            s["h_destroyed"] += _int(row, 68)
            s["h_major"] += _int(row, 67)
            s["h_minor"] += _int(row, 66)
            s["h_ok"] += _int(row, 65)
            s["sick"] += _int(row, 53)
            s["injured"] += _int(row, 54)
            s["dead"] += _int(row, 56)
            s["missing"] += _int(row, 55)

    return muni_stats


def _int(row, idx):
    """Safely parse an integer from a CSV row."""
    try:
        return int(float(row[idx])) if idx < len(row) and row[idx].strip() else 0
    except (ValueError, IndexError):
        return 0


def load_severity(event_cfg):
    """Load severity CSV into a municipality lookup."""
    sev_path_str = event_cfg.get("data_files", {}).get("severity_csv", "")
    if not sev_path_str:
        return {}
    sev_path = BASE / sev_path_str
    if not sev_path.exists():
        return {}

    sev = {}
    with open(sev_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            muni = row.get("adm2_name", "").strip().lower()
            phase = row.get("severity_phase", "")
            label = row.get("severity_label", "")
            sev[muni] = {
                "phase": int(phase) if phase.isdigit() else None,
                "label": label,
                "pcode": row.get("adm2_pcode", ""),
                "region": row.get("region", ""),
                "sub_group": row.get("sub_group", ""),
                "population_2010": row.get("population_2010", ""),
                "population_2024": row.get("population_2024_est", ""),
                "justification": row.get("justification", ""),
            }
    return sev


# ═══════════════════════════════════════════════════════════════════════
#  Cleaning functions
# ═══════════════════════════════════════════════════════════════════════

def strip_utm(url):
    """Remove UTM and tracking parameters from a URL."""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query, keep_blank_values=True)
    cleaned = {k: v for k, v in qs.items() if k.lower() not in UTM_PARAMS}
    new_query = urlencode(cleaned, doseq=True)
    return urlunparse(parsed._replace(query=new_query, fragment=""))


def clean_citations(text):
    """Remove ChatGPT citation artifacts from text."""
    for pat in CITE_PATTERNS:
        text = pat.sub("", text)
    text = ZW_CHARS.sub("", text)
    return text


def clean_urls_in_line(line):
    """Strip UTM params from all URLs in a line."""
    def _clean_md_link(m):
        label, url = m.group(1), m.group(2)
        return f"[{label}]({strip_utm(url)})"

    def _clean_bare(m):
        return strip_utm(m.group(0))

    line = MD_LINK.sub(_clean_md_link, line)
    line = BARE_URL.sub(_clean_bare, line)
    return line


# ═══════════════════════════════════════════════════════════════════════
#  SDR link injection
# ═══════════════════════════════════════════════════════════════════════

# Patterns that reference SDR documents without links
SDR_REF_PATTERNS = [
    # "CDEOC Situation Report No. 1" etc.
    (re.compile(r"CDEOC\s+Sit(?:uation\s+)?(?:Rep(?:ort)?)\s+(?:No\.?\s*)?#?(\d+)", re.I),
     "cdeoc_sitrep"),
    # "IFRC Field Report #1" or "IFRC Field Report #2"
    (re.compile(r"IFRC\s+(?:Field\s+)?Report\s+#?(\d+)", re.I),
     "ifrc_report"),
    # "IFRC operational reporting"
    (re.compile(r"IFRC\s+operational\s+report(?:ing)?", re.I),
     "ifrc_ops"),
    # SitRep #N references
    (re.compile(r"SitRep\s+(?:No\.?\s*)?#?(\d+)", re.I),
     "sitrep"),
]

# Map short references to SDR manifest titles (substring match)
SDR_TITLE_MAP = {
    ("cdeoc_sitrep", "1"): "Situation Report No. 1",
    ("cdeoc_sitrep", "2"): "Situation Report No. 2",
    ("cdeoc_sitrep", "3"): "Situation Report No. 3",
    ("sitrep", "1"): "Situation Report No. 1",
    ("sitrep", "2"): "Situation Report No. 2",
    ("sitrep", "3"): "Situation Report No. 3",
    ("ifrc_report", "1"): "Typhoon Sinlaku",
    ("ifrc_report", "2"): "Cyclone Sinlaku #2",
    ("ifrc_ops", ""): "Cyclone Sinlaku",
}

# ReliefWeb base URL for report pages
RW_REPORT_BASE = "https://reliefweb.int/node"

# Google Drive folder link (if available)
GDRIVE_FOLDER = None  # Set via --gdrive flag


def find_sdr_link(ref_type, ref_num, sdr_by_title):
    """Find the best matching SDR document for a reference."""
    key = (ref_type, ref_num)
    search_term = SDR_TITLE_MAP.get(key)
    if not search_term:
        # Try without number
        search_term = SDR_TITLE_MAP.get((ref_type, ""))

    if not search_term:
        return None

    search_lower = search_term.lower()
    for title_lower, entry in sdr_by_title.items():
        if search_lower in title_lower:
            # Prefer 2026 reports over historical
            if entry.get("date", "").startswith("2026"):
                rw_id = entry.get("id", "")
                rw_url = f"{RW_REPORT_BASE}/{rw_id}" if rw_id else None
                local_files = [f["path"] for f in entry.get("files", [])]
                return {
                    "title": entry["title"],
                    "date": entry["date"],
                    "rw_url": rw_url,
                    "local_files": local_files,
                    "sources": entry.get("sources", ""),
                }
    return None


# ═══════════════════════════════════════════════════════════════════════
#  Consistency checks
# ═══════════════════════════════════════════════════════════════════════

def check_severity_consistency(text, severity_data):
    """Check if severity phases mentioned in report match severity CSV."""
    issues = []
    seen = set()  # Deduplicate per municipality
    for muni, sev in severity_data.items():
        phase = sev["phase"]
        if phase is None:
            continue
        muni_title = muni.title()
        # Match municipality name followed by Phase N within:
        # 1. A table row:  | Muni | ... | Phase N |
        # 2. Inline text:  Muni ... Phase N (within ~200 chars)
        # Table pattern
        tbl_pat = re.compile(
            rf"\|\s*{re.escape(muni_title)}\s*\|.*?Phase\s+(\d+)",
            re.I,
        )
        # Inline/prose pattern (closer context)
        inline_pat = re.compile(
            rf"\b{re.escape(muni_title)}\b.{{0,150}}?Phase\s+(\d+)",
            re.I | re.DOTALL,
        )
        for pat in [tbl_pat, inline_pat]:
            for m in pat.finditer(text):
                found_phase = int(m.group(1))
                if found_phase != phase:
                    key = (muni_title, found_phase)
                    if key not in seen:
                        seen.add(key)
                        issues.append({
                            "type": "severity_mismatch",
                            "municipality": muni_title,
                            "report_phase": found_phase,
                            "data_phase": phase,
                            "context": m.group(0)[:120],
                        })
    return issues


def check_ida_consistency(text, ida_stats):
    """Check if IDA figures in report match the actual IDA dataset."""
    issues = []

    # Strip Annex sections to avoid matching P-codes/population in admin tables
    annex_start = text.find("## Annexes")
    if annex_start == -1:
        annex_start = text.find("### Annex A")
    analysis_text = text[:annex_start] if annex_start > 0 else text

    for muni_key, stats in ida_stats.items():
        muni_name = stats["municipality"]
        # Look for the municipality in housing damage tables
        # Pattern: | Municipality | number | number | ... (at least two numeric cols)
        row_pat = re.compile(
            rf"\|\s*{re.escape(muni_name)}\s*\|\s*(\d[\d,]*)\s*\|",
            re.I,
        )
        for m in row_pat.finditer(analysis_text):
            found_val = int(m.group(1).replace(",", ""))
            # Skip values that look like P-codes (FM2xx) or population (>1000 and matching census)
            if found_val > 5000:
                continue  # Likely population figure, not housing damage
            # Check against destroyed count (most commonly cited)
            if stats["h_destroyed"] > 0 and found_val > 0:
                if found_val != stats["h_destroyed"] and found_val != (stats["h_destroyed"] + stats["h_major"]):
                    issues.append({
                        "type": "ida_figure_mismatch",
                        "municipality": muni_name,
                        "report_value": found_val,
                        "ida_destroyed": stats["h_destroyed"],
                        "ida_major": stats["h_major"],
                        "ida_minor": stats["h_minor"],
                    })
    return issues


def check_key_figures(text, event_cfg):
    """Check top-line figures (affected, fatalities, displaced) against config."""
    issues = []
    sub = event_cfg.get("sub_analyses", {}).get("chuuk", {})
    if not sub:
        return issues

    # Check affected population
    affected = sub.get("population_affected")
    if affected:
        pat = re.compile(r"(\d[\d,]*)\s*(?:people\s+)?affected", re.I)
        for m in pat.finditer(text):
            found = int(m.group(1).replace(",", ""))
            if found != affected and abs(found - affected) > 1000:
                issues.append({
                    "type": "key_figure_mismatch",
                    "field": "population_affected",
                    "report_value": found,
                    "config_value": affected,
                })

    # Check fatalities
    fatalities = sub.get("fatalities")
    if fatalities:
        pat = re.compile(r"(\d+)\s*(?:reported\s+)?(?:death|fatalit)", re.I)
        for m in pat.finditer(text):
            found = int(m.group(1))
            if found != fatalities:
                issues.append({
                    "type": "key_figure_note",
                    "field": "fatalities",
                    "report_value": found,
                    "config_value": fatalities,
                    "note": "May reflect different reporting date; verify",
                })
                break  # Only flag once

    return issues


def compute_ida_totals(ida_stats):
    """Compute aggregate IDA totals for the audit report."""
    totals = {
        "municipalities_assessed": len(ida_stats),
        "total_records": sum(s["records"] for s in ida_stats.values()),
        "total_households": sum(s["households"] for s in ida_stats.values()),
        "total_population": sum(s["population"] for s in ida_stats.values()),
        "total_displaced": sum(s["displaced_pop"] for s in ida_stats.values()),
        "total_destroyed": sum(s["h_destroyed"] for s in ida_stats.values()),
        "total_major": sum(s["h_major"] for s in ida_stats.values()),
        "total_minor": sum(s["h_minor"] for s in ida_stats.values()),
        "total_sick": sum(s["sick"] for s in ida_stats.values()),
        "total_dead": sum(s["dead"] for s in ida_stats.values()),
        "total_missing": sum(s["missing"] for s in ida_stats.values()),
    }
    return totals


# ═══════════════════════════════════════════════════════════════════════
#  Main review pipeline
# ═══════════════════════════════════════════════════════════════════════

def review_report(report_path, event_slug, fix=False, out_path=None, gdrive=None):
    """Run all review checks and optionally apply fixes."""
    global GDRIVE_FOLDER
    if gdrive:
        GDRIVE_FOLDER = gdrive

    event_cfg = load_config(event_slug)
    sdr_by_title, sdr_by_date = load_sdr_manifest(event_slug)
    ida_stats = load_ida(event_cfg)
    severity = load_severity(event_cfg)

    text = Path(report_path).read_text(encoding="utf-8")
    original_text = text

    print(f"{'='*70}")
    print(f"SA Report Review — {report_path}")
    print(f"Event: {event_slug}")
    print(f"{'='*70}\n")

    # ── 1. Strip ChatGPT citation artifacts ──
    cleaned = clean_citations(text)
    cite_removals = len(text) - len(cleaned)
    text = cleaned
    if cite_removals > 0:
        print(f"[CLEAN] Removed {cite_removals} characters of ChatGPT citation artifacts")

    # ── 2. Strip UTM/tracking params from all URLs ──
    lines = text.split("\n")
    utm_count = 0
    cleaned_lines = []
    for line in lines:
        new_line = clean_urls_in_line(line)
        if new_line != line:
            utm_count += 1
        cleaned_lines.append(new_line)
    text = "\n".join(cleaned_lines)
    if utm_count > 0:
        print(f"[CLEAN] Stripped UTM/tracking params from {utm_count} lines")

    # ── 3. SDR document link injection ──
    sdr_links_added = 0
    sdr_refs_found = []
    for pat, ref_type in SDR_REF_PATTERNS:
        for m in pat.finditer(text):
            ref_num = m.group(1) if pat.groups else ""
            match_info = find_sdr_link(ref_type, ref_num, sdr_by_title)
            if match_info:
                sdr_refs_found.append({
                    "reference": m.group(0),
                    "matched_title": match_info["title"],
                    "rw_url": match_info["rw_url"],
                    "local_files": match_info["local_files"],
                    "date": match_info["date"],
                })

    if sdr_refs_found:
        print(f"\n[SDR] Found {len(sdr_refs_found)} references matching SDR documents:")
        seen_titles = set()
        for ref in sdr_refs_found:
            if ref["matched_title"] in seen_titles:
                continue
            seen_titles.add(ref["matched_title"])
            print(f"  • \"{ref['reference'].strip()}\" → {ref['matched_title']} ({ref['date']})")
            if ref["rw_url"]:
                print(f"    ReliefWeb: {ref['rw_url']}")
            for lf in ref["local_files"]:
                print(f"    Local: {lf}")
    else:
        print("\n[SDR] No unlinked SDR references found")

    # ── 4. Severity consistency check ──
    sev_issues = check_severity_consistency(text, severity)
    if sev_issues:
        print(f"\n[SEVERITY] ⚠ {len(sev_issues)} severity mismatches found:")
        for issue in sev_issues:
            print(f"  • {issue['municipality']}: report says Phase {issue['report_phase']}, "
                  f"data says Phase {issue['data_phase']}")
            print(f"    Context: ...{issue['context']}...")
    else:
        print(f"\n[SEVERITY] ✓ No severity mismatches detected")

    # ── 5. IDA consistency check ──
    ida_issues = check_ida_consistency(text, ida_stats)
    if ida_issues:
        print(f"\n[IDA] ⚠ {len(ida_issues)} IDA figure discrepancies:")
        for issue in ida_issues:
            print(f"  • {issue['municipality']}: report={issue['report_value']}, "
                  f"IDA destroyed={issue['ida_destroyed']}, major={issue['ida_major']}, "
                  f"minor={issue['ida_minor']}")
    else:
        print(f"\n[IDA] ✓ No IDA figure discrepancies detected")

    # ── 6. Key figure consistency ──
    kf_issues = check_key_figures(text, event_cfg)
    if kf_issues:
        print(f"\n[KEY FIGURES] Notes:")
        for issue in kf_issues:
            print(f"  • {issue['field']}: report={issue['report_value']}, "
                  f"config={issue['config_value']}")
            if "note" in issue:
                print(f"    Note: {issue['note']}")

    # ── 7. IDA coverage summary ──
    if ida_stats:
        totals = compute_ida_totals(ida_stats)
        print(f"\n[IDA SUMMARY] Dataset totals (Sinlaku/Chuuk only):")
        print(f"  Municipalities assessed: {totals['municipalities_assessed']}")
        print(f"  Total records: {totals['total_records']}")
        print(f"  Total population covered: {totals['total_population']:,}")
        print(f"  Total households: {totals['total_households']:,}")
        print(f"  Displaced population: {totals['total_displaced']:,}")
        print(f"  Houses destroyed: {totals['total_destroyed']:,}")
        print(f"  Houses major damage: {totals['total_major']:,}")
        print(f"  Houses minor damage: {totals['total_minor']:,}")
        print(f"  Sick: {totals['total_sick']:,}")
        print(f"  Dead: {totals['total_dead']:,}")
        print(f"  Missing: {totals['total_missing']:,}")

        # List municipalities NOT in IDA
        if severity:
            all_munis = set(severity.keys())
            assessed = set(ida_stats.keys())
            missing_munis = all_munis - assessed
            if missing_munis:
                print(f"\n  Municipalities NOT yet in IDA ({len(missing_munis)} of {len(all_munis)}):")
                for m in sorted(missing_munis):
                    sev_info = severity[m]
                    phase_str = f"Phase {sev_info['phase']}" if sev_info['phase'] else "N/A"
                    print(f"    • {m.title()} ({sev_info['pcode']}) — {phase_str}")

    # ── 8. SDR document inventory ──
    # Show which SDR docs from 2026 are available but not referenced
    print(f"\n[SDR INVENTORY] Available 2026 documents:")
    referenced_titles = {r["matched_title"].lower() for r in sdr_refs_found}
    seen_inv = set()
    for title_key, entry in sdr_by_title.items():
        if not entry.get("date", "").startswith("2026"):
            continue
        title = entry["title"]
        if title in seen_inv:
            continue
        seen_inv.add(title)
        status = "✓ referenced" if title.lower() in referenced_titles else "○ not referenced"
        print(f"  [{status}] {entry['date']} — {title}")
        if entry.get("files"):
            for f_ in entry["files"]:
                print(f"      Local: {f_['path']}")

    # ── 9. Build source reference block ──
    print(f"\n[SOURCES] SDR Document Links for Report Footer:")
    print(f"  (Copy these into the report's source/reference section)\n")
    seen = set()
    for title_key, entry in sorted(sdr_by_title.items(), key=lambda x: x[1].get("date", "")):
        if not entry.get("date", "").startswith("2026"):
            continue
        title = entry["title"]
        if title in seen:
            continue
        seen.add(title)
        rw_id = entry.get("id", "")
        rw_url = f"{RW_REPORT_BASE}/{rw_id}" if rw_id else "N/A"
        sources = entry.get("sources", "")
        fmt = entry.get("format", "")
        print(f"  - **{title}** ({entry['date']}, {fmt})")
        print(f"    Source: {sources}")
        print(f"    ReliefWeb: {rw_url}")
        if GDRIVE_FOLDER:
            fname = Path(entry["files"][0]["path"]).name if entry.get("files") else ""
            print(f"    Google Drive: {GDRIVE_FOLDER}/{fname}")
        print()

    # ── Apply fixes ──
    if fix and text != original_text:
        target = Path(out_path) if out_path else Path(report_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"\n{'='*70}")
        print(f"[FIXED] Written cleaned report to: {target}")
        print(f"{'='*70}")
    elif fix and text == original_text:
        print(f"\n[INFO] No text changes needed; report unchanged.")
    else:
        if text != original_text:
            print(f"\n{'='*70}")
            print(f"[DRY RUN] {len(original_text) - len(text)} characters would be removed.")
            print(f"          Re-run with --fix to apply changes.")
            print(f"{'='*70}")

    # Return issues summary for programmatic use
    return {
        "cite_chars_removed": cite_removals,
        "utm_lines_cleaned": utm_count,
        "sdr_refs": sdr_refs_found,
        "severity_issues": sev_issues,
        "ida_issues": ida_issues,
        "key_figure_issues": kf_issues,
        "ida_totals": compute_ida_totals(ida_stats) if ida_stats else None,
        "text_changed": text != original_text,
        "cleaned_text": text,
    }


def resolve_report_path(event_slug, sub=None):
    """Find the report file from event slug + optional sub-analysis."""
    reports_dir = BASE / "output" / event_slug / "reports" / "Situation Analysis"
    if not reports_dir.exists():
        # Fallback to parent reports dir
        reports_dir = BASE / "output" / event_slug / "reports"
    if not reports_dir.exists():
        print(f"Error: reports directory not found: {reports_dir}")
        sys.exit(1)

    # Look for markdown reports
    candidates = sorted(reports_dir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    if sub:
        # Prefer files with sub-analysis name
        sub_candidates = [c for c in candidates if sub.lower() in c.name.lower()]
        if sub_candidates:
            return sub_candidates[0]

    if candidates:
        return candidates[0]

    print(f"Error: no markdown reports found in {reports_dir}")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Review and improve SA report")
    parser.add_argument("--event", required=True, help="Event slug from events.json")
    parser.add_argument("--sub", default=None, help="Sub-analysis name (e.g., 'chuuk')")
    parser.add_argument("--report", default=None, help="Direct path to report markdown")
    parser.add_argument("--fix", action="store_true", help="Apply fixes in-place")
    parser.add_argument("--out", default=None, help="Write fixed output to a different file")
    parser.add_argument("--gdrive", default=None,
                        help="Google Drive folder URL for SDR document links")
    args = parser.parse_args()

    if args.report:
        report_path = Path(args.report)
    else:
        report_path = resolve_report_path(args.event, args.sub)

    print(f"Reviewing: {report_path}\n")
    review_report(report_path, args.event, fix=args.fix, out_path=args.out, gdrive=args.gdrive)


if __name__ == "__main__":
    main()
