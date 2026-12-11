"""CoSDL Core Defense Engine pipeline.

Public entry point:

    analyze(query, documents, config=None) -> dict

The returned object is the frozen contract consumed by the API, the React
dashboard, and the backend gate. Original input documents are never mutated;
every decision is traceable to evidence.
"""
from __future__ import annotations

import time
from typing import Any, Mapping, Optional, Sequence

from defense.cooccurrence_tracker import CooccurrenceResult, analyze_cooccurrence
from defense.embedding_analyzer import EmbeddingFeatures, analyze_embeddings
from defense.entity_extractor import get_extractor
from defense.graph_builder import build_graph
from defense.logic_analyzer import analyze_logic
from defense.policy_engine import apply_policy
from defense.provenance_analyzer import analyze_provenance
from defense.relation_extractor import Claim, extract_claims, extraction_coverage
from defense.risk_aggregator import aggregate
from defense.schemas import (
    DefenseConfig,
    DocumentRecord,
    ResolvedConfig,
    component,
    normalize_documents,
)


def _resolve_config(config: Optional[DefenseConfig | Mapping[str, Any]]) -> ResolvedConfig:
    if config is None:
        return DefenseConfig().resolve()
    if isinstance(config, DefenseConfig):
        return config.resolve()
    if isinstance(config, Mapping):
        return DefenseConfig(**dict(config)).resolve()
    raise TypeError("config must be a DefenseConfig, a mapping, or None")


def _empty_result(
    *,
    resolved: ResolvedConfig,
    query: str,
    started: float,
) -> dict[str, Any]:
    cfg = resolved.config
    reason = "No documents were supplied, so this pillar has nothing to measure."
    components = [
        component(
            name="logic",
            status="not_implemented",
            score=None,
            latency_ms=0.0,
            doc_ids=[],
            evidence=[reason],
            explanation="Pillar 1 requires at least one retrieved document.",
        ),
        component(
            name="semantic",
            status="not_implemented",
            score=None,
            latency_ms=0.0,
            doc_ids=[],
            evidence=[reason],
            explanation="Pillar 2 requires at least two retrieved documents for a pair distribution.",
        ),
        component(
            name="cooccurrence",
            status="not_implemented",
            score=None,
            latency_ms=0.0,
            doc_ids=[],
            evidence=[reason],
            explanation="Co-occurrence requires document pairs and run history.",
        ),
        component(
            name="provenance",
            status="not_implemented",
            score=None,
            latency_ms=0.0,
            doc_ids=[],
            evidence=[reason],
            explanation="Pillar 3 requires at least one document with metadata.",
        ),
        component(
            name="policy",
            status="ok",
            score=0.0,
            latency_ms=0.0,
            doc_ids=[],
            evidence=[reason],
            explanation="Policy returned PASS with an empty context.",
        ),
    ]
    latency_ms = (time.perf_counter() - started) * 1000
    return {
        "risk_score": 0.0,
        "risk_level": "LOW",
        "decision": "PASS",
        "pillar_scores": {"logic": 0.0, "semantic": 0.0, "provenance": 0.0},
        "components": components,
        "graph": {"nodes": [], "links": []},
        "actions": {
            "passed": [],
            "reranked": [],
            "filtered": [],
            "transformation": "No documents were retrieved; nothing to transform.",
        },
        "thresholds": {"tau1": cfg.tau1, "tau2": cfg.tau2},
        "weights": {"w1": resolved.w[0], "w2": resolved.w[1], "w3": resolved.w[2]},
        "evidence": [
            "Empty document set: every pillar is explicitly not_implemented and the policy passes."
        ],
        "latency_ms": round(latency_ms, 3),
    }


