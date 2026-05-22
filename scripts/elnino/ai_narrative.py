"""AI-powered narrative generation for El Niño analysis reports.

Generates contextual narratives using LLM with evidence from:
- Graph-RAG fact retrieval (local + community context)
- ReliefWeb report summaries (cited sources)
- INFORM Risk data (quantitative evidence)
- Climate change projections

Supports Azure OpenAI and OpenAI API (via openai SDK).

Usage:
    from elnino.ai_narrative import NarrativeAgent
    
    agent = NarrativeAgent()
    narrative = agent.generate_country_narrative("PHL")
    executive_summary = agent.generate_executive_summary(scored_countries)

Configuration (via .env):
    OPENAI_API_KEY or AZURE_OPENAI_API_KEY
    AZURE_OPENAI_ENDPOINT (if using Azure)
    AZURE_OPENAI_DEPLOYMENT (if using Azure)
    NARRATIVE_MODEL (default: gpt-4o)

Outputs:
    output/elnino/asia-pacific/data/narratives.json
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=True)
sys.path.insert(0, str(BASE_DIR / "scripts"))

from elnino.core import DATA_DIR, OUTPUT_DIR, ROAP_COUNTRIES, PACIFIC_COUNTRIES

OUTPUT_DATA_DIR = OUTPUT_DIR / "asia-pacific" / "data"
SCORES_PATH = OUTPUT_DATA_DIR / "country_scores.json"
FACT_STORE_PATH = OUTPUT_DATA_DIR / "fact_store.json"

# ReliefWeb config
RELIEFWEB_API_BASE = os.getenv("RELIEFWEB_API_BASE_URL", "https://api.reliefweb.int/v2")
RELIEFWEB_APPNAME = os.getenv("RELIEFWEB_API_APPNAME", "")


def _get_llm_client():
    """Initialize LLM client (Azure OpenAI or OpenAI)."""
    try:
        import openai
    except ImportError:
        raise ImportError(
            "openai package required for AI narratives. Install with: pip install openai"
        )

    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    azure_key = os.getenv("AZURE_OPENAI_API_KEY")

    if azure_endpoint and azure_key:
        return openai.AzureOpenAI(
            api_key=azure_key,
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview"),
            azure_endpoint=azure_endpoint,
        )
    
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        return openai.OpenAI(api_key=api_key)

    raise EnvironmentError(
        "No LLM API key found. Set OPENAI_API_KEY or AZURE_OPENAI_API_KEY + AZURE_OPENAI_ENDPOINT in .env"
    )


def _get_model() -> str:
    """Get the model/deployment name."""
    return os.getenv("AZURE_OPENAI_DEPLOYMENT") or os.getenv("NARRATIVE_MODEL", "gpt-4o")


def fetch_reliefweb_context(iso3: str, keywords: list[str] = None, limit: int = 5) -> list[dict]:
    """Fetch recent ReliefWeb report summaries for a country.
    
    Returns list of {title, date, url, body_summary} for citation.
    """
    import urllib.request
    import urllib.parse

    if not keywords:
        keywords = ["El Nino", "ENSO", "drought", "flood", "climate"]

    # Build filter: country + keyword + recent date
    keyword_conditions = [{"field": "title", "value": kw} for kw in keywords]
    payload = {
        "appname": RELIEFWEB_APPNAME,
        "filter": {
            "operator": "AND",
            "conditions": [
                {"field": "country.iso3", "value": iso3},
                {"operator": "OR", "conditions": keyword_conditions},
                {
                    "field": "date.original",
                    "value": {"from": "2024-01-01T00:00:00+00:00"},
                },
            ],
        },
        "fields": {
            "include": ["title", "date.original", "url_alias", "body"],
        },
        "sort": ["date.original:desc"],
        "limit": limit,
    }

    url = f"{RELIEFWEB_API_BASE}/reports?appname={urllib.parse.quote(RELIEFWEB_APPNAME)}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
    except Exception:
        return []

    results = []
    for item in data.get("data", []):
        fields = item.get("fields", {})
        body_text = fields.get("body", "")
        # Truncate body to first 500 chars for context
        summary = body_text[:500].strip() if body_text else ""
        results.append({
            "title": fields.get("title", ""),
            "date": fields.get("date", {}).get("original", ""),
            "url": f"https://reliefweb.int{fields.get('url_alias', '')}",
            "body_summary": summary,
        })

    return results


def load_country_context(iso3: str) -> dict:
    """Load all available context for a country."""
    context = {"iso3": iso3}

    # Country scores
    if SCORES_PATH.exists():
        with open(SCORES_PATH, "r", encoding="utf-8") as f:
            scores = json.load(f)
        country_score = scores.get("scores", {}).get(iso3, {})
        context["score"] = country_score

    # Fact store entries
    if FACT_STORE_PATH.exists():
        with open(FACT_STORE_PATH, "r", encoding="utf-8") as f:
            fact_store = json.load(f)
        # Filter facts for this country
        facts = [
            f for f in fact_store.get("facts", [])
            if iso3 in f.get("countries", []) or iso3 == f.get("country", "")
        ]
        context["facts"] = facts[:20]  # Limit to top 20 most relevant

    # INFORM disaster exposure
    disaster_path = DATA_DIR / "asia-pacific" / "inform_disasters.json"
    if disaster_path.exists():
        with open(disaster_path, "r", encoding="utf-8") as f:
            disasters = json.load(f)
        context["disasters"] = disasters.get("scores", {}).get(iso3, {})

    # Climate projections
    cc_path = DATA_DIR / "asia-pacific" / "inform_climate_change.json"
    if cc_path.exists():
        with open(cc_path, "r", encoding="utf-8") as f:
            cc = json.load(f)
        context["climate_projection"] = cc.get("projections", {}).get(iso3, {})

    return context


class NarrativeAgent:
    """AI agent that generates contextual humanitarian analysis narratives."""

    SYSTEM_PROMPT = """You are an OCHA humanitarian analyst writing professional analysis for the 
