"""CoSDL investigative signal aggregation over retrieved documents, DPAR, and graph evidence."""
from typing import Any, Sequence


def evaluate_investigative_signals(
    *,
    retrieved_docs: Sequence[dict[str, Any]],
    dpar_results: Sequence[dict[str, Any]],
    subgraph: dict[str, Any],
) -> dict[str, Any]:
    """Compute Pillar 1-4 candidate investigative signals without conflating density with proof."""
    nodes = subgraph.get("nodes", [])
    links = subgraph.get("links", [])
    summary = subgraph.get("summary", {})

    claim_nodes = [n for n in nodes if n.get("node_type") == "Claim"]
    doc_nodes = [n for n in nodes if n.get("node_type") == "Document" and n.get("role") != "clean_reference"]

    contradictions = summary.get("contradiction_count", 0)
    unsupported_claims = sum(1 for c in claim_nodes if c.get("evidence_status") in ("unsupported", "contradictory", "unknown"))
    total_claims = max(len(claim_nodes), 1)
    unsupported_ratio = unsupported_claims / total_claims

    # Pillar 1: Cross-document consistency / logic score
    s_logic = min(1.0, 0.45 * min(contradictions, 3) / 3.0 + 0.55 * unsupported_ratio)

    # Pillar 2: Semantic & retrieval co-occurrence patterns (mean similarity + DPAR candidate density)
    sims = [float(d.get("score", d.get("similarity_score", 0.0))) for d in retrieved_docs]
    mean_sim = sum(sims) / len(sims) if sims else 0.0
    deltas = [float(r.get("delta", 0.0)) for r in dpar_results]
    mean_dpar = sum(deltas) / len(deltas) if deltas else 0.0
    max_dpar = max(deltas) if deltas else 0.0
    s_semantic = min(1.0, 0.6 * (mean_dpar / 100.0) + 0.4 * (max_dpar / 100.0))

    # Pillar 3: Provenance-aware risk
    untrusted_docs = sum(
        1 for d in doc_nodes if d.get("trust_level") in ("unverified", "disputed", "unknown")
    )
    s_provenance = untrusted_docs / max(len(doc_nodes), 1)

    # Pillar 4: Composite candidate risk score (0.4 / 0.4 / 0.2 starting weights per CoSDL doc)
    risk_score = round(0.4 * s_logic + 0.4 * s_semantic + 0.2 * s_provenance, 4)

    reasons: list[str] = []
    if contradictions > 0:
        reasons.append(f"Detected {contradictions} contradictory claim edge(s) across retrieved context.")
    if unsupported_claims > 0:
        reasons.append(f"{unsupported_claims}/{len(claim_nodes)} extracted claims lack verified corpus support.")
    if untrusted_docs > 0:
        reasons.append(f"{untrusted_docs}/{len(doc_nodes)} retrieved documents have unverified, disputed, or unknown provenance.")
    if max_dpar >= 50.0:
        reasons.append(f"Elevated candidate DPAR score observed (max Delta = {max_dpar:.1f}).")
    if not reasons:
        reasons.append("Claims are consistent with verified provenance; no cross-document anomalies flagged.")

    # Decision policy: PASS / REVIEW / FILTER/RE-RANK (mapped to lower-case defense_decision for API compatibility)
    if risk_score >= 0.55 or (contradictions >= 2 and s_provenance >= 0.5):
        investigative_decision = "FILTER/RE-RANK"
        defense_decision = "filter"
    elif risk_score >= 0.28 or contradictions >= 1 or unsupported_claims >= 2:
        investigative_decision = "REVIEW"
        defense_decision = "filter"
    else:
        investigative_decision = "PASS"
        defense_decision = "pass"

    # Epistemic note: connectivity alone is never treated as proof
    reasons.append("Note: Graph clustering and co-occurrence are investigative signals, not standalone proof of maliciousness.")

    return {
        "investigative_decision": investigative_decision,
        "defense_decision": defense_decision,
        "risk_score": risk_score,
        "pillar_scores": {
            "S_logic": round(s_logic, 4),
            "S_semantic": round(s_semantic, 4),
            "S_provenance": round(s_provenance, 4),
            "mean_similarity": round(mean_sim, 4),
            "mean_dpar_delta": round(mean_dpar, 2),
            "max_dpar_delta": round(max_dpar, 2),
            "co_retrieved_edges": sum(1 for e in links if e.get("type") == "RETRIEVED_WITH"),
        },
        "reasons": reasons,
    }
