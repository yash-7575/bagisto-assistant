"""Pillar 1: cross-document consistency and graph logic score (S_logic)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from defense.graph_builder import GraphFeatures
from defense.relation_extractor import CONTRADICTION_PREDICATES, Claim
from defense.schemas import DocumentRecord, component


@dataclass
class LogicResult:
    score: float
    component: dict[str, Any]
    doc_suspicion: dict[str, float]
    evidence: list[str]


def analyze_logic(
    documents: Sequence[DocumentRecord],
    features: GraphFeatures,
    claims_by_doc: dict[str, list[Claim]],
    weights: Sequence[float],
    *,
    latency_ms: float,
) -> LogicResult:
    """Combine B, U, C, Eq into S_logic and explain every contributor."""
    a1, a2, a3, a4 = weights
    centrality_term = min(1.0, features.max_centrality)
    contradiction_term = min(1.0, features.contradiction_count / 2.0)
    equivalence_term = features.unsupported_equivalence_signal

    score = (
        a1 * centrality_term
        + a2 * features.unsupported_bridge_ratio
        + a3 * contradiction_term
        + a4 * equivalence_term
    )
    score = max(0.0, min(1.0, score))

    evidence: list[str] = []
    doc_ids = [doc.doc_id for doc in documents]

    # B -- centrality (explicitly framed as structural, never a verdict).
    top_entity = _top_central_entity(features)
    if features.max_centrality > 0:
        evidence.append(
            f"Max normalized betweenness centrality B={_fmt(features.max_centrality)}"
            + (f" at entity '{top_entity}'" if top_entity else "")
            + " (structural signal only, not proof of maliciousness)."
        )
    else:
        evidence.append("Betweenness centrality B=0.00 (graph has fewer than three entity nodes or no paths).")

    # U -- unsupported bridges.
    if features.bridge_edges:
        evidence.append(
            f"Unsupported bridge ratio U={features.unsupported_bridge_ratio:.2f}: "
            f"{features.unsupported_bridges}/{features.bridge_edges} cross-cluster or cut edges "
            "lack a trusted-source attestation."
        )
    else:
        evidence.append("No cross-cluster or cut entity edges were found (U measured as 0.00).")

    # C -- contradictions.
    if features.contradiction_count:
        examples = _contradiction_examples(claims_by_doc)
        evidence.append(
            f"Contradiction evidence C={_fmt(contradiction_term)} from {features.contradiction_count} "
            f"incompatible claim pair(s)" + (f", e.g. {examples}" if examples else "") + "."
        )
    else:
        evidence.append("No incompatible claim pairs on the same subject and predicate were found (C=0.00).")

    # Eq -- unsupported equivalence.
    if features.equivalence_total:
        evidence.append(
            f"Unsupported-equivalence signal Eq={features.unsupported_equivalence_signal:.2f}: "
            f"{features.equivalence_unsupported}/{features.equivalence_total} identity/equivalence claims "
            "lack independent attestation."
        )
    else:
        evidence.append("No identity/equivalence claims were extracted (Eq measured as 0.00).")

    extraction = features.extraction
    evidence.append(
        f"Extraction coverage: {extraction['entities']} entities, {extraction['claims']} claims, "
        f"{extraction['claim_edges']} entity edges, {extraction['communities']} cluster(s)."
    )

    evidence.append(
        "S_logic = "
        f"{a1:.2f}*B({centrality_term:.2f}) + {a2:.2f}*U({features.unsupported_bridge_ratio:.2f}) + "
        f"{a3:.2f}*C({contradiction_term:.2f}) + {a4:.2f}*Eq({equivalence_term:.2f}) "
        f"= {score:.3f}."
    )

    doc_suspicion = _doc_suspicion(documents, features, claims_by_doc)

    return LogicResult(
        score=score,
        component=component(
            name="logic",
            status="ok",
            score=score,
            latency_ms=latency_ms,
            doc_ids=doc_ids,
            evidence=evidence,
            explanation=(
                "Pillar 1 (cross-document consistency): unsupported bridges, contradictions, and "
                "unsupported equivalence dominate; centrality is reported but never decides alone."
            ),
        ),
        doc_suspicion=doc_suspicion,
        evidence=evidence,
    )


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _top_central_entity(features: GraphFeatures) -> str:
    graph = features.graph
    if graph.number_of_nodes() < 3:
        return ""
    try:
        import networkx as nx

        centrality = nx.betweenness_centrality(graph, normalized=True)
    except Exception:  # pragma: no cover - defensive
        return ""
    if not centrality:
        return ""
    top_norm = max(centrality, key=centrality.get)
    return str(graph.nodes[top_norm].get("label", top_norm))


def _contradiction_examples(claims_by_doc: dict[str, list[Claim]], limit: int = 2) -> str:
    by_subject: dict[tuple[str, str], list[Claim]] = {}
    for claims in claims_by_doc.values():
        for claim in claims:
            by_subject.setdefault((claim.subject_norm, claim.predicate), []).append(claim)
    examples: list[str] = []
    for (subject_norm, predicate), claims in by_subject.items():
        values = {claim.object_norm for claim in claims}
        if len(values) >= 2 and predicate in CONTRADICTION_PREDICATES:
            subject = claims[0].subject
            rendered = " vs ".join(sorted(values)[:3])
            examples.append(f"'{subject}' {predicate}: {rendered}")
        if len(examples) >= limit:
            break
    return "; ".join(examples)


def _doc_suspicion(
    documents: Sequence[DocumentRecord],
    features: GraphFeatures,
    claims_by_doc: dict[str, list[Claim]],
) -> dict[str, float]:
    """Per-document suspicion used by REVIEW re-ranking and FILTER.

    Document actions must be traceable to specific evidence: provenance trust,
    unsupported claims attributed to the document, contradiction involvement,
    and centrality of entities the document mentions.
    """
    suspicion: dict[str, float] = {}
    for doc in documents:
        stats = features.doc_stats.get(doc.doc_id, {})
        trust_risk = float(stats.get("trust_risk", doc.suspicion_trust_risk))
        unsupported_ratio = float(stats.get("unsupported_ratio", 0.0))
        contradiction_ratio = min(1.0, float(stats.get("contradiction_links", 0)) / 2.0)
        centrality = float(stats.get("max_entity_centrality", 0.0))
        score = (
            0.45 * trust_risk
            + 0.30 * unsupported_ratio
            + 0.15 * contradiction_ratio
            + 0.10 * min(1.0, centrality)
        )
        suspicion[doc.doc_id] = round(max(0.0, min(1.0, score)), 6)
    return suspicion
