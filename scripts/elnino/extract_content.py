"""Extract structured content from ReliefWeb PDFs using GPT-4o.

Reads PDF text with PyMuPDF, sends to GPT-4o for structured extraction of:
- Quantitative data (affected populations, crop losses, funding gaps, etc.)
- Qualitative findings (conditions, assessments, recommendations)
- Country-sector-indicator associations for graph indexing

Usage:
    python scripts/elnino/extract_content.py                   # Extract all PDFs
    python scripts/elnino/extract_content.py --file <path>     # Single PDF
    python scripts/elnino/extract_content.py --dry-run         # Show what would be extracted

Outputs:
    data/events/elnino/asia-pacific/reliefweb/extractions/     # Per-document JSON
    output/elnino/asia-pacific/data/fact_store.json            # Consolidated facts
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import fitz  # PyMuPDF — optional, only needed for PDF extraction
except ImportError:
    fitz = None

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import DATA_DIR, OUTPUT_DIR, ROAP_COUNTRIES

RELIEFWEB_DIR = DATA_DIR / "asia-pacific" / "reliefweb" / "general"
EXTRACTIONS_DIR = DATA_DIR / "asia-pacific" / "reliefweb" / "extractions"
FACT_STORE_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "fact_store.json"

# OpenAI configuration
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = "gpt-4o"

# Extraction prompt template
EXTRACTION_PROMPT = """You are a humanitarian data analyst extracting structured information from OCHA/UN reports about El Niño / La Niña impacts in Asia-Pacific.

Extract ALL quantitative data and key qualitative findings from the following document text. Focus on:

1. **Affected populations** — number of people affected, displaced, food insecure, etc.
2. **Sectoral impacts** — agriculture (crop loss, livestock), water, health, shelter
3. **Geographic specifics** — which countries, provinces, districts
4. **Financial data** — funding requirements, gaps, response costs
5. **Timeline data** — dates of events, forecast periods
6. **Response activities** — aid delivered, coverage, gaps

Return a JSON object with this structure:
{
  "document_title": "...",
  "document_date": "YYYY-MM-DD",
  "source_org": "...",
  "facts": [
    {
      "country": "ISO3 code or 'REGIONAL'",
      "sector": "food_security|agriculture|water|health|shelter|protection|education|livelihoods|general",
      "indicator": "short label (e.g. 'people_affected', 'crop_loss_hectares', 'funding_gap_usd')",
      "value": <number or string>,
      "unit": "people|hectares|USD|percent|...",
      "date": "YYYY-MM-DD or period",
      "context": "brief context sentence",
      "confidence": "high|medium|low"
    }
  ],
  "qualitative_findings": [
    {
      "country": "ISO3 or 'REGIONAL'",
      "sector": "...",
      "finding": "key finding or recommendation",
      "severity": "critical|high|moderate|low"
    }
  ],
  "countries_mentioned": ["ISO3", "ISO3", ...],
  "key_messages": ["...", "..."]
}

IMPORTANT:
- Use ISO3 codes for countries (AFG, BGD, KHM, CHN, IND, IDN, JPN, LAO, MYS, MDV, MNG, MMR, NPL, PAK, PHL, PRK, LKA, THA, TLS, VNM, FJI, PNG, SLB, VUT, etc.)
- Extract ALL numbers — do not summarize. Each data point should be a separate fact.
- If data is regional/multi-country, use "REGIONAL" as country code.
- For Philippines-specific reports (DSWD/DROMIC), use "PHL" as country code.
- Return valid JSON only, no markdown fences or extra text.