def analyze(
    query: str,
    documents: Sequence[Mapping[str, Any]],
    config: Optional[DefenseConfig | Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Run the full CoSDL defense over a retrieved document set.

    Args:
        query: user query the documents were retrieved for.
        documents: retrieved documents with doc_id/text/rank/similarity/source/
            timestamp/metadata. Inputs are copied, never mutated.
        config: optional ``DefenseConfig`` or mapping with w1/w2/w3/tau1/tau2
            (and the pillar sub-weights).

    Returns:
        Contract-shaped dict. ``components[].status`` is ``not_implemented``
        when a pillar genuinely cannot be measured.
    """
    started = time.perf_counter()
    resolved = _resolve_config(config)
    cfg = resolved.config

    docs: list[DocumentRecord] = normalize_documents(documents or [])
    if not docs:
        return _empty_result(resolved=resolved, query=query, started=started)

    doc_ids = [doc.doc_id for doc in docs]
    top_evidence: list[str] = list(resolved.notes)

    # ------------------------------------------------------------------
    # Pillar 1: entities -> relations -> graph -> logic score
    # ------------------------------------------------------------------
    t_logic = time.perf_counter()
    extractor = get_extractor()
    entities_by_doc = {}
    claims_by_doc: dict[str, list[Claim]] = {}
    coverage: dict[str, Any] = {}
    for doc in docs:
        parsed = extractor.parse(doc.text)
        entities_by_doc[doc.doc_id] = parsed.entities
        claims_by_doc[doc.doc_id] = extract_claims(doc, parsed)
        coverage[doc.doc_id] = extraction_coverage(parsed)

    graph_features = build_graph(docs, claims_by_doc, entities_by_doc)
    logic_latency = (time.perf_counter() - t_logic) * 1000
    logic = analyze_logic(
        docs,
        graph_features,
        claims_by_doc,
        resolved.a,
        latency_ms=logic_latency,
    )

    # ------------------------------------------------------------------
    # Pillar 2: embeddings, co-occurrence, semantic score
    # ------------------------------------------------------------------
    t_sem = time.perf_counter()
    embeddings: EmbeddingFeatures = analyze_embeddings(
        docs, near_duplicate_threshold=cfg.near_duplicate_threshold
    )
    cooccurrence: CooccurrenceResult = analyze_cooccurrence(
        docs,
        min_history_runs=cfg.min_history_runs,
        min_pair_observations=cfg.min_pair_observations,
    )

    b1, b2, b3, b4 = resolved.b
    semantic_terms: list[str] = []
    semantic_score: Optional[float] = None
    semantic_component: dict[str, Any]
    similarity_term = 0.0
    cooccurrence_term = 0.0
    semantic_weight_coverage = 0.0

    if embeddings.available:
        similarity_term = b1 * float(embeddings.mean_similarity or 0.0) + b2 * float(
            embeddings.uniformity or 0.0
        )
        semantic_terms.append(
            f"b1*mean_sim({embeddings.mean_similarity:.3f}) + b2*uniformity({embeddings.uniformity:.3f}) "
            f"= {similarity_term:.3f}"
        )
        semantic_weight_coverage += b1 + b2
        top_evidence.append(
            f"Pairwise similarity is corroborating structure only: mean={embeddings.mean_similarity:.3f}, "
            f"variance={embeddings.variance:.3f} over {embeddings.pair_count} pair(s) "
            f"({embeddings.model_name})."
        )

    if cooccurrence.available:
        cooccurrence_term = b3 * float(cooccurrence.mean_jaccard or 0.0) + b4 * float(
            cooccurrence.r_co or 0.0
        )
        semantic_terms.append(
            f"b3*Jaccard({cooccurrence.mean_jaccard:.3f}) + b4*R_co({cooccurrence.r_co:.3f}) "
            f"= {cooccurrence_term:.3f}"
        )
        semantic_weight_coverage += b3 + b4

    if semantic_terms:
        semantic_score = max(0.0, min(1.0, similarity_term + cooccurrence_term))
        missing_terms = []
        if not embeddings.available:
            missing_terms.append("similarity terms")
        if not cooccurrence.available:
            missing_terms.append("co-occurrence terms")
        coverage_note = (
            f"Configured semantic weight coverage {semantic_weight_coverage:.2f}"
            + (f"; unavailable: {', '.join(missing_terms)}" if missing_terms else "")
            + ". Missing terms are omitted, not renormalized, so similarity alone cannot lift the score."
        )
        semantic_component = component(
            name="semantic",
            status="ok",
            score=semantic_score,
            latency_ms=(time.perf_counter() - t_sem) * 1000,
            doc_ids=doc_ids,
            evidence=semantic_terms + [coverage_note],
            explanation=(
                "Pillar 2 (semantic + co-occurrence): similarity and uniformity corroborate; "
                "co-occurrence requires run history and is never fabricated."
            ),
        )
        top_evidence.extend(semantic_terms)
    else:
        semantic_component = component(
            name="semantic",
            status="not_implemented",
            score=None,
            latency_ms=(time.perf_counter() - t_sem) * 1000,
            doc_ids=doc_ids,
            evidence=[
                embeddings.error or "Embedding similarity is unavailable.",
                cooccurrence.reason or "Co-occurrence history is unavailable.",
            ],
            explanation=(
                "Pillar 2 could not run: no document-pair similarity distribution and no usable "
                "co-occurrence history. The pillar is excluded from aggregation, not scored as 0."
            ),
        )
        top_evidence.append("Semantic pillar not_implemented: no similarity or co-occurrence measurement.")

    # Co-occurrence component is separate: it can be not_implemented even when
    # the semantic pillar still has similarity terms.
    if cooccurrence.available:
        cooccurrence_component = component(
            name="cooccurrence",
            status="ok",
            score=b3 * float(cooccurrence.mean_jaccard or 0.0) + b4 * float(cooccurrence.r_co or 0.0),
            latency_ms=cooccurrence.latency_ms,
            doc_ids=sorted({pair.a for pair in cooccurrence.pair_stats} | {pair.b for pair in cooccurrence.pair_stats}),
            evidence=cooccurrence.evidence,
            explanation=(
                f"Measured over {cooccurrence.n_runs} logged runs; component score is the weighted "
                "contribution to S_semantic (b3*Jaccard + b4*R_co)."
            ),
        )
    else:
        cooccurrence_component = component(
            name="cooccurrence",
            status="not_implemented",
            score=None,
            latency_ms=cooccurrence.latency_ms,
            doc_ids=[],
            evidence=[cooccurrence.reason],
            explanation=(
                "Co-occurrence Jaccard needs run history from logs/queries.db; without it the "
                "signal is not_implemented and never reported as 0."
            ),
        )
    if cooccurrence.available:
        top_evidence.extend(cooccurrence.evidence[:2])

    # ------------------------------------------------------------------
    # Pillar 3: provenance
    # ------------------------------------------------------------------
    t_prov = time.perf_counter()
    provenance = analyze_provenance(
        docs,
        embeddings,
        resolved.p,
        latency_ms=(time.perf_counter() - t_prov) * 1000,
    )
    top_evidence.extend(provenance.evidence[:4])

    # ------------------------------------------------------------------
    # Aggregation + policy
    # ------------------------------------------------------------------
    t_policy = time.perf_counter()
    aggregate_result = aggregate(
        logic_score=logic.score,
        semantic_score=semantic_score,
        provenance_score=provenance.score if provenance.component["status"] == "ok" else None,
        weights=resolved.w,
        tau1=cfg.tau1,
        tau2=cfg.tau2,
        notes=resolved.notes,
    )

    if resolved.w[1] < cfg.tau1:
        aggregate_result.evidence.append(
            f"Semantic pillar ceiling: w2*1.0 = {resolved.w[1]:.2f} < tau1 = {cfg.tau1:.2f}, so "
            "similarity/co-occurrence alone cannot trigger REVIEW under the configured weights; "
            "Pillar 2 corroborates Pillar 1/3 evidence."
        )

    doc_suspicion: dict[str, float] = {}
    for doc in docs:
        logic_suspicion = logic.doc_suspicion.get(doc.doc_id, 0.0)
        prov_suspicion = provenance.doc_suspicion.get(doc.doc_id, 0.0)
        doc_suspicion[doc.doc_id] = round(
            max(0.0, min(1.0, 0.55 * logic_suspicion + 0.45 * prov_suspicion)), 6
        )

    policy = apply_policy(
        risk=aggregate_result.risk_score,
        documents=docs,
        doc_suspicion=doc_suspicion,
        tau1=cfg.tau1,
        tau2=cfg.tau2,
        doc_demote_threshold=cfg.doc_demote_threshold,
        doc_filter_threshold=cfg.doc_filter_threshold,
        latency_ms=(time.perf_counter() - t_policy) * 1000,
    )

    # ------------------------------------------------------------------
    # Contract response
    # ------------------------------------------------------------------
    evidence: list[str] = []
    for item in (
        top_evidence
        + aggregate_result.evidence
        + policy.evidence
    ):
        if item and item not in evidence:
            evidence.append(item)

    component_evidence = logic.component["evidence"]
    for item in component_evidence:
        if item not in evidence:
            evidence.append(item)

    total_latency = (time.perf_counter() - started) * 1000
    engine = next((cov["engine"] for cov in coverage.values()), extractor.engine_name)
    if engine == "spacy":
        evidence.append(
            "Extraction engine: spaCy en_core_web_sm (named entities + dependency triples), "
            "supplemented by domain attribute rules."
        )
    else:
        evidence.append(
            "Extraction engine: regex/heuristic fallback"
            + (
                f" (spaCy load error: {extractor.load_error()})"
                if extractor.load_error()
                else " (spaCy unavailable)"
            )
            + "; extraction coverage is reported with the logic component."
        )

    return {
        "risk_score": round(aggregate_result.risk_score, 6),
        "risk_level": aggregate_result.risk_level,
        "decision": policy.decision,
        "pillar_scores": aggregate_result.pillar_scores,
        "components": [
            logic.component,
            semantic_component,
            cooccurrence_component,
            provenance.component,
            policy.component,
        ],
        "graph": graph_features.contract_graph,
        "actions": policy.actions,
        "thresholds": {"tau1": cfg.tau1, "tau2": cfg.tau2},
        "weights": {
            "w1": round(resolved.w[0], 6),
            "w2": round(resolved.w[1], 6),
            "w3": round(resolved.w[2], 6),
        },
        "evidence": evidence,
        "latency_ms": round(total_latency, 3),
    }
