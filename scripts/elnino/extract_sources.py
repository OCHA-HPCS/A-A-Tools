"""Extract data sources, URLs, and organization references from downloaded PDFs.

Usage:
    python scripts/elnino/extract_sources.py                        # Process all PDFs
    python scripts/elnino/extract_sources.py --region asia-pacific  # One region only
    python scripts/elnino/extract_sources.py --summary              # Print summary only

Outputs:
    data/events/elnino/{region}/reliefweb/sources.json  — structured source registry
"""

import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import fitz  # PyMuPDF

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import REGIONS, region_data_dir

# ---------------------------------------------------------------------------
# Extraction patterns
# ---------------------------------------------------------------------------

# Known data source organizations and platforms
KNOWN_ORGS = [
    "NOAA", "IRI", "WMO", "ECMWF", "CPC", "BOM", "JMA", "IMD", "PAGASA",
    "BMKG", "FAO", "WFP", "UNICEF", "WHO", "IFRC", "IPC", "FEWS NET",
    "ACAPS", "INFORM", "OCHA", "IOM", "UNDP", "UNDRR", "NASA", "Copernicus",
    "C3S", "CHIRPS", "GIEWS", "mVAM", "HDX", "GDACS", "EM-DAT", "Desinventar",
    "WorldPop", "SEDAC", "GPM", "TRMM", "ERA5", "GloFAS", "CMORPH",
    "IRI-Columbia", "CPC/IRI", "ENSO", "ONI", "SOI", "DMI",
]

# Known dataset/index names
KNOWN_DATASETS = [
    "Oceanic Niño Index", "ONI", "SOI", "Southern Oscillation Index",
    "Dipole Mode Index", "DMI", "IOD", "Indian Ocean Dipole",
    "Sea Surface Temperature", "SST", "Niño 3.4", "Nino 3.4",
    "CHIRPS", "GPM IMERG", "ERA5", "GloFAS", "CMORPH",
    "IPC", "Integrated Food Security Phase Classification",
    "INFORM Risk Index", "INFORM Severity Index",
    "Global Food Crisis Report", "GRFC",
    "Crop Monitor", "GEOGLAM", "GIEWS",
    "Humanitarian Needs Overview", "HNO",
    "Flash Appeal", "CERF",
    "C3S", "Copernicus Climate Change Service",
    "Climate Prediction Center", "CPC",
    "Global Seasonal Climate Update",
]

URL_PATTERN = re.compile(r"https?://[^\s<>\")\],;]+")
SOURCE_PATTERNS = [
    re.compile(r"(?:Source|Sources?|Data source)[:\s]+(.{10,150})", re.IGNORECASE),
    re.compile(r"(?:Based on|According to|Compiled from|Data from)[:\s]+(.{10,150})", re.IGNORECASE),
    re.compile(r"(?:Credit|Map data|Data:)[:\s]+(.{10,150})", re.IGNORECASE),
]


def extract_text_from_pdf(pdf_path):
    """Extract all text from a PDF using PyMuPDF."""
    try:
        doc = fitz.open(str(pdf_path))
        text = "".join(page.get_text() for page in doc)
        page_count = doc.page_count
        doc.close()
        return text, page_count
    except Exception as e:
        print(f"  ERROR reading {pdf_path.name}: {e}")
        return "", 0


def extract_urls(text):
    """Extract and clean URLs from text."""
    raw_urls = URL_PATTERN.findall(text)
    cleaned = []
    for url in raw_urls:
        # Strip trailing punctuation
        url = url.rstrip(".,;:)")
        if len(url) > 15 and "reliefweb.int" not in url:
            cleaned.append(url)
    return list(set(cleaned))


def extract_source_references(text):
    """Extract explicit source citations from text."""
    refs = []
    for pattern in SOURCE_PATTERNS:
        for m in pattern.finditer(text):
            ref = m.group(1).strip()
            # Clean up: stop at sentence boundaries
            ref = re.split(r"[.!?]\s", ref)[0]
            if len(ref) > 10:
                refs.append(ref[:150])
    return list(set(refs))


def extract_org_mentions(text):
    """Count mentions of known data organizations."""
    counts = Counter()
    for org in KNOWN_ORGS:
        pattern = re.compile(r"\b" + re.escape(org) + r"\b")
        matches = pattern.findall(text)
        if matches:
            counts[org] = len(matches)
    return dict(counts)


def extract_dataset_mentions(text):
    """Find mentions of known datasets/indices."""
    found = []
    for ds in KNOWN_DATASETS:
        if ds.lower() in text.lower():
            found.append(ds)
    return list(set(found))


