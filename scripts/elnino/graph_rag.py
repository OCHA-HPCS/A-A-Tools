"""Enhanced Graph-RAG component for the El Niño pipeline.

Upgrades from the lightweight graph_index.py based on research of 12 leading
Graph-RAG repositories (Microsoft GraphRAG, LightRAG, HippoRAG, fast-graphrag,
nano-graphrag, KAG, RAPTOR, etc.).

Key enhancements over the baseline:
1. Personalized PageRank (PPR) — rank facts by graph proximity (HippoRAG/fast-graphrag)
2. Community Detection — Louvain clustering for global-level queries (GraphRAG/nano-graphrag)
3. Multi-hop Traversal — follow 2-3 hop paths for cross-entity discovery (HippoRAG/KAG)
4. Typed Entity Relationships — causes/affects/mitigates edges (LightRAG)
5. Dual-Mode Query — local (entity-focused) + global (community-level) (GraphRAG/LightRAG)
6. Confidence-Weighted Ranking — combine edge weight + fact confidence (fast-graphrag)
7. Hierarchical Summaries — per-community narrative summaries (RAPTOR/GraphRAG)

Usage:
    from elnino.graph_rag import GraphRAG
    
    rag = GraphRAG()              # Loads fact store + builds graph
    rag.build()                   # Build graph with communities
    
    # Local query (entity-focused retrieval)
    results = rag.query_local("PHL", top_k=10)
    
    # Global query (community-level retrieval)
    results = rag.query_global("food_security", top_k=5)
    
    # Multi-hop query (cross-entity discovery)
    results = rag.query_multihop("PHL", "food_security", hops=2)
    
    # Combined hybrid query
    results = rag.query("PHL agriculture drought", mode="hybrid")

Architecture:
    Document → Entity (Country/Org) → Sector → Indicator
                    ↕ (relationships)
              Entity → Entity (causes, affects, mitigates)
                    ↓
              Community (clustered entities + summary)
"""

import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import OUTPUT_DIR, ROAP_COUNTRIES, PACIFIC_COUNTRIES

FACT_STORE_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "fact_store.json"
GRAPH_RAG_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "graph_rag.json"

# Relationship types derived from humanitarian domain knowledge (KAG-inspired schema)
RELATIONSHIP_TYPES = {
    "causes": ["drought", "flood", "cyclone", "el_nino", "la_nina"],
    "affects": ["food_security", "agriculture", "water", "health", "livelihoods"],
    "mitigates": ["funding", "response", "preparedness", "early_warning"],
    "measured_by": [],  # indicator→sector
}

# Sector hierarchy for multi-hop navigation
SECTOR_HIERARCHY = {
    "food_security": ["agriculture", "nutrition", "livelihoods"],
    "agriculture": ["crop_loss", "livestock", "fisheries"],
    "water": ["drought", "flood", "sanitation"],
    "health": ["disease", "malnutrition", "mortality"],
    "shelter": ["displacement", "housing", "infrastructure"],
    "protection": ["displacement", "gender", "child_protection"],
    "education": [],
    "general": [],
}

# Confidence score mapping
CONFIDENCE_WEIGHTS = {
    "high": 1.0,
    "medium": 0.7,
    "low": 0.4,
    "unknown": 0.5,
}