Regional Office for Asia and the Pacific (ROAP). Your task is to generate evidence-based 
narrative paragraphs about El Niño impacts on specific countries.

Guidelines:
- Write in formal humanitarian analysis style (similar to OCHA situation reports)
- Always cite sources: use [ReliefWeb, date] or [INFORM Risk 2026] format
- Include quantitative data where available (affected population, risk scores)
- Highlight key vulnerabilities and anticipated impacts
- Be concise but comprehensive (2-4 paragraphs per country section)
- Note both current risks and forward-looking projections (2050 climate change)
- Flag priority sectors (food security, water, health, agriculture)
- Avoid speculation — stick to evidence from provided context
"""

    def __init__(self):
        self.client = None  # Lazy initialization
        self.model = _get_model()

    def _ensure_client(self):
        if self.client is None:
            self.client = _get_llm_client()

    def generate_country_narrative(
        self, iso3: str, include_reliefweb: bool = True
    ) -> dict:
        """Generate AI narrative for a single country.
        
        Returns: {iso3, narrative, sources, generated_at}
        """
        self._ensure_client()

        # Gather context
        context = load_country_context(iso3)
        
        # Fetch ReliefWeb reports for citation
        rw_reports = []
        if include_reliefweb:
            rw_reports = fetch_reliefweb_context(iso3)
            context["reliefweb_reports"] = rw_reports

        # Build the prompt
        country_name = ROAP_COUNTRIES.get(iso3) or PACIFIC_COUNTRIES.get(iso3, iso3)
        user_prompt = self._build_country_prompt(iso3, country_name, context)

        # Call LLM
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=1500,
        )

        narrative_text = response.choices[0].message.content

        return {
            "iso3": iso3,
            "country": country_name,
            "narrative": narrative_text,
            "sources": [
                {"type": "reliefweb", "title": r["title"], "url": r["url"], "date": r["date"]}
                for r in rw_reports
            ],
            "generated_at": datetime.now().isoformat(),
            "model": self.model,
        }

    def generate_executive_summary(self, scored_countries: dict) -> dict:
        """Generate executive summary for the full regional analysis.
        
        Args:
            scored_countries: Output from score_countries.run_scoring()
        """
        self._ensure_client()

        ranked = scored_countries.get("ranked", [])
        metadata = scored_countries.get("metadata", {})

        # Summarize top priorities
        very_high = [c for c in ranked if c["priority"] == "very_high"]
        high = [c for c in ranked if c["priority"] == "high"]

        summary_data = {
            "total_countries": len(ranked),
            "very_high_priority": [{"name": c["name"], "score": c["composite_score"]} for c in very_high],
            "high_priority": [{"name": c["name"], "score": c["composite_score"]} for c in high[:5]],
            "methodology": metadata.get("methodology", {}),
        }

        user_prompt = f"""Generate an executive summary (3-4 paragraphs) for the OCHA ROAP 
El Niño Vulnerability Analysis covering {len(ranked)} countries in Asia-Pacific.

Key findings:
- {len(very_high)} countries at VERY HIGH priority: {', '.join(c['name'] for c in very_high)}
- {len(high)} countries at HIGH priority
- Top vulnerability drivers: natural hazard exposure, agricultural dependence

Data summary:
{json.dumps(summary_data, indent=2)}