DOCUMENT TEXT:
__TEXT_PLACEHOLDER__"""


def extract_pdf_text(pdf_path: Path, max_pages: int = 50) -> str:
    """Extract text from PDF using PyMuPDF."""
    if fitz is None:
        raise ImportError("PyMuPDF (fitz) is required for PDF extraction. Install: pip install PyMuPDF")
    doc = fitz.open(str(pdf_path))
    try:
        pages = min(len(doc), max_pages)
        text_parts = []
        for i in range(pages):
            page = doc[i]
            text_parts.append(page.get_text("text"))
    finally:
        doc.close()
    return "\n\n".join(text_parts)


def call_openai(prompt: str, max_retries: int = 3) -> dict | None:
    """Call OpenAI GPT-4o for structured extraction."""
    import requests

    if not OPENAI_API_KEY:
        print("  ERROR: OPENAI_API_KEY not set in .env")
        return None

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": "You are a precise data extraction assistant. Return only valid JSON."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }

    for attempt in range(max_retries):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=120)
            if resp.status_code == 429:
                wait = min(2 ** (attempt + 1) * 5, 60)
                print(f"    Rate limited, waiting {wait}s...")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)
        except json.JSONDecodeError as e:
            print(f"    JSON parse error: {e}")
            return None
        except Exception as e:
            print(f"    API error (attempt {attempt + 1}): {e}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)

    return None


def extract_document(pdf_path: Path, dry_run: bool = False) -> dict | None:
    """Extract structured content from a single PDF."""
    filename = pdf_path.name
    print(f"\n  [{filename[:60]}...]" if len(filename) > 60 else f"\n  [{filename}]")

    # Extract text
    text = extract_pdf_text(pdf_path)
    if not text.strip():
        print("    SKIP: No text content")
        return None

    # Truncate to ~12000 chars for token limit (GPT-4o context is large but we want focused extraction)
    if len(text) > 12000:
        text = text[:12000] + "\n\n[TEXT TRUNCATED — extracted first ~12000 characters]"

    print(f"    Text: {len(text):,} chars")

    if dry_run:
        print("    DRY RUN — would call GPT-4o for extraction")
        return {"dry_run": True, "text_length": len(text)}

    # Call GPT-4o
    prompt = EXTRACTION_PROMPT.replace("__TEXT_PLACEHOLDER__", text)
    print("    Calling GPT-4o...")
    result = call_openai(prompt)

    if result:
        n_facts = len(result.get("facts", []))
        n_qual = len(result.get("qualitative_findings", []))
        countries = result.get("countries_mentioned", [])
        print(f"    Extracted: {n_facts} facts, {n_qual} findings, countries: {', '.join(countries)}")
        result["_source_file"] = filename
        result["_extracted_at"] = datetime.now().isoformat()
    else:
        print("    FAILED: No extraction result")

    return result


def consolidate_facts(extractions: list[dict]) -> dict:
    """Consolidate all extractions into a fact store indexed by country and sector."""
    fact_store = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "documents_processed": len(extractions),
            "total_facts": 0,
            "total_findings": 0,
        },
        "by_country": {},
        "by_sector": {},
        "all_facts": [],
        "all_findings": [],
    }

    for extraction in extractions:
        if not extraction or extraction.get("dry_run"):
            continue

        source = extraction.get("_source_file", "unknown")

        for fact in extraction.get("facts", []):
            fact["_source"] = source
            fact_store["all_facts"].append(fact)

            # Index by country
            country = fact.get("country", "UNKNOWN")
            if country not in fact_store["by_country"]:
                fact_store["by_country"][country] = {"facts": [], "findings": []}
            fact_store["by_country"][country]["facts"].append(fact)

            # Index by sector
            sector = fact.get("sector", "general")
            if sector not in fact_store["by_sector"]:
                fact_store["by_sector"][sector] = {"facts": [], "findings": []}
            fact_store["by_sector"][sector]["facts"].append(fact)

        for finding in extraction.get("qualitative_findings", []):
            finding["_source"] = source
            fact_store["all_findings"].append(finding)

            country = finding.get("country", "UNKNOWN")
            if country not in fact_store["by_country"]:
                fact_store["by_country"][country] = {"facts": [], "findings": []}
            fact_store["by_country"][country]["findings"].append(finding)

            sector = finding.get("sector", "general")
            if sector not in fact_store["by_sector"]:
                fact_store["by_sector"][sector] = {"facts": [], "findings": []}
            fact_store["by_sector"][sector]["findings"].append(finding)

    fact_store["metadata"]["total_facts"] = len(fact_store["all_facts"])
    fact_store["metadata"]["total_findings"] = len(fact_store["all_findings"])

    return fact_store


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Extract structured content from ReliefWeb PDFs")
    parser.add_argument("--file", default=None, help="Extract from a specific PDF file")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be extracted without calling API")
    parser.add_argument("--force", action="store_true", help="Re-extract even if already done")
    args = parser.parse_args()

    EXTRACTIONS_DIR.mkdir(parents=True, exist_ok=True)

    # Find PDFs to process
    if args.file:
        pdfs = [Path(args.file)]
    else:
        pdfs = sorted(RELIEFWEB_DIR.glob("*.pdf"))

    if not pdfs:
        print("No PDFs found to process.")
        return

    print(f"\n{'='*60}")
    print("CONTENT EXTRACTION — El Niño Reports")
    print(f"PDFs to process: {len(pdfs)}")
    print(f"Model: {OPENAI_MODEL}")
    print(f"{'='*60}")

    extractions = []
    skipped = 0

    for pdf_path in pdfs:
        # Check if already extracted
        extraction_file = EXTRACTIONS_DIR / f"{pdf_path.stem}.json"
        if extraction_file.exists() and not args.force:
            print(f"\n  [{pdf_path.name[:50]}...] SKIP (already extracted)")
            with open(extraction_file, "r", encoding="utf-8") as f:
                extractions.append(json.load(f))
            skipped += 1
            continue

        result = extract_document(pdf_path, dry_run=args.dry_run)
        if result and not result.get("dry_run"):
            # Save individual extraction
            with open(extraction_file, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            extractions.append(result)

        # Rate limit between documents
        if not args.dry_run:
            time.sleep(2)

    # Consolidate into fact store
    if not args.dry_run:
        fact_store = consolidate_facts(extractions)
        FACT_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(FACT_STORE_PATH, "w", encoding="utf-8") as f:
            json.dump(fact_store, f, indent=2, ensure_ascii=False)

        print(f"\n{'='*60}")
        print("EXTRACTION SUMMARY")
        print(f"{'='*60}")
        print(f"  Documents processed: {len(extractions)}")
        print(f"  Documents skipped: {skipped}")
        print(f"  Total facts: {fact_store['metadata']['total_facts']}")
        print(f"  Total findings: {fact_store['metadata']['total_findings']}")
        print(f"  Countries: {', '.join(sorted(fact_store['by_country'].keys()))}")
        print(f"  Sectors: {', '.join(sorted(fact_store['by_sector'].keys()))}")
        print(f"\n  Fact store: {FACT_STORE_PATH}")
        print(f"  Per-doc extractions: {EXTRACTIONS_DIR}")
        print(f"{'='*60}\n")
    else:
        print(f"\n  DRY RUN complete — {len(pdfs)} PDFs would be processed")


if __name__ == "__main__":
    main()
