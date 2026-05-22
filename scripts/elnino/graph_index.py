"""Graph-based index for navigating extracted facts.

DEPRECATED: This module is superseded by graph_rag.py which provides:
- Personalized PageRank retrieval
- Community detection
- Multi-hop traversal
- Typed relationships
- Incremental updates

This module is kept for backward compatibility. All public functions still work
but new code should use `from elnino.graph_rag import GraphRAG` instead.

Usage (legacy):
    python scripts/elnino/graph_index.py                   # Build/rebuild index
    python scripts/elnino/graph_index.py --query PHL       # Query country

Preferred (new):
    python scripts/elnino/graph_rag.py --build
    python scripts/elnino/graph_rag.py --query PHL --mode local

Outputs:
    output/elnino/asia-pacific/data/graph_index.json
"""

import warnings
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import OUTPUT_DIR, ROAP_COUNTRIES

_DEPRECATION_MSG = (
    "graph_index.py is deprecated. Use graph_rag.py instead for enhanced "
    "Graph-RAG with PPR, community detection, and multi-hop queries."
)

FACT_STORE_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "fact_store.json"
GRAPH_INDEX_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "graph_index.json"


def load_fact_store() -> dict:
    """Load the consolidated fact store."""
    if not FACT_STORE_PATH.exists():
        print(f"ERROR: Fact store not found at {FACT_STORE_PATH}")
        print("Run: python scripts/elnino/extract_content.py")
        sys.exit(1)
    with open(FACT_STORE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def build_graph(fact_store: dict) -> dict:
    """Build a graph index from the fact store.

    DEPRECATED: Use graph_rag.GraphRAG().build() instead.
    
    Graph structure:
    - nodes: documents, countries, sectors, indicators
    - edges: document→country, country→sector, sector→indicator, indicator→fact
    """
    warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)
    nodes = {}  # id → {type, label, metadata}
    edges = []  # [{source, target, relation, weight}]
    adjacency = defaultdict(list)  # node_id → [connected_node_ids]

    # Track unique entities
    documents = set()
    countries = set()
    sectors = set()
    indicators = set()

    # Process facts
    for fact in fact_store.get("all_facts", []):
        source_doc = fact.get("_source", "unknown")
        country = fact.get("country", "UNKNOWN")
        sector = fact.get("sector", "general")
        indicator = fact.get("indicator", "unknown")

        # Create nodes
        doc_id = f"doc:{source_doc}"
        country_id = f"country:{country}"
        sector_id = f"sector:{sector}"
        indicator_id = f"indicator:{indicator}"

        if doc_id not in nodes:
            nodes[doc_id] = {"type": "document", "label": source_doc}
        if country_id not in nodes:
            country_name = ROAP_COUNTRIES.get(country, country)
            nodes[country_id] = {"type": "country", "label": country_name, "iso3": country}
        if sector_id not in nodes:
            nodes[sector_id] = {"type": "sector", "label": sector}
        if indicator_id not in nodes:
            nodes[indicator_id] = {"type": "indicator", "label": indicator}

        # Create edges (weighted by occurrence)
        edges.append({"source": doc_id, "target": country_id, "relation": "mentions"})
        edges.append({"source": country_id, "target": sector_id, "relation": "has_sector"})
        edges.append({"source": sector_id, "target": indicator_id, "relation": "has_indicator"})

        # Build adjacency
        adjacency[doc_id].append(country_id)
        adjacency[country_id].append(sector_id)
        adjacency[sector_id].append(indicator_id)

        documents.add(doc_id)
        countries.add(country_id)
        sectors.add(sector_id)
        indicators.add(indicator_id)

    # Process qualitative findings
    for finding in fact_store.get("all_findings", []):
        source_doc = finding.get("_source", "unknown")
        country = finding.get("country", "UNKNOWN")
        sector = finding.get("sector", "general")

        doc_id = f"doc:{source_doc}"
        country_id = f"country:{country}"
        sector_id = f"sector:{sector}"

        if doc_id not in nodes:
            nodes[doc_id] = {"type": "document", "label": source_doc}
        if country_id not in nodes:
            country_name = ROAP_COUNTRIES.get(country, country)
            nodes[country_id] = {"type": "country", "label": country_name, "iso3": country}
        if sector_id not in nodes:
            nodes[sector_id] = {"type": "sector", "label": sector}

        adjacency[doc_id].append(country_id)
        adjacency[country_id].append(sector_id)
        documents.add(doc_id)
        countries.add(country_id)
        sectors.add(sector_id)

    # Deduplicate adjacency
    adjacency = {k: list(set(v)) for k, v in adjacency.items()}

    # Compute edge weights (frequency)
    edge_weights = defaultdict(int)
    for edge in edges:
        key = (edge["source"], edge["target"], edge["relation"])
        edge_weights[key] += 1

    unique_edges = [
        {"source": k[0], "target": k[1], "relation": k[2], "weight": v}
        for k, v in edge_weights.items()
    ]

    return {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "nodes_count": len(nodes),
            "edges_count": len(unique_edges),
            "documents": len(documents),
            "countries": len(countries),
            "sectors": len(sectors),
            "indicators": len(indicators),
        },
        "nodes": nodes,
        "edges": unique_edges,
        "adjacency": adjacency,
    }