class GraphRAG:
    """Enhanced Graph-RAG with community detection, PPR, and multi-hop traversal."""

    def __init__(self, fact_store_path: Optional[Path] = None):
        self.fact_store_path = fact_store_path or FACT_STORE_PATH
        self.fact_store = None
        self.nodes = {}  # node_id → {type, label, metadata}
        self.edges = []  # [{source, target, relation, weight, confidence}]
        self.adjacency = defaultdict(list)  # node_id → [(neighbor_id, weight)]
        self.reverse_adjacency = defaultdict(list)  # node_id → [(source_id, weight)]
        self.communities = {}  # community_id → {members, summary, level}
        self.node_community = {}  # node_id → community_id
        self.metadata = {}

    def load_fact_store(self) -> dict:
        """Load the consolidated fact store."""
        if self.fact_store is not None:
            return self.fact_store
        if not self.fact_store_path.exists():
            raise FileNotFoundError(
                f"Fact store not found at {self.fact_store_path}\n"
                "Run: python scripts/elnino/extract_content.py"
            )
        with open(self.fact_store_path, "r", encoding="utf-8") as f:
            self.fact_store = json.load(f)
        return self.fact_store

    def build(self) -> "GraphRAG":
        """Build the full graph with communities and relationships.
        
        Pipeline:
        1. Build base entity graph (Document→Country→Sector→Indicator)
        2. Infer typed relationships between entities
        3. Detect communities (Louvain-inspired)
        4. Generate community summaries
        5. Compute node importance (PageRank)
        """
        fact_store = self.load_fact_store()

        # Step 1: Build base graph
        self._build_entity_graph(fact_store)

        # Step 2: Infer relationships
        self._infer_relationships(fact_store)

        # Step 3: Community detection
        self._detect_communities()

        # Step 4: Community summaries
        self._generate_community_summaries(fact_store)

        # Step 5: Node importance (simplified PageRank)
        self._compute_pagerank()

        self.metadata = {
            "generated_at": datetime.now().isoformat(),
            "nodes_count": len(self.nodes),
            "edges_count": len(self.edges),
            "communities_count": len(self.communities),
            "facts_indexed": len(fact_store.get("all_facts", [])),
            "findings_indexed": len(fact_store.get("all_findings", [])),
        }

        return self

    def _build_entity_graph(self, fact_store: dict):
        """Build the base entity graph from facts."""
        all_countries = {**ROAP_COUNTRIES, **PACIFIC_COUNTRIES}

        for fact in fact_store.get("all_facts", []):
            source_doc = fact.get("_source", "unknown")
            country = fact.get("country", "UNKNOWN")
            sector = fact.get("sector", "general")
            indicator = fact.get("indicator", "unknown")
            confidence = fact.get("confidence", "medium")
            conf_weight = CONFIDENCE_WEIGHTS.get(confidence, 0.5)

            # Create nodes
            doc_id = f"doc:{source_doc}"
            country_id = f"country:{country}"
            sector_id = f"sector:{sector}"
            indicator_id = f"indicator:{indicator}"

            if doc_id not in self.nodes:
                self.nodes[doc_id] = {"type": "document", "label": source_doc}
            if country_id not in self.nodes:
                name = all_countries.get(country, country)
                self.nodes[country_id] = {"type": "country", "label": name, "iso3": country}
            if sector_id not in self.nodes:
                self.nodes[sector_id] = {"type": "sector", "label": sector}
            if indicator_id not in self.nodes:
                self.nodes[indicator_id] = {"type": "indicator", "label": indicator}

            # Create weighted edges
            self._add_edge(doc_id, country_id, "mentions", conf_weight)
            self._add_edge(country_id, sector_id, "has_sector", conf_weight)
            self._add_edge(sector_id, indicator_id, "has_indicator", conf_weight)

        # Process findings
        for finding in fact_store.get("all_findings", []):
            source_doc = finding.get("_source", "unknown")
            country = finding.get("country", "UNKNOWN")
            sector = finding.get("sector", "general")
            severity = finding.get("severity", "medium")

            doc_id = f"doc:{source_doc}"
            country_id = f"country:{country}"
            sector_id = f"sector:{sector}"

            severity_weight = {"critical": 1.0, "high": 0.8, "medium": 0.6, "low": 0.3}.get(severity, 0.5)

            if doc_id not in self.nodes:
                self.nodes[doc_id] = {"type": "document", "label": source_doc}
            if country_id not in self.nodes:
                name = all_countries.get(country, country)
                self.nodes[country_id] = {"type": "country", "label": name, "iso3": country}
            if sector_id not in self.nodes:
                self.nodes[sector_id] = {"type": "sector", "label": sector}

            self._add_edge(doc_id, country_id, "mentions", severity_weight)
            self._add_edge(country_id, sector_id, "has_finding", severity_weight)

    def _add_edge(self, source: str, target: str, relation: str, weight: float = 1.0):
        """Add a weighted edge, accumulating weight for repeated connections."""
        # Store in edges list
        self.edges.append({
            "source": source,
            "target": target,
            "relation": relation,
            "weight": weight,
        })
        # Update adjacency (bidirectional for traversal)
        self.adjacency[source].append((target, weight))
        self.reverse_adjacency[target].append((source, weight))

    def _infer_relationships(self, fact_store: dict):
        """Infer typed relationships between entities based on co-occurrence and domain knowledge.
        
        Patterns detected (inspired by LightRAG entity-relationship extraction):
        - Country A and Country B share same sector issues → "co_affected"
        - Sector A's indicator appears in sector B context → "causes" / "affects"
        - Funding/response indicators → "mitigates" relationship
        """
        # Co-occurrence: countries mentioned in same document
        doc_countries = defaultdict(set)
        for fact in fact_store.get("all_facts", []):
            doc = fact.get("_source", "unknown")
            country = fact.get("country", "UNKNOWN")
            if country != "REGIONAL":
                doc_countries[f"doc:{doc}"].add(f"country:{country}")

        for doc_id, countries in doc_countries.items():
            country_list = list(countries)
            for i in range(len(country_list)):
                for j in range(i + 1, len(country_list)):
                    self._add_edge(country_list[i], country_list[j], "co_mentioned", 0.3)
                    self._add_edge(country_list[j], country_list[i], "co_mentioned", 0.3)

        # Sector relationships from hierarchy
        for parent, children in SECTOR_HIERARCHY.items():
            parent_id = f"sector:{parent}"
            for child in children:
                child_id = f"sector:{child}"
                if parent_id in self.nodes and child_id in self.nodes:
                    self._add_edge(parent_id, child_id, "subsector_of", 0.5)

        # Causal inference from context keywords
        causal_keywords = {
            "causes": ["caused by", "due to", "result of", "led to", "triggered"],
            "affects": ["affected", "impacted", "disrupted", "reduced", "increased"],
            "mitigates": ["response", "funding", "aid", "relief", "assistance", "support"],
        }

        for fact in fact_store.get("all_facts", []):
            context = (fact.get("context", "") or "").lower()
            sector = fact.get("sector", "general")
            indicator = fact.get("indicator", "")

            # Check for causal patterns
            for rel_type, keywords in causal_keywords.items():
                if any(kw in context for kw in keywords):
                    # Link sector to the relationship type
                    for cause_sector in RELATIONSHIP_TYPES.get(rel_type, []):
                        cause_id = f"sector:{cause_sector}"
                        sector_id = f"sector:{sector}"
                        if cause_id in self.nodes and sector_id in self.nodes and cause_id != sector_id:
                            self._add_edge(cause_id, sector_id, rel_type, 0.4)

    def _detect_communities(self):
        """Detect communities using a simplified Louvain-inspired algorithm.
        
        Based on nano-graphrag and GraphRAG's community detection approach:
        - Group densely connected nodes into communities
        - Each community gets a level (0 = tightest cluster)
        
        We use a simplified approach since our graph is small (<200 nodes):
        - Phase 1: Seed communities from country nodes (each country + its connected sectors/indicators)
        - Phase 2: Merge overlapping communities based on shared edges
        """
        # Phase 1: Seed communities from country + regional structure
        community_id = 0
        country_nodes = [nid for nid, n in self.nodes.items() if n["type"] == "country"]

        for country_id in country_nodes:
            members = {country_id}
            # Add directly connected sectors and indicators
            for neighbor, _weight in self.adjacency.get(country_id, []):
                if self.nodes.get(neighbor, {}).get("type") in ("sector", "indicator"):
                    members.add(neighbor)
                    # Add indicators connected to this sector
                    for ind_neighbor, _w in self.adjacency.get(neighbor, []):
                        if self.nodes.get(ind_neighbor, {}).get("type") == "indicator":
                            members.add(ind_neighbor)

            self.communities[community_id] = {
                "id": community_id,
                "level": 0,
                "members": list(members),
                "anchor": country_id,
                "type": "country_cluster",
            }
            for member in members:
                self.node_community[member] = community_id
            community_id += 1

        # Phase 2: Create sector-level communities (cross-country)
        sector_nodes = [nid for nid, n in self.nodes.items() if n["type"] == "sector"]
        for sector_id in sector_nodes:
            members = {sector_id}
            # Find all countries connected to this sector
            for source, _weight in self.reverse_adjacency.get(sector_id, []):
                if self.nodes.get(source, {}).get("type") == "country":
                    members.add(source)
            # Find all indicators under this sector
            for neighbor, _weight in self.adjacency.get(sector_id, []):
                if self.nodes.get(neighbor, {}).get("type") == "indicator":
                    members.add(neighbor)

            if len(members) > 2:  # Only create community if meaningful
                self.communities[community_id] = {
                    "id": community_id,
                    "level": 1,
                    "members": list(members),
                    "anchor": sector_id,
                    "type": "sector_cluster",
                }
                community_id += 1

        # Phase 3: Global community (all nodes)
        self.communities[community_id] = {
            "id": community_id,
            "level": 2,
            "members": list(self.nodes.keys()),
            "anchor": None,
            "type": "global",
        }

    def _generate_community_summaries(self, fact_store: dict):
        """Generate narrative summaries for each community.
        
        Inspired by RAPTOR's hierarchical summarization:
        - Level 0 (country clusters): "Philippines faces severe drought affecting agriculture..."
        - Level 1 (sector clusters): "Food security across Asia-Pacific..."
        - Level 2 (global): "El Niño impacts 21 countries..."
        
        These are generated from the facts, not via LLM (to avoid cost).
        """
        for comm_id, community in self.communities.items():
            members = set(community["members"])
            level = community["level"]

            # Gather facts belonging to this community's members
            community_facts = []
            community_findings = []

            for fact in fact_store.get("all_facts", []):
                country_id = f"country:{fact.get('country', '')}"
                sector_id = f"sector:{fact.get('sector', '')}"
                if country_id in members or sector_id in members:
                    community_facts.append(fact)

            for finding in fact_store.get("all_findings", []):
                country_id = f"country:{finding.get('country', '')}"
                sector_id = f"sector:{finding.get('sector', '')}"
                if country_id in members or sector_id in members:
                    community_findings.append(finding)

            # Generate summary
            anchor = community.get("anchor")
            anchor_label = self.nodes.get(anchor, {}).get("label", "Unknown") if anchor else "Global"

            if level == 0:
                # Country-level summary
                sectors = set(f.get("sector") for f in community_facts)
                critical = [f for f in community_findings if f.get("severity") == "critical"]
                summary = (
                    f"{anchor_label}: {len(community_facts)} facts across "
                    f"{len(sectors)} sectors. "
                    f"{len(critical)} critical findings."
                )
            elif level == 1:
                # Sector-level summary
                countries = set(f.get("country") for f in community_facts if f.get("country") != "REGIONAL")
                summary = (
                    f"Sector '{anchor_label}': {len(community_facts)} facts "
                    f"across {len(countries)} countries."
                )
            else:
                # Global summary
                summary = (
                    f"Global: {len(community_facts)} facts, "
                    f"{len(community_findings)} findings across all entities."
                )

            community["summary"] = summary
            community["facts_count"] = len(community_facts)
            community["findings_count"] = len(community_findings)
            community["top_findings"] = community_findings[:5]

    def _compute_pagerank(self, damping: float = 0.85, iterations: int = 20):
        """Compute PageRank scores for all nodes.
        
        Inspired by HippoRAG and fast-graphrag's use of Personalized PageRank
        for relevance ranking. This gives each node an importance score based
        on the graph structure.
        
        Handles dangling nodes (no outgoing edges) by redistributing their
        score uniformly across all nodes.
        """
        n = len(self.nodes)
        if n == 0:
            return

        node_ids = list(self.nodes.keys())
        node_index = {nid: i for i, nid in enumerate(node_ids)}

        # Initialize scores uniformly
        scores = [1.0 / n] * n

        # Identify dangling nodes (no outgoing edges)
        dangling = [i for i, nid in enumerate(node_ids) if not self.adjacency.get(nid)]

        # Iterative PageRank
        for _ in range(iterations):
            # Dangling node contribution: distribute uniformly
            dangling_sum = sum(scores[i] for i in dangling)
            dangling_contrib = damping * dangling_sum / n

            new_scores = [(1 - damping) / n + dangling_contrib] * n

            for i, nid in enumerate(node_ids):
                # Distribute score to neighbors
                neighbors = self.adjacency.get(nid, [])
                if neighbors:
                    total_weight = sum(w for _, w in neighbors)
                    if total_weight > 0:
                        for neighbor, weight in neighbors:
                            j = node_index.get(neighbor)
                            if j is not None:
                                new_scores[j] += damping * scores[i] * (weight / total_weight)

            scores = new_scores

        # Store scores in nodes
        for i, nid in enumerate(node_ids):
            self.nodes[nid]["pagerank"] = scores[i]

    def personalized_pagerank(self, seed_nodes: list[str], damping: float = 0.85,
                              iterations: int = 15) -> dict[str, float]:
        """Compute Personalized PageRank from specific seed nodes.
        
        This is the key retrieval mechanism from HippoRAG:
        - Start from query-relevant nodes (e.g., "country:PHL")
        - Walk the graph with restart probability back to seeds
        - Nodes with high PPR scores are most relevant to the query
        
        Returns: {node_id: ppr_score} sorted by score descending
        """
        n = len(self.nodes)
        if n == 0:
            return {}

        node_ids = list(self.nodes.keys())
        node_index = {nid: i for i, nid in enumerate(node_ids)}

        # Personalization vector: uniform over seed nodes
        personalization = [0.0] * n
        valid_seeds = [s for s in seed_nodes if s in node_index]
        if not valid_seeds:
            return {}

        for seed in valid_seeds:
            personalization[node_index[seed]] = 1.0 / len(valid_seeds)

        # Initialize with personalization
        scores = personalization[:]

        # Iterate
        for _ in range(iterations):
            new_scores = [0.0] * n

            for i, nid in enumerate(node_ids):
                neighbors = self.adjacency.get(nid, [])
                if neighbors:
                    total_weight = sum(w for _, w in neighbors)
                    if total_weight > 0:
                        for neighbor, weight in neighbors:
                            j = node_index.get(neighbor)
                            if j is not None:
                                new_scores[j] += damping * scores[i] * (weight / total_weight)

            # Add restart probability
            for i in range(n):
                new_scores[i] += (1 - damping) * personalization[i]

            scores = new_scores

        # Return sorted results (excluding seed nodes themselves)
        result = {}
        for i, nid in enumerate(node_ids):
            if nid not in valid_seeds and scores[i] > 1e-8:
                result[nid] = scores[i]

        return dict(sorted(result.items(), key=lambda x: x[1], reverse=True))

    def query_local(self, entity: str, top_k: int = 15) -> dict:
        """Local retrieval: Find facts relevant to a specific entity.
        
        Uses Personalized PageRank from the entity node to rank all 
        connected facts by graph proximity (HippoRAG approach).
        """
        fact_store = self.load_fact_store()

        # Resolve entity to node ID
        seed_nodes = self._resolve_entity(entity)
        if not seed_nodes:
            return {"query": entity, "mode": "local", "type": "not_found", "facts": [], "findings": []}

        # Run PPR from seed nodes
        ppr_scores = self.personalized_pagerank(seed_nodes)

        # Collect relevant nodes by type
        relevant_countries = []
        relevant_sectors = []
        relevant_indicators = []

        for node_id, score in list(ppr_scores.items())[:top_k * 3]:
            node = self.nodes.get(node_id, {})
            node_type = node.get("type")
            if node_type == "country":
                relevant_countries.append((node_id, score))
            elif node_type == "sector":
                relevant_sectors.append((node_id, score))
            elif node_type == "indicator":
                relevant_indicators.append((node_id, score))

        # Retrieve facts matching PPR-ranked entities
        facts = self._retrieve_facts_by_ppr(fact_store, ppr_scores, top_k)
        findings = self._retrieve_findings_by_ppr(fact_store, ppr_scores, top_k)

        # Get community context
        community_context = self._get_community_context(seed_nodes)

        return {
            "query": entity,
            "mode": "local",
            "type": self.nodes.get(seed_nodes[0], {}).get("type", "unknown"),
            "seed_nodes": seed_nodes,
            "facts": facts,
            "findings": findings,
            "related_countries": relevant_countries[:5],
            "related_sectors": relevant_sectors[:5],
            "related_indicators": relevant_indicators[:10],
            "community_context": community_context,
        }

    def query_global(self, topic: str, top_k: int = 5) -> dict:
        """Global retrieval: Find community-level information about a topic.
        
        Inspired by GraphRAG's global search — queries at the community level
        to provide high-level summaries across multiple entities.
        """
        fact_store = self.load_fact_store()

        # Find relevant communities
        topic_lower = topic.lower()
        scored_communities = []

        for comm_id, community in self.communities.items():
            score = 0.0
            # Score based on member overlap with topic
            for member in community["members"]:
                if topic_lower in member.lower():
                    score += 1.0
            # Score based on summary relevance
            summary = community.get("summary", "").lower()
            if topic_lower in summary:
                score += 0.5
            # Weight by facts count
            score *= math.log1p(community.get("facts_count", 0))

            if score > 0:
                scored_communities.append((comm_id, score, community))

        scored_communities.sort(key=lambda x: x[1], reverse=True)
        top_communities = scored_communities[:top_k]

        # Gather facts from top communities
        all_facts = []
        all_findings = []

        for comm_id, score, community in top_communities:
            members = set(community["members"])
            for fact in fact_store.get("all_facts", []):
                country_id = f"country:{fact.get('country', '')}"
                sector_id = f"sector:{fact.get('sector', '')}"
                if country_id in members or sector_id in members:
                    fact_with_score = {**fact, "_community_score": score}
                    all_facts.append(fact_with_score)

            for finding in fact_store.get("all_findings", []):
                country_id = f"country:{finding.get('country', '')}"
                sector_id = f"sector:{finding.get('sector', '')}"
                if country_id in members or sector_id in members:
                    all_findings.append(finding)

        # Deduplicate by content
        seen_facts = set()
        unique_facts = []
        for f in all_facts:
            key = (f.get("country"), f.get("sector"), f.get("indicator"), str(f.get("value")))
            if key not in seen_facts:
                seen_facts.add(key)
                unique_facts.append(f)

        # Sort by community score + confidence
        unique_facts.sort(
            key=lambda f: f.get("_community_score", 0) * CONFIDENCE_WEIGHTS.get(f.get("confidence", "medium"), 0.5),
            reverse=True,
        )

        return {
            "query": topic,
            "mode": "global",
            "communities": [
                {
                    "id": c[0],
                    "score": c[1],
                    "summary": c[2].get("summary", ""),
                    "type": c[2].get("type", ""),
                    "facts_count": c[2].get("facts_count", 0),
                }
                for c in top_communities
            ],
            "facts": unique_facts[:top_k * 5],
            "findings": all_findings[:top_k * 3],
        }

    def query_multihop(self, start_entity: str, target_entity: str,
                       hops: int = 2, top_k: int = 10) -> dict:
        """Multi-hop traversal: Find paths connecting two entities.
        
        Inspired by HippoRAG and KAG's multi-hop reasoning:
        - Start from entity A, traverse graph up to N hops
        - Find facts along paths that connect to entity B
        - Return facts ordered by path relevance
        """
        fact_store = self.load_fact_store()

        start_nodes = self._resolve_entity(start_entity)
        target_nodes = self._resolve_entity(target_entity)

        if not start_nodes or not target_nodes:
            return {
                "query": f"{start_entity} → {target_entity}",
                "mode": "multihop",
                "hops": hops,
                "paths_found": 0,
                "facts": [],
            }

        # BFS from start nodes up to N hops
        visited = set()
        paths = []  # List of (path, total_weight)
        queue = [(node, [node], 0.0) for node in start_nodes]
        target_set = set(target_nodes)

        while queue:
            current, path, total_weight = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)

            # Check if we reached a target
            if current in target_set and len(path) > 1:
                paths.append((path, total_weight))
                continue

            # Expand if within hop limit
            if len(path) - 1 < hops:
                for neighbor, weight in self.adjacency.get(current, []):
                    if neighbor not in visited:
                        queue.append((neighbor, path + [neighbor], total_weight + weight))

        # Collect facts along discovered paths
        path_nodes = set()
        for path, _ in paths:
            path_nodes.update(path)

        # Also include nodes within 1 hop of path nodes (for richer context)
        extended_nodes = set(path_nodes)
        for node in path_nodes:
            for neighbor, _ in self.adjacency.get(node, [])[:5]:
                extended_nodes.add(neighbor)

        # Retrieve facts matching path nodes
        relevant_facts = []
        for fact in fact_store.get("all_facts", []):
            country_id = f"country:{fact.get('country', '')}"
            sector_id = f"sector:{fact.get('sector', '')}"
            indicator_id = f"indicator:{fact.get('indicator', '')}"
            if country_id in extended_nodes or sector_id in extended_nodes or indicator_id in extended_nodes:
                relevant_facts.append(fact)

        return {
            "query": f"{start_entity} → {target_entity}",
            "mode": "multihop",
            "hops": hops,
            "paths_found": len(paths),
            "paths": [
                {"nodes": [self.nodes.get(n, {}).get("label", n) for n in p], "weight": w}
                for p, w in sorted(paths, key=lambda x: x[1], reverse=True)[:5]
            ],
            "facts": relevant_facts[:top_k],
            "intermediate_nodes": [
                {"id": n, "label": self.nodes.get(n, {}).get("label", n)}
                for n in path_nodes - set(start_nodes) - target_set
            ],
        }

    def query(self, query_text: str, mode: str = "hybrid", top_k: int = 15) -> dict:
        """Unified query interface with hybrid retrieval.
        
        Modes:
        - "local": Entity-focused PPR retrieval
        - "global": Community-level retrieval  
        - "hybrid": Combine local + global (default, inspired by LightRAG)
        """
        if mode == "local":
            return self.query_local(query_text, top_k)
        elif mode == "global":
            return self.query_global(query_text, top_k)
        elif mode == "hybrid":
            # Split query into tokens, try each as entity
            tokens = query_text.replace(",", " ").split()
            local_results = None
            global_results = None

            # Try local query with first resolvable entity
            for token in tokens:
                resolved = self._resolve_entity(token)
                if resolved:
                    local_results = self.query_local(token, top_k // 2)
                    break

            # Try global query with remaining tokens
            remaining = " ".join(t for t in tokens if not self._resolve_entity(t))
            if remaining:
                global_results = self.query_global(remaining, top_k // 2)
            elif tokens:
                global_results = self.query_global(tokens[0], top_k // 2)

            # Merge results
            all_facts = []
            if local_results and local_results.get("facts"):
                all_facts.extend(local_results["facts"])
            if global_results and global_results.get("facts"):
                all_facts.extend(global_results["facts"])

            # Deduplicate
            seen = set()
            unique_facts = []
            for f in all_facts:
                key = (f.get("country"), f.get("sector"), f.get("indicator"), str(f.get("value")))
                if key not in seen:
                    seen.add(key)
                    unique_facts.append(f)

            return {
                "query": query_text,
                "mode": "hybrid",
                "local": local_results,
                "global": global_results,
                "facts": unique_facts[:top_k],
                "total_facts": len(unique_facts),
            }
        else:
            raise ValueError(f"Unknown mode: {mode}. Use 'local', 'global', or 'hybrid'.")

    def get_entity_context(self, entity: str) -> dict:
        """Get rich context for an entity for report generation.
        
        Returns structured context including:
        - Direct facts and findings
        - Community membership and summary
        - Related entities (via PPR)
        - Cross-references to other countries/sectors
        """
        local = self.query_local(entity, top_k=20)
        if local["type"] == "not_found":
            return local

        # Add PageRank importance
        seed_nodes = local.get("seed_nodes", [])
        importance = max(
            (self.nodes.get(n, {}).get("pagerank", 0) for n in seed_nodes),
            default=0,
        )

        local["importance_rank"] = importance
        local["community_summary"] = local.get("community_context", {}).get("summary", "")

        return local

    def _resolve_entity(self, entity: str) -> list[str]:
        """Resolve a query string to graph node IDs.
        
        Handles:
        - ISO3 codes (PHL → country:PHL)
        - Sector names (agriculture → sector:agriculture)
        - Indicator patterns (crop_loss → indicator:crop_loss_hectares)
        - Partial matches
        """
        entity_upper = entity.upper()
        entity_lower = entity.lower()

        # Exact country match
        country_id = f"country:{entity_upper}"
        if country_id in self.nodes:
            return [country_id]

        # Exact sector match
        sector_id = f"sector:{entity_lower}"
        if sector_id in self.nodes:
            return [sector_id]

        # Indicator match (partial)
        indicator_matches = [
            nid for nid in self.nodes
            if nid.startswith("indicator:") and entity_lower in nid.lower()
        ]
        if indicator_matches:
            return indicator_matches[:3]

        # Fuzzy match on node labels
        matches = []
        for nid, node in self.nodes.items():
            label = node.get("label", "").lower()
            if entity_lower in label or label in entity_lower:
                matches.append(nid)

        return matches[:3]

    def _retrieve_facts_by_ppr(self, fact_store: dict, ppr_scores: dict, top_k: int) -> list[dict]:
        """Retrieve facts ranked by PPR scores of their entities."""
        scored_facts = []

        for fact in fact_store.get("all_facts", []):
            country_id = f"country:{fact.get('country', '')}"
            sector_id = f"sector:{fact.get('sector', '')}"
            indicator_id = f"indicator:{fact.get('indicator', '')}"

            # Composite score from PPR + confidence
            ppr_score = max(
                ppr_scores.get(country_id, 0),
                ppr_scores.get(sector_id, 0),
                ppr_scores.get(indicator_id, 0),
            )
            confidence = CONFIDENCE_WEIGHTS.get(fact.get("confidence", "medium"), 0.5)
            composite = ppr_score * confidence

            if composite > 0:
                scored_facts.append((composite, fact))

        scored_facts.sort(key=lambda x: x[0], reverse=True)
        return [f for _, f in scored_facts[:top_k]]

    def _retrieve_findings_by_ppr(self, fact_store: dict, ppr_scores: dict, top_k: int) -> list[dict]:
        """Retrieve findings ranked by PPR scores."""
        scored_findings = []

        for finding in fact_store.get("all_findings", []):
            country_id = f"country:{finding.get('country', '')}"
            sector_id = f"sector:{finding.get('sector', '')}"

            ppr_score = max(
                ppr_scores.get(country_id, 0),
                ppr_scores.get(sector_id, 0),
            )
            severity_w = {"critical": 1.0, "high": 0.8, "medium": 0.6, "low": 0.3}.get(
                finding.get("severity", "medium"), 0.5
            )
            composite = ppr_score * severity_w

            if composite > 0:
                scored_findings.append((composite, finding))

        scored_findings.sort(key=lambda x: x[0], reverse=True)
        return [f for _, f in scored_findings[:top_k]]

    def _get_community_context(self, seed_nodes: list[str]) -> dict:
        """Get community context for the given seed nodes."""
        for node in seed_nodes:
            comm_id = self.node_community.get(node)
            if comm_id is not None and comm_id in self.communities:
                community = self.communities[comm_id]
                return {
                    "community_id": comm_id,
                    "summary": community.get("summary", ""),
                    "type": community.get("type", ""),
                    "members_count": len(community.get("members", [])),
                    "facts_count": community.get("facts_count", 0),
                }
        return {}

    def get_stats(self) -> dict:
        """Get graph statistics."""
        node_types = defaultdict(int)
        for node in self.nodes.values():
            node_types[node["type"]] += 1

        edge_types = defaultdict(int)
        for edge in self.edges:
            edge_types[edge["relation"]] += 1

        community_levels = defaultdict(int)
        for comm in self.communities.values():
            community_levels[comm["level"]] += 1

        return {
            "metadata": self.metadata,
            "node_types": dict(node_types),
            "edge_types": dict(edge_types),
            "community_levels": dict(community_levels),
            "top_nodes_by_pagerank": sorted(
                [(nid, n.get("pagerank", 0)) for nid, n in self.nodes.items()],
                key=lambda x: x[1],
                reverse=True,
            )[:10],
        }

    def save(self, path: Optional[Path] = None):
        """Save the graph to JSON."""
        path = path or GRAPH_RAG_PATH
        path.parent.mkdir(parents=True, exist_ok=True)

        # Deduplicate edges for serialization
        edge_weights = defaultdict(float)
        for edge in self.edges:
            key = (edge["source"], edge["target"], edge["relation"])
            edge_weights[key] += edge["weight"]

        unique_edges = [
            {"source": k[0], "target": k[1], "relation": k[2], "weight": v}
            for k, v in edge_weights.items()
        ]

        data = {
            "metadata": self.metadata,
            "nodes": self.nodes,
            "edges": unique_edges,
            "adjacency": {k: list(set(n for n, _ in v)) for k, v in self.adjacency.items()},
            "communities": self.communities,
            "node_community": self.node_community,
        }

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return path

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "GraphRAG":
        """Load a previously saved graph."""
        path = path or GRAPH_RAG_PATH
        if not path.exists():
            raise FileNotFoundError(f"Graph not found at {path}. Run build() first.")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        instance = cls()
        instance.nodes = data["nodes"]
        instance.communities = {int(k): v for k, v in data["communities"].items()}
        instance.node_community = data.get("node_community", {})
        instance.metadata = data.get("metadata", {})

        # Rebuild adjacency from edges
        for edge in data["edges"]:
            instance.edges.append(edge)
            instance.adjacency[edge["source"]].append((edge["target"], edge["weight"]))
            instance.reverse_adjacency[edge["target"]].append((edge["source"], edge["weight"]))

        return instance

    def update_incremental(self, new_facts: list[dict], new_findings: list[dict] = None) -> "GraphRAG":
        """Incrementally update the graph with new facts without full rebuild.
        
        Inspired by LightRAG and fast-graphrag's incremental update pattern:
        - Add new nodes/edges from the new facts
        - Refresh communities that are affected
        - Recompute PageRank globally (cheap for our graph size)
        
        Args:
            new_facts: List of fact dicts (same schema as fact_store["all_facts"])
            new_findings: Optional list of finding dicts
            
        Returns:
            self (for chaining)
        """
        if new_findings is None:
            new_findings = []

        all_countries = {**ROAP_COUNTRIES, **PACIFIC_COUNTRIES}
        affected_communities = set()

        # Add nodes/edges from new facts
        for fact in new_facts:
            source_doc = fact.get("_source", "incremental")
            country = fact.get("country", "UNKNOWN")
            sector = fact.get("sector", "general")
            indicator = fact.get("indicator", "unknown")
            confidence = fact.get("confidence", "medium")
            conf_weight = CONFIDENCE_WEIGHTS.get(confidence, 0.5)

            doc_id = f"doc:{source_doc}"
            country_id = f"country:{country}"
            sector_id = f"sector:{sector}"
            indicator_id = f"indicator:{indicator}"

            # Create new nodes if needed
            if doc_id not in self.nodes:
                self.nodes[doc_id] = {"type": "document", "label": source_doc}
            if country_id not in self.nodes:
                name = all_countries.get(country, country)
                self.nodes[country_id] = {"type": "country", "label": name, "iso3": country}
            if sector_id not in self.nodes:
                self.nodes[sector_id] = {"type": "sector", "label": sector}
            if indicator_id not in self.nodes:
                self.nodes[indicator_id] = {"type": "indicator", "label": indicator}

            # Add edges
            self._add_edge(doc_id, country_id, "mentions", conf_weight)
            self._add_edge(country_id, sector_id, "has_sector", conf_weight)
            self._add_edge(sector_id, indicator_id, "has_indicator", conf_weight)

            # Track affected communities
            for nid in (country_id, sector_id):
                comm = self.node_community.get(nid)
                if comm is not None:
                    affected_communities.add(comm)

        # Add nodes/edges from new findings
        for finding in new_findings:
            source_doc = finding.get("_source", "incremental")
            country = finding.get("country", "UNKNOWN")
            sector = finding.get("sector", "general")
            severity = finding.get("severity", "medium")
            severity_weight = {"critical": 1.0, "high": 0.8, "medium": 0.6, "low": 0.3}.get(severity, 0.5)

            doc_id = f"doc:{source_doc}"
            country_id = f"country:{country}"
            sector_id = f"sector:{sector}"

            if doc_id not in self.nodes:
                self.nodes[doc_id] = {"type": "document", "label": source_doc}
            if country_id not in self.nodes:
                name = all_countries.get(country, country)
                self.nodes[country_id] = {"type": "country", "label": name, "iso3": country}
            if sector_id not in self.nodes:
                self.nodes[sector_id] = {"type": "sector", "label": sector}

            self._add_edge(doc_id, country_id, "mentions", severity_weight)
            self._add_edge(country_id, sector_id, "has_finding", severity_weight)

        # Refresh communities for new country nodes not yet assigned
        country_nodes = [nid for nid in self.nodes if nid.startswith("country:") and nid not in self.node_community]
        if country_nodes:
            next_comm_id = max(self.communities.keys(), default=-1) + 1
            for country_id in country_nodes:
                members = {country_id}
                for neighbor, _ in self.adjacency.get(country_id, []):
                    if self.nodes.get(neighbor, {}).get("type") in ("sector", "indicator"):
                        members.add(neighbor)
                self.communities[next_comm_id] = {
                    "id": next_comm_id,
                    "level": 0,
                    "members": list(members),
                    "anchor": country_id,
                    "type": "country_cluster",
                    "summary": f"{self.nodes[country_id]['label']}: incrementally added.",
                }
                for member in members:
                    self.node_community[member] = next_comm_id
                next_comm_id += 1

        # Recompute PageRank (fast for <500 nodes)
        self._compute_pagerank()

        # Update metadata
        self.metadata["last_incremental_update"] = datetime.now().isoformat()
        self.metadata["nodes_count"] = len(self.nodes)
        self.metadata["edges_count"] = len(self.edges)
        self.metadata["communities_count"] = len(self.communities)

        return self


def main():
    """Build and test the enhanced Graph-RAG."""
    import argparse

    parser = argparse.ArgumentParser(description="Enhanced Graph-RAG for El Niño pipeline")
    parser.add_argument("--build", action="store_true", help="Build/rebuild the graph")
    parser.add_argument("--query", default=None, help="Query the graph")
    parser.add_argument("--mode", default="hybrid", choices=["local", "global", "hybrid", "multihop"],
                       help="Query mode")
    parser.add_argument("--target", default=None, help="Target entity for multihop queries")
    parser.add_argument("--stats", action="store_true", help="Show graph statistics")
    args = parser.parse_args()

    if args.build or not GRAPH_RAG_PATH.exists():
        print("\n" + "=" * 60)
        print("BUILDING Enhanced Graph-RAG")
        print("=" * 60)

        rag = GraphRAG()
        rag.build()
        saved_path = rag.save()

        stats = rag.get_stats()
        print(f"  Nodes: {stats['metadata']['nodes_count']}")
        print(f"  Edges: {stats['metadata']['edges_count']}")
        print(f"  Communities: {stats['metadata']['communities_count']}")
        print(f"\n  Node types: {stats['node_types']}")
        print(f"  Edge types: {stats['edge_types']}")
        print(f"  Community levels: {stats['community_levels']}")
        print(f"\n  Top nodes by PageRank:")
        for nid, score in stats["top_nodes_by_pagerank"]:
            print(f"    {nid}: {score:.6f}")
        print(f"\n  Saved to: {saved_path}")
        print("=" * 60)

    elif args.stats:
        rag = GraphRAG.load()
        stats = rag.get_stats()
        print(json.dumps(stats, indent=2, default=str))

    elif args.query:
        rag = GraphRAG.load()

        if args.mode == "multihop" and args.target:
            result = rag.query_multihop(args.query, args.target)
        else:
            result = rag.query(args.query, mode=args.mode)

        print(f"\n{'=' * 60}")
        print(f"  Query: '{args.query}' (mode: {args.mode})")
        print(f"{'=' * 60}")

        if args.mode == "multihop":
            print(f"  Paths found: {result['paths_found']}")
            for p in result.get("paths", []):
                print(f"    Path: {' → '.join(p['nodes'])} (weight: {p['weight']:.2f})")
        else:
            print(f"  Facts: {len(result.get('facts', []))}")
            print(f"  Findings: {len(result.get('findings', []))}")

            for fact in result.get("facts", [])[:5]:
                print(f"    [{fact.get('country')}] {fact.get('indicator')}: "
                      f"{fact.get('value')} {fact.get('unit', '')} — {(fact.get('context') or '')[:50]}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
