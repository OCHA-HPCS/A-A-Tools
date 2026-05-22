"""Query facts from the graph-indexed store.

Provides a simple API for the report generator to retrieve facts by:
- Country (ISO3)
- Sector
- Indicator pattern
- Combined queries (country + sector)
- Graph-RAG enhanced queries (PPR-ranked, community-aware, multi-hop)

The module supports two retrieval backends:
1. Direct dictionary lookup (original, fast, always available)
2. Graph-RAG powered (PPR, community detection, multi-hop traversal)

Usage:
    python scripts/elnino/query_facts.py PHL                    # All facts for Philippines
    python scripts/elnino/query_facts.py PHL agriculture        # PHL agriculture facts
    python scripts/elnino/query_facts.py --sector food_security # All food security facts
    python scripts/elnino/query_facts.py --indicator funding    # All funding-related facts
    python scripts/elnino/query_facts.py --graph PHL            # Graph-RAG local query
    python scripts/elnino/query_facts.py --graph PHL --mode global  # Community-level
    python scripts/elnino/query_facts.py --graph PHL --hop food_security  # Multi-hop
"""

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import OUTPUT_DIR

FACT_STORE_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "fact_store.json"

_fact_store_cache = None


def _safe_float(value) -> float:
    """Safely convert a value to float for sorting. Returns 0 on failure."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        # Strip common prefixes/suffixes and try conversion
        cleaned = value.replace(",", "").replace("$", "").replace("~", "").strip()
        try:
            return float(cleaned)
        except (ValueError, TypeError):
            return 0.0
    return 0.0


def _load_store() -> dict:
    """Load and cache the fact store."""
    global _fact_store_cache
    if _fact_store_cache is None:
        if not FACT_STORE_PATH.exists():
            return {"all_facts": [], "all_findings": [], "by_country": {}, "by_sector": {}}
        with open(FACT_STORE_PATH, "r", encoding="utf-8") as f:
            _fact_store_cache = json.load(f)
    return _fact_store_cache


def get_country_facts(iso3: str) -> list[dict]:
    """Get all facts for a specific country."""
    store = _load_store()
    return store.get("by_country", {}).get(iso3.upper(), {}).get("facts", [])


def get_country_findings(iso3: str) -> list[dict]:
    """Get qualitative findings for a specific country."""
    store = _load_store()
    return store.get("by_country", {}).get(iso3.upper(), {}).get("findings", [])


def get_sector_facts(sector: str) -> list[dict]:
    """Get all facts for a specific sector."""
    store = _load_store()
    return store.get("by_sector", {}).get(sector.lower(), {}).get("facts", [])


def get_country_sector_facts(iso3: str, sector: str) -> list[dict]:
    """Get facts for a specific country and sector combination."""
    store = _load_store()
    country_facts = store.get("by_country", {}).get(iso3.upper(), {}).get("facts", [])
    return [f for f in country_facts if f.get("sector") == sector.lower()]


def get_indicator_facts(indicator_pattern: str) -> list[dict]:
    """Get facts matching an indicator pattern (substring match)."""
    store = _load_store()
    pattern = indicator_pattern.lower()
    return [
        f for f in store.get("all_facts", [])
        if pattern in f.get("indicator", "").lower()
    ]


def get_all_countries() -> list[str]:
    """Get list of all countries with data."""
    store = _load_store()
    return sorted(store.get("by_country", {}).keys())


def get_all_sectors() -> list[str]:
    """Get list of all sectors with data."""
    store = _load_store()
    return sorted(store.get("by_sector", {}).keys())


def get_country_summary(iso3: str) -> dict:
    """Get a summary of available data for a country."""
    facts = get_country_facts(iso3)
    findings = get_country_findings(iso3)

    sectors = set(f.get("sector") for f in facts)
    indicators = set(f.get("indicator") for f in facts)
    sources = set(f.get("_source") for f in facts)

    return {
        "iso3": iso3,
        "total_facts": len(facts),
        "total_findings": len(findings),
        "sectors": sorted(sectors),
        "indicators": sorted(indicators),
        "sources": sorted(sources),
        "top_facts": facts[:5],
        "critical_findings": [f for f in findings if f.get("severity") == "critical"],
    }


def get_regional_summary() -> dict:
    """Get summary across all countries."""
    store = _load_store()
    meta = store.get("metadata", {})

    countries_with_data = sorted(store.get("by_country", {}).keys())
    sectors = sorted(store.get("by_sector", {}).keys())

    # Find highest-value facts across all countries
    all_facts = store.get("all_facts", [])
    people_affected = [
        f for f in all_facts
        if "affected" in f.get("indicator", "").lower() and f.get("unit") == "people"
    ]

    return {
        "total_facts": meta.get("total_facts", 0),
        "total_findings": meta.get("total_findings", 0),
        "countries": countries_with_data,
        "sectors": sectors,
        "people_affected_facts": sorted(
            people_affected,
            key=lambda x: _safe_float(x.get("value", 0)),
            reverse=True,
        )[:10],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Graph-RAG Powered Retrieval (Enhanced)
# ─────────────────────────────────────────────────────────────────────────────

_graph_rag_cache = None


def _load_graph_rag():
    """Load or build the enhanced Graph-RAG component."""
    global _graph_rag_cache
    if _graph_rag_cache is not None:
        return _graph_rag_cache

    from elnino.graph_rag import GraphRAG, GRAPH_RAG_PATH

    if GRAPH_RAG_PATH.exists():
        _graph_rag_cache = GraphRAG.load()
    else:
        # Build on first use
        _graph_rag_cache = GraphRAG()
        _graph_rag_cache.build()
        _graph_rag_cache.save()

    return _graph_rag_cache


def query_graph_local(entity: str, top_k: int = 15) -> dict:
    """Query the graph using Personalized PageRank from entity.
    
    Returns facts ranked by graph proximity to the query entity,
    incorporating community context and related entities.
    """
    rag = _load_graph_rag()
    return rag.query_local(entity, top_k=top_k)


def query_graph_global(topic: str, top_k: int = 5) -> dict:
    """Query at the community level for high-level summaries.
    
    Returns community-level information spanning multiple entities,
    useful for executive summaries and cross-cutting themes.
    """
    rag = _load_graph_rag()
    return rag.query_global(topic, top_k=top_k)


def query_graph_multihop(start: str, target: str, hops: int = 2) -> dict:
    """Multi-hop traversal between two entities.
    
    Discovers facts along paths connecting two concepts,
    enabling cross-entity reasoning (e.g., PHL → food_security).
    """
    rag = _load_graph_rag()
    return rag.query_multihop(start, target, hops=hops)


def query_graph_hybrid(query_text: str, top_k: int = 15) -> dict:
    """Hybrid query combining local entity retrieval with global community context.
    
    Best default choice — combines both retrieval modes for comprehensive results.
    """
    rag = _load_graph_rag()
    return rag.query(query_text, mode="hybrid", top_k=top_k)


def get_entity_importance(entity: str) -> dict:
    """Get PageRank importance and community context for an entity."""
    rag = _load_graph_rag()
    return rag.get_entity_context(entity)


def get_graph_stats() -> dict:
    """Get statistics about the Graph-RAG index."""
    rag = _load_graph_rag()
    return rag.get_stats()


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Query facts from the El Niño fact store")
    parser.add_argument("country", nargs="?", help="Country ISO3 code")
    parser.add_argument("sector", nargs="?", help="Sector name")
    parser.add_argument("--indicator", default=None, help="Indicator pattern")
    parser.add_argument("--summary", action="store_true", help="Show regional summary")
    parser.add_argument("--graph", action="store_true", help="Use Graph-RAG enhanced retrieval")
    parser.add_argument("--mode", default="local", choices=["local", "global", "hybrid"],
                       help="Graph-RAG query mode")
    parser.add_argument("--hop", default=None, help="Multi-hop target entity")
    parser.add_argument("--stats", action="store_true", help="Show graph statistics")
    args = parser.parse_args()

    if args.stats:
        stats = get_graph_stats()
        print(json.dumps(stats, indent=2, default=str))
        return

    if args.graph and args.country:
        entity = args.country.upper()
        if args.hop:
            result = query_graph_multihop(entity, args.hop)
            print(f"\n{'='*60}")
            print(f"  Multi-hop: {entity} → {args.hop}")
            print(f"  Paths found: {result['paths_found']}")
            print(f"{'='*60}")
            for p in result.get("paths", []):
                print(f"    Path: {' → '.join(p['nodes'])} (weight: {p['weight']:.2f})")
            print(f"\n  Relevant facts: {len(result.get('facts', []))}")
            for f in result.get("facts", [])[:5]:
                print(f"    [{f.get('country')}] {f.get('indicator')}: "
                      f"{f.get('value')} {f.get('unit', '')} — {(f.get('context') or '')[:50]}")
        elif args.mode == "global":
            result = query_graph_global(entity, top_k=5)
            print(f"\n{'='*60}")
            print(f"  Global query: '{entity}'")
            print(f"  Communities: {len(result.get('communities', []))}")
            print(f"{'='*60}")
            for c in result.get("communities", []):
                print(f"    [{c['type']}] {c['summary']}")
            print(f"\n  Facts: {len(result.get('facts', []))}")
        elif args.mode == "hybrid":
            query_text = entity
            if args.sector:
                query_text += f" {args.sector}"
            result = query_graph_hybrid(query_text, top_k=15)
            print(f"\n{'='*60}")
            print(f"  Hybrid query: '{query_text}'")
            print(f"  Total facts: {result.get('total_facts', 0)}")
            print(f"{'='*60}")
            for f in result.get("facts", [])[:10]:
                print(f"    [{f.get('country')}] {f.get('indicator')}: "
                      f"{f.get('value')} {f.get('unit', '')} — {(f.get('context') or '')[:50]}")
        else:
            result = query_graph_local(entity, top_k=15)
            print(f"\n{'='*60}")
            print(f"  Local query: '{entity}' (type: {result.get('type')})")
            print(f"  Facts: {len(result.get('facts', []))}")
            print(f"  Findings: {len(result.get('findings', []))}")
            print(f"{'='*60}")
            if result.get("community_context"):
                print(f"  Community: {result['community_context'].get('summary', '')}")
            for f in result.get("facts", [])[:10]:
                print(f"    [{f.get('country')}] {f.get('indicator')}: "
                      f"{f.get('value')} {f.get('unit', '')} — {(f.get('context') or '')[:50]}")
        return

    if args.summary:
        summary = get_regional_summary()
        print(f"\n{'='*60}")
        print("REGIONAL FACT STORE SUMMARY")
        print(f"{'='*60}")
        print(f"  Total facts: {summary['total_facts']}")
        print(f"  Total findings: {summary['total_findings']}")
        print(f"  Countries: {', '.join(summary['countries'])}")
        print(f"  Sectors: {', '.join(summary['sectors'])}")
        if summary["people_affected_facts"]:
            print(f"\n  Top 'people affected' data points:")
            for f in summary["people_affected_facts"][:5]:
                print(f"    [{f.get('country')}] {f.get('value'):,} — {f.get('context', '')[:60]}")
        print(f"{'='*60}\n")
        return

    if args.indicator:
        facts = get_indicator_facts(args.indicator)
        print(f"\n  Indicator '{args.indicator}': {len(facts)} facts")
        for f in facts[:15]:
            print(f"    [{f.get('country')}] {f.get('indicator')}: {f.get('value')} {f.get('unit', '')} — {f.get('context', '')[:50]}")
        return

    if args.country:
        iso3 = args.country.upper()
        if args.sector:
            facts = get_country_sector_facts(iso3, args.sector)
            print(f"\n  {iso3} / {args.sector}: {len(facts)} facts")
            for f in facts[:15]:
                print(f"    {f.get('indicator')}: {f.get('value')} {f.get('unit', '')} — {f.get('context', '')[:50]}")
        else:
            summary = get_country_summary(iso3)
            print(f"\n{'='*60}")
            print(f"  Country: {iso3}")
            print(f"  Facts: {summary['total_facts']}, Findings: {summary['total_findings']}")
            print(f"  Sectors: {', '.join(summary['sectors'])}")
            print(f"  Indicators: {', '.join(summary['indicators'][:10])}")
            if summary['critical_findings']:
                print(f"\n  Critical findings:")
                for f in summary['critical_findings']:
                    print(f"    [{f.get('severity')}] {f.get('finding', '')[:70]}")
            if summary['top_facts']:
                print(f"\n  Sample facts:")
                for f in summary['top_facts']:
                    print(f"    {f.get('indicator')}: {f.get('value')} {f.get('unit', '')} — {f.get('context', '')[:50]}")
            print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
