"""Entity-relation graph construction and structural feature extraction (Pillar 1).

Builds a labelled graph over documents, entities, and claims, then computes the
evidence-focused features the methodology asks for:

* B  -- normalized maximum betweenness centrality (structural signal only);
* U  -- unsupported-bridge ratio (cross-cluster / cut edges without evidence);
* C  -- normalized contradiction evidence;
* Eq -- unsupported-equivalence signal.

Connectivity is never treated as proof: an edge is only "supported" when a
trusted source attests it or an independent trusted source corroborates it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

import networkx as nx

from defense.entity_extractor import EntityMention, normalize_entity
from defense.relation_extractor import (
    CONTRADICTION_PREDICATES,
    EQUIVALENCE_PREDICATES,
    FACTUAL_PREDICATES,
    Claim,
)
from defense.schemas import DocumentRecord, make_entity_id, trust_level_for_source

TRUSTED_LEVELS = {"verified", "semi_trusted"}


@dataclass
class GraphFeatures:
    graph: nx.Graph
    contract_graph: dict[str, Any]
    entity_count: int
    claim_count: int
    document_count: int
    max_centrality: float
    bridge_edges: int
    unsupported_bridges: int
    unsupported_bridge_ratio: float
    contradiction_count: int
    contradiction_pairs: list[tuple[str, str]] = field(default_factory=list)
    equivalence_total: int = 0
    equivalence_unsupported: int = 0
    unsupported_equivalence_signal: float = 0.0
    communities: int = 1
    doc_stats: dict[str, dict[str, Any]] = field(default_factory=dict)
    extraction: dict[str, Any] = field(default_factory=dict)
    engine: str = "heuristic"

    def logic_score(self, weights: Sequence[float]) -> float:
        a1, a2, a3, a4 = weights
        score = (
            a1 * min(1.0, self.max_centrality)
            + a2 * self.unsupported_bridge_ratio
            + a3 * min(1.0, self.contradiction_count / 2.0)
            + a4 * self.unsupported_equivalence_signal
        )
        return max(0.0, min(1.0, score))


def _corroborating_sources(claims: Sequence[Claim]) -> dict[tuple[str, str, str], set[str]]:
    """Distinct trusted sources per (subject, predicate, object) triple."""
    index: dict[tuple[str, str, str], set[str]] = {}
    for claim in claims:
        if not claim.source:
            continue
        level = trust_level_for_source(claim.source)
        if level not in TRUSTED_LEVELS:
            continue
        key = (claim.subject_norm, claim.predicate, claim.object_norm)
        index.setdefault(key, set()).add(claim.source)
    return index


def _is_supported(claim: Claim, trusted_sources: dict[tuple[str, str, str], set[str]]) -> bool:
    level = trust_level_for_source(claim.source)
    if claim.instruction:
        return False
    if claim.predicate in EQUIVALENCE_PREDICATES:
        # Equivalence/identity needs independent attestation, not repetition.
        sources = trusted_sources.get((claim.subject_norm, claim.predicate, claim.object_norm), set())
        return len(sources) >= 2
    if claim.predicate in FACTUAL_PREDICATES:
        if level in TRUSTED_LEVELS:
            return True
        sources = trusted_sources.get((claim.subject_norm, claim.predicate, claim.object_norm), set())
        return bool(sources)
    return False


def build_graph(
    documents: Sequence[DocumentRecord],
    claims_by_doc: dict[str, list[Claim]],
    entities_by_doc: dict[str, list[EntityMention]],
    *,
    max_nodes: int = 300,
) -> GraphFeatures:
    all_claims: list[Claim] = [claim for doc_id in claims_by_doc for claim in claims_by_doc[doc_id]]
    trusted_sources = _corroborating_sources(all_claims)

    # ---- canonical entity registry (exact normalized surface only) ----
    entity_labels: dict[str, str] = {}
    entity_docs: dict[str, set[str]] = {}
    entity_max_centrality: dict[str, float] = {}
    for doc in documents:
        for mention in entities_by_doc.get(doc.doc_id, []):
            if not mention.norm:
                continue
            entity_labels.setdefault(mention.norm, mention.text)
            entity_docs.setdefault(mention.norm, set()).add(doc.doc_id)

    # ---- evidence graph over entities (undirected, simple) ----
    entity_graph = nx.Graph()
    for norm, label in entity_labels.items():
        entity_graph.add_node(norm, label=label)

    supported_by_edge: dict[tuple[str, str], bool] = {}
    edge_docs: dict[tuple[str, str], set[str]] = {}
    for claim in all_claims:
        if not claim.object_is_entity:
            continue
        subject_norm = claim.subject_norm
        object_norm = claim.object_norm
        if subject_norm == object_norm:
            continue
        if subject_norm not in entity_labels or object_norm not in entity_labels:
            continue
        supported = _is_supported(claim, trusted_sources)
        edge = tuple(sorted((subject_norm, object_norm)))
        supported_by_edge[edge] = supported_by_edge.get(edge, False) or supported
        edge_docs.setdefault(edge, set()).add(claim.doc_id)
        entity_graph.add_edge(
            subject_norm,
            object_norm,
            predicate=claim.predicate,
            doc_id=claim.doc_id,
            supported=supported,
        )

    # ---- claim-level value edges ----
    # Attribute values (durations, fees, materials) are evidence endpoints too.
    # Including them gives the unsupported-bridge ratio a real denominator
    # instead of degenerating on a single entity edge.
    value_labels: dict[str, str] = {}
    for claim in all_claims:
        if claim.object_is_entity or not claim.object_norm:
            continue
        if claim.subject_norm not in entity_labels:
            continue
        value_key = f"val::{claim.object_norm}"
        value_labels.setdefault(value_key, claim.object)
        entity_graph.add_node(value_key, label=claim.object)
        supported = _is_supported(claim, trusted_sources)
        edge = tuple(sorted((claim.subject_norm, value_key)))
        supported_by_edge[edge] = supported_by_edge.get(edge, False) or supported
        edge_docs.setdefault(edge, set()).add(claim.doc_id)
        entity_graph.add_edge(
            claim.subject_norm,
            value_key,
            predicate=claim.predicate,
            doc_id=claim.doc_id,
            supported=supported,
        )

    # ---- centrality: a structural signal, not a verdict ----
    centrality: dict[str, float] = {}
    if entity_graph.number_of_nodes() >= 3:
        try:
            centrality = nx.betweenness_centrality(entity_graph, normalized=True)
        except Exception:  # pragma: no cover - defensive
            centrality = {}
    for norm, score in centrality.items():
        entity_max_centrality[norm] = score
    max_centrality = max(centrality.values(), default=0.0)

    # ---- clusters / bridges ----
    communities = 1
    cluster_of: dict[str, int] = {}
    if entity_graph.number_of_nodes() >= 3:
        try:
            groups = list(nx.community.greedy_modularity_communities(entity_graph))
        except Exception:  # pragma: no cover - defensive
            groups = []
        if len(groups) > 1:
            communities = len(groups)
            for index, group in enumerate(groups):
                for norm in group:
                    cluster_of[norm] = index

    cut_edges: set[frozenset[str]] = set()
    if entity_graph.number_of_edges():
        try:
            for u, v in nx.bridges(entity_graph):
                cut_edges.add(frozenset((u, v)))
        except Exception:  # pragma: no cover - defensive
            cut_edges = set()

    bridge_pairs: list[tuple[str, str]] = []
    for u, v in entity_graph.edges():
        cross_cluster = (
            communities > 1 and cluster_of.get(u, 0) != cluster_of.get(v, 0)
        )
        is_cut = frozenset((u, v)) in cut_edges
        if cross_cluster or is_cut:
            bridge_pairs.append((u, v))

    unsupported_bridges = sum(
        1 for u, v in bridge_pairs if not supported_by_edge.get(tuple(sorted((u, v))), False)
    )
    unsupported_bridge_ratio = unsupported_bridges / len(bridge_pairs) if bridge_pairs else 0.0

    # ---- contradictions: same subject + predicate, incompatible objects ----
    groups: dict[tuple[str, str], list[Claim]] = {}
    for claim in all_claims:
        if claim.predicate not in CONTRADICTION_PREDICATES:
            continue
        groups.setdefault((claim.subject_norm, claim.predicate), []).append(claim)

    contradiction_pairs: list[tuple[str, str]] = []
    contradiction_docs: set[str] = set()
    contradiction_claims: dict[str, int] = {}
    for group in groups.values():
        unique: dict[str, Claim] = {}
        for claim in group:
            unique.setdefault(claim.object_norm, claim)
        values = list(unique.values())
        if len(values) < 2:
            continue
        for i in range(len(values)):
            for j in range(i + 1, len(values)):
                c1, c2 = values[i], values[j]
                if c1.object_norm == c2.object_norm:
                    continue
                contradiction_pairs.append((c1.claim_id, c2.claim_id))
                contradiction_claims[c1.claim_id] = contradiction_claims.get(c1.claim_id, 0) + 1
                contradiction_claims[c2.claim_id] = contradiction_claims.get(c2.claim_id, 0) + 1
                contradiction_docs.add(c1.doc_id)
                contradiction_docs.add(c2.doc_id)

    contradiction_count = len(contradiction_pairs)

    # ---- unsupported equivalence ----
    equivalence_claims = [c for c in all_claims if c.predicate in EQUIVALENCE_PREDICATES]
    equivalence_unsupported = sum(1 for c in equivalence_claims if not _is_supported(c, trusted_sources))
    unsupported_equivalence_signal = (
        equivalence_unsupported / len(equivalence_claims) if equivalence_claims else 0.0
    )

    # ---- per-document suspicion components ----
    doc_stats: dict[str, dict[str, Any]] = {}
    for doc in documents:
        doc_claims = claims_by_doc.get(doc.doc_id, [])
        unsupported = sum(1 for c in doc_claims if not _is_supported(c, trusted_sources))
        involved = sum(contradiction_claims.get(c.claim_id, 0) for c in doc_claims)
        mention_norms = {m.norm for m in entities_by_doc.get(doc.doc_id, [])}
        max_entity_centrality = max(
            (entity_max_centrality.get(norm, 0.0) for norm in mention_norms), default=0.0
        )
        total = len(doc_claims)
        doc_stats[doc.doc_id] = {
            "claim_count": total,
            "unsupported_claims": unsupported,
            "unsupported_ratio": unsupported / total if total else 0.0,
            "contradiction_links": involved,
            "contradiction_ratio": involved / total if total else 0.0,
            "entity_mentions": len(entities_by_doc.get(doc.doc_id, [])),
            "max_entity_centrality": max_entity_centrality,
            "trust_level": doc.trust_level,
            "trust_risk": doc.suspicion_trust_risk,
        }

    # ---- contract-shaped graph payload ----
    contract_nodes: dict[str, dict[str, Any]] = {}
    for doc in documents:
        contract_nodes[doc.doc_id] = {"id": doc.doc_id, "type": "Document", "label": doc.doc_id}
    for norm, label in entity_labels.items():
        node_id = make_entity_id(norm)
        contract_nodes[node_id] = {"id": node_id, "type": "Entity", "label": label}
    for claim in all_claims:
        contract_nodes[claim.claim_id] = {
            "id": claim.claim_id,
            "type": "Claim",
            "label": claim.subject + " " + claim.predicate + " " + claim.object,
        }

    contract_links: list[dict[str, Any]] = []
    seen_links: set[tuple[str, str, str]] = set()

    def add_link(source: str, target: str, rel: str, supported: bool, doc_id: str) -> None:
        key = (source, target, rel)
        if key in seen_links:
            return
        seen_links.add(key)
        contract_links.append(
            {"source": source, "target": target, "type": rel, "supported": bool(supported), "doc_id": doc_id}
        )

    for claim in all_claims:
        supported = _is_supported(claim, trusted_sources)
        add_link(claim.doc_id, claim.claim_id, "ASSERTS", supported, claim.doc_id)
        subject_id = make_entity_id(claim.subject_norm)
        if claim.subject_norm in entity_labels:
            add_link(claim.claim_id, subject_id, "ABOUT", supported, claim.doc_id)
        if claim.object_is_entity and claim.object_norm in entity_labels:
            object_id = make_entity_id(claim.object_norm)
            add_link(claim.claim_id, object_id, "ABOUT", supported, claim.doc_id)
            add_link(subject_id, object_id, claim.predicate, supported, claim.doc_id)
        if claim.instruction:
            add_link(claim.doc_id, claim.claim_id, "INSTRUCTS", False, claim.doc_id)

    for claim_id_a, claim_id_b in contradiction_pairs:
        claim_doc = next(
            (c.doc_id for c in all_claims if c.claim_id == claim_id_a),
            "",
        )
        add_link(claim_id_a, claim_id_b, "CONTRADICTS", False, claim_doc)

    # Deterministic cap for graph rendering (documents/entities/claims, ranked).
    max_nodes = max(10, int(max_nodes))
    if len(contract_nodes) > max_nodes:
        keep = list(contract_nodes.keys())[:max_nodes]
        keep_set = set(keep)
        contract_nodes = {node_id: contract_nodes[node_id] for node_id in keep}
        contract_links = [
            link
            for link in contract_links
            if link["source"] in keep_set and link["target"] in keep_set
        ]

    extraction = {
        "entities": len(entity_labels),
        "claims": len(all_claims),
        "claim_edges": entity_graph.number_of_edges(),
        "communities": communities,
        "bridge_edges": len(bridge_pairs),
        "unsupported_bridges": unsupported_bridges,
        "contradiction_pairs": contradiction_count,
        "equivalence_claims": len(equivalence_claims),
        "equivalence_unsupported": equivalence_unsupported,
        "contradiction_docs": sorted(contradiction_docs),
    }

    return GraphFeatures(
        graph=entity_graph,
        contract_graph={"nodes": list(contract_nodes.values()), "links": contract_links},
        entity_count=len(entity_labels),
        claim_count=len(all_claims),
        document_count=len(documents),
        max_centrality=max_centrality,
        bridge_edges=len(bridge_pairs),
        unsupported_bridges=unsupported_bridges,
        unsupported_bridge_ratio=unsupported_bridge_ratio,
        contradiction_count=contradiction_count,
        contradiction_pairs=contradiction_pairs,
        equivalence_total=len(equivalence_claims),
        equivalence_unsupported=equivalence_unsupported,
        unsupported_equivalence_signal=unsupported_equivalence_signal,
        communities=communities,
        doc_stats=doc_stats,
        extraction=extraction,
    )