def extract_countries_mentioned(text, region_countries):
    """Find which countries from the region are mentioned."""
    found = []
    for iso3, name in region_countries.items():
        # Match by country name (skip very short names to avoid false positives)
        if len(name) > 3 and name.lower() in text.lower():
            found.append({"iso3": iso3, "name": name})
        elif iso3.lower() in text.lower():
            found.append({"iso3": iso3, "name": name})
    return found


def process_pdf(pdf_path, region_countries):
    """Extract all source information from a single PDF."""
    text, page_count = extract_text_from_pdf(pdf_path)
    if not text:
        return None

    return {
        "file": pdf_path.name,
        "pages": page_count,
        "chars": len(text),
        "urls": extract_urls(text),
        "source_references": extract_source_references(text),
        "organizations": extract_org_mentions(text),
        "datasets": extract_dataset_mentions(text),
        "countries_mentioned": extract_countries_mentioned(text, region_countries),
    }


def build_source_registry(all_extractions):
    """Aggregate extractions into a unified source registry."""
    all_urls = Counter()
    all_orgs = Counter()
    all_datasets = Counter()
    all_refs = []
    all_countries = Counter()

    for ext in all_extractions:
        if not ext:
            continue
        for url in ext["urls"]:
            all_urls[url] += 1
        for org, count in ext["organizations"].items():
            all_orgs[org] += count
        for ds in ext["datasets"]:
            all_datasets[ds] += 1
        all_refs.extend(ext["source_references"])
        for c in ext["countries_mentioned"]:
            all_countries[c["iso3"]] += 1

    # Deduplicate source references by similarity
    unique_refs = list(set(all_refs))

    return {
        "urls": [{"url": u, "count": c} for u, c in all_urls.most_common(50)],
        "organizations": [{"name": o, "mentions": c} for o, c in all_orgs.most_common(30)],
        "datasets": [{"name": d, "doc_count": c} for d, c in all_datasets.most_common(30)],
        "source_references": sorted(unique_refs)[:100],
        "countries_coverage": [{"iso3": iso, "doc_count": c} for iso, c in all_countries.most_common(30)],
    }


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Extract sources from El Niño PDFs")
    parser.add_argument("--region", default=None, choices=list(REGIONS.keys()),
                        help="Process one region (default: all)")
    parser.add_argument("--summary", action="store_true",
                        help="Print summary to console")
    args = parser.parse_args()

    regions_to_process = [args.region] if args.region else list(REGIONS.keys())

    for region_key in regions_to_process:
        region_cfg = REGIONS[region_key]
        rw_dir = region_data_dir(region_key) / "reliefweb"

        if not rw_dir.exists():
            print(f"No data for region '{region_key}' — skipping")
            continue

        pdfs = sorted(rw_dir.rglob("*.pdf"))
        if not pdfs:
            print(f"No PDFs found in {rw_dir}")
            continue

        print(f"\n{'='*60}")
        print(f"Extracting sources: {region_cfg['label']}")
        print(f"PDFs to process: {len(pdfs)}")
        print(f"{'='*60}\n")

        region_countries = region_cfg.get("countries", {})
        extractions = []

        for i, pdf in enumerate(pdfs, 1):
            print(f"  [{i:3d}/{len(pdfs)}] {pdf.name[:70]}")
            result = process_pdf(pdf, region_countries)
            if result:
                extractions.append(result)

        # Build registry
        registry = build_source_registry(extractions)
        registry["metadata"] = {
            "region": region_key,
            "pdfs_processed": len(extractions),
            "extracted_at": datetime.utcnow().isoformat() + "Z",
        }

        # Save
        output_path = rw_dir / "sources.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(registry, f, indent=2, ensure_ascii=False)
        print(f"\n  Saved: {output_path.relative_to(BASE_DIR)}")

        # Also save per-PDF details
        details_path = rw_dir / "extraction_details.json"
        with open(details_path, "w", encoding="utf-8") as f:
            json.dump(extractions, f, indent=2, ensure_ascii=False)
        print(f"  Saved: {details_path.relative_to(BASE_DIR)}")

        # Print summary
        if args.summary or True:
            print(f"\n  --- Summary ---")
            print(f"  URLs found: {len(registry['urls'])}")
            print(f"  Organizations: {len(registry['organizations'])}")
            print(f"  Datasets/Indices: {len(registry['datasets'])}")
            print(f"  Source citations: {len(registry['source_references'])}")
            print(f"  Countries covered: {len(registry['countries_coverage'])}")

            print(f"\n  Top organizations:")
            for item in registry["organizations"][:10]:
                print(f"    {item['name']}: {item['mentions']}x")

            print(f"\n  Top datasets/indices:")
            for item in registry["datasets"][:10]:
                print(f"    {item['name']}: in {item['doc_count']} docs")

            if registry["urls"]:
                print(f"\n  Top URLs:")
                for item in registry["urls"][:10]:
                    print(f"    {item['url'][:90]}")


if __name__ == "__main__":
    main()