def query_graph(graph: dict, query: str, fact_store: dict) -> dict:
    """Query the graph for a specific entity (country, sector, or indicator).
    
    DEPRECATED: Use graph_rag.GraphRAG.query_local() instead.
    """
    warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)
    nodes = graph["nodes"]
    adjacency = graph["adjacency"]

    # Determine query type
    query_upper = query.upper()
    query_lower = query.lower()

    results = {
        "query": query,
        "type": None,
        "connected_nodes": [],
        "facts": [],
        "findings": [],
    }

    # Try country
    country_id = f"country:{query_upper}"
    if country_id in nodes:
        results["type"] = "country"
        results["node"] = nodes[country_id]
        connected = adjacency.get(country_id, [])
        results["connected_nodes"] = [
            {"id": n, **nodes.get(n, {})} for n in connected
        ]
        # Get facts for this country
        results["facts"] = [
            f for f in fact_store.get("all_facts", [])
            if f.get("country") == query_upper
        ]
        results["findings"] = [
            f for f in fact_store.get("all_findings", [])
            if f.get("country") == query_upper
        ]
        return results

    # Try sector
    sector_id = f"sector:{query_lower}"
    if sector_id in nodes:
        results["type"] = "sector"
        results["node"] = nodes[sector_id]
        connected = adjacency.get(sector_id, [])
        results["connected_nodes"] = [
            {"id": n, **nodes.get(n, {})} for n in connected
        ]
        results["facts"] = [
            f for f in fact_store.get("all_facts", [])
            if f.get("sector") == query_lower
        ]
        results["findings"] = [
            f for f in fact_store.get("all_findings", [])
            if f.get("sector") == query_lower
        ]
        return results

    # Try indicator (partial match)
    matching_indicators = [
        k for k in nodes if k.startswith("indicator:") and query_lower in k.lower()
    ]
    if matching_indicators:
        results["type"] = "indicator"
        results["connected_nodes"] = [
            {"id": n, **nodes.get(n, {})} for n in matching_indicators
        ]
        results["facts"] = [
            f for f in fact_store.get("all_facts", [])
            if query_lower in f.get("indicator", "").lower()
        ]
        return results

    results["type"] = "not_found"
    return results


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Build/query graph index for extracted facts")
    parser.add_argument("--query", default=None, help="Query the graph (country ISO3, sector, or indicator)")
    args = parser.parse_args()

    fact_store = load_fact_store()
    graph = build_graph(fact_store)

    # Save graph
    GRAPH_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(GRAPH_INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(graph, f, indent=2, ensure_ascii=False)

    meta = graph["metadata"]
    print(f"\n{'='*60}")
    print("GRAPH INDEX — El Niño Fact Navigation")
    print(f"{'='*60}")
    print(f"  Nodes: {meta['nodes_count']} (docs: {meta['documents']}, "
          f"countries: {meta['countries']}, sectors: {meta['sectors']}, "
          f"indicators: {meta['indicators']})")
    print(f"  Edges: {meta['edges_count']}")
    print(f"  Output: {GRAPH_INDEX_PATH}")

    if args.query:
        print(f"\n  Query: '{args.query}'")
        results = query_graph(graph, args.query, fact_store)
        print(f"  Type: {results['type']}")
        print(f"  Facts: {len(results['facts'])}")
        print(f"  Findings: {len(results['findings'])}")

        if results["facts"]:
            print(f"\n  Top facts:")
            for fact in results["facts"][:10]:
                print(f"    [{fact.get('country')}] {fact.get('indicator')}: "
                      f"{fact.get('value')} {fact.get('unit', '')} — {fact.get('context', '')[:60]}")

        if results["findings"]:
            print(f"\n  Key findings:")
            for f in results["findings"][:5]:
                print(f"    [{f.get('country')}] [{f.get('severity')}] {f.get('finding', '')[:80]}")

    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