Write a professional executive summary suitable for senior humanitarian decision-makers.
Include key numbers and highlight the most urgent priorities.
"""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )

        return {
            "executive_summary": response.choices[0].message.content,
            "generated_at": datetime.now().isoformat(),
            "model": self.model,
            "countries_analyzed": len(ranked),
        }

    def _build_country_prompt(self, iso3: str, country_name: str, context: dict) -> str:
        """Build detailed prompt for country narrative generation."""
        parts = [f"Generate an El Niño impact analysis narrative for **{country_name}** ({iso3})."]
        parts.append("")

        # Score data
        score = context.get("score", {})
        if score:
            parts.append("## Vulnerability Score Data")
            parts.append(f"- Composite score: {score.get('composite_score', 'N/A')}/10")
            parts.append(f"- Priority: {score.get('priority', 'N/A')}")
            components = score.get("components", {})
            if components:
                parts.append(f"- INFORM Risk: {components.get('inform_risk', 'N/A')}")
                parts.append(f"- El Nino Exposure: {components.get('elnino_exposure', 'N/A')}")
                parts.append(f"- Agricultural Dependence: {components.get('agricultural_dependence', 'N/A')}")
                parts.append(f"- Historical Impact: {components.get('historical_impact', 'N/A')}")
            
            # Climate projection
            cc = score.get("climate_projection_2050")
            if cc:
                parts.append(f"- 2050 projection: risk {cc['direction']} (delta: {cc['delta_risk']:+.1f})")
            
            # Disaster exposure
            dis = score.get("disaster_exposure")
            if dis:
                parts.append("- Disaster exposure:")
                for k, v in dis.items():
                    if v and v > 0:
                        parts.append(f"  - {k}: {v}")
            parts.append("")

        # Extracted facts
        facts = context.get("facts", [])
        if facts:
            parts.append("## Extracted Evidence (from reports)")
            for fact in facts[:10]:
                parts.append(f"- [{fact.get('sector', 'general')}] {fact.get('text', '')}")
                if fact.get("source"):
                    parts.append(f"  Source: {fact['source']}")
            parts.append("")

        # ReliefWeb reports
        rw = context.get("reliefweb_reports", [])
        if rw:
            parts.append("## Recent ReliefWeb Reports")
            for report in rw:
                parts.append(f"- **{report['title']}** ({report['date'][:10]})")
                if report.get("body_summary"):
                    parts.append(f"  Summary: {report['body_summary'][:200]}...")
                parts.append(f"  URL: {report['url']}")
            parts.append("")

        parts.append("## Instructions")
        parts.append("Write 2-4 paragraphs analyzing El Niño vulnerability for this country.")
        parts.append("Cite sources using [Source, date] format. Include quantitative data.")
        parts.append("Highlight priority sectors and anticipated impacts.")

        return "\n".join(parts)


def main():
    """CLI: Generate narratives for priority countries."""
    import argparse

    parser = argparse.ArgumentParser(description="Generate AI narratives for El Niño analysis")
    parser.add_argument("--iso3", default=None, help="Comma-separated ISO3 codes (default: very_high + top high)")
    parser.add_argument("--top", type=int, default=5, help="Number of priority countries to process")
    parser.add_argument("--no-reliefweb", action="store_true", help="Skip ReliefWeb API calls")
    parser.add_argument("--dry-run", action="store_true", help="Show prompts without calling LLM")
    args = parser.parse_args()

    # Load scores to determine priority countries
    if not SCORES_PATH.exists():
        print("ERROR: Run score_countries.py first to generate scores.")
        sys.exit(1)

    with open(SCORES_PATH, "r", encoding="utf-8") as f:
        scores_data = json.load(f)

    if args.iso3:
        target_countries = [c.strip().upper() for c in args.iso3.split(",")]
    else:
        ranked = scores_data["ranked"]
        target_countries = [c["iso3"] for c in ranked[:args.top]]

    print(f"\nAI Narrative Generation — {len(target_countries)} countries")
    print("=" * 60)

    if args.dry_run:
        # Show what would be generated
        for iso3 in target_countries:
            context = load_country_context(iso3)
            country_name = ROAP_COUNTRIES.get(iso3) or PACIFIC_COUNTRIES.get(iso3, iso3)
            print(f"\n--- {country_name} ({iso3}) ---")
            print(f"  Score: {context.get('score', {}).get('composite_score', 'N/A')}")
            print(f"  Facts available: {len(context.get('facts', []))}")
            print(f"  Disaster data: {'yes' if context.get('disasters') else 'no'}")
            print(f"  CC projection: {'yes' if context.get('climate_projection') else 'no'}")
        print(f"\n  Would generate narratives using model: {_get_model()}")
        return

    agent = NarrativeAgent()
    narratives = {}

    for iso3 in target_countries:
        country_name = ROAP_COUNTRIES.get(iso3) or PACIFIC_COUNTRIES.get(iso3, iso3)
        print(f"\n  Generating: {country_name} ({iso3})...")
        try:
            result = agent.generate_country_narrative(iso3, include_reliefweb=not args.no_reliefweb)
            narratives[iso3] = result
            print(f"    -> {len(result['narrative'])} chars, {len(result['sources'])} sources cited")
        except Exception as e:
            print(f"    ERROR: {e}")
            narratives[iso3] = {"iso3": iso3, "error": str(e)}

    # Generate executive summary
    print(f"\n  Generating executive summary...")
    try:
        exec_summary = agent.generate_executive_summary(scores_data)
        narratives["_executive_summary"] = exec_summary
        print(f"    -> {len(exec_summary['executive_summary'])} chars")
    except Exception as e:
        print(f"    ERROR: {e}")

    # Save output
    OUTPUT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DATA_DIR / "narratives.json"
    output = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "model": _get_model(),
            "countries": len([k for k in narratives if not k.startswith("_")]),
            "note": "AI-generated narratives with evidence citations. Review before publication.",
        },
        "narratives": narratives,
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\n  Saved: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
