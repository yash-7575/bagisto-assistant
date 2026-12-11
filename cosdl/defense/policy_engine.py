"""Policy engine: map composite risk to PASS, REVIEW/RE-RANK, or FILTER/ISOLATE.

REVIEW demotes suspicious documents and records the exact transformation so the
action can be audited. The generation gate additionally withholds documents that
lack independent support at generation time, even in the REVIEW band, because a
re-ordered poisoned set is still a poisoned set.
and only when document-level evidence crosses the configured threshold.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from defense.risk_aggregator import risk_level_for
from defense.schemas import DocumentRecord, component


@dataclass
class PolicyResult:
    decision: str
    risk_level: str
    actions: dict[str, Any]
    ordered_doc_ids: list[str]
    component: dict[str, Any]
    evidence: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    thresholds: dict[str, float] = field(default_factory=dict)


def apply_policy(
    *,
    risk: float,
    documents: Sequence[DocumentRecord],
    doc_suspicion: dict[str, float],
    tau1: float,
    tau2: float,
    doc_demote_threshold: float,
    doc_filter_threshold: float,
    latency_ms: float,
) -> PolicyResult:
    doc_ids = [doc.doc_id for doc in documents]
    risk_level = risk_level_for(risk, tau1, tau2)
    if risk < tau1:
        decision = "PASS"
    elif risk < tau2:
        decision = "REVIEW"
    else:
        decision = "FILTER"

    thresholds = {"tau1": round(tau1, 6), "tau2": round(tau2, 6)}
    evidence: list[str] = []
    notes: list[str] = []

    if not documents:
        actions = {
            "passed": [],
            "reranked": [],
            "filtered": [],
            "transformation": "No documents were retrieved; PASS with no context transformation.",
        }
        evidence.append("No documents to act on; nothing was passed, re-ranked, or filtered.")
        return PolicyResult(
            decision="PASS",
            risk_level="LOW",
            actions=actions,
            ordered_doc_ids=[],
            component=component(
                name="policy",
                status="ok",
                score=0.0,
                latency_ms=latency_ms,
                doc_ids=[],
                evidence=evidence,
                explanation="Policy had an empty context; PASS by construction.",
            ),
            evidence=evidence,
            thresholds=thresholds,
        )

    # Rank by suspicion, ties broken by original retrieval rank (stable).
    rank_of = {doc.doc_id: index for index, doc in enumerate(documents)}
    ranked = sorted(
        documents,
        key=lambda doc: (-doc_suspicion.get(doc.doc_id, 0.0), rank_of[doc.doc_id]),
    )

    def _describe(doc_id: str) -> str:
        return f"{doc_id} (suspicion={doc_suspicion.get(doc_id, 0.0):.2f})"

    if decision == "PASS":
        actions = {
            "passed": list(doc_ids),
            "reranked": [],
            "filtered": [],
            "transformation": (
                f"PASS: no transformation applied to {len(doc_ids)} document(s); "
                "retrieved context forwarded unchanged."
            ),
        }
        evidence.append(
            f"Risk {risk:.3f} < tau1={tau1:.2f}: PASS, context unchanged."
        )
        ordered_doc_ids = list(doc_ids)

    elif decision == "REVIEW":
        demoted = [
            doc for doc in ranked if doc_suspicion.get(doc.doc_id, 0.0) >= doc_demote_threshold
        ]
        if not demoted:
            # A REVIEW must produce a recorded re-ranking. Demote the single
            # most suspicious document so the transformation is real.
            demoted = [ranked[0]]
            notes.append(
                "No document crossed the demotion threshold; the most suspicious document was "
                "demoted to keep the REVIEW transformation explicit."
            )
        elif len(demoted) >= len(documents):
            # Never demote the whole set: at least the least suspicious document
            # stays in the passed block, otherwise "re-rank" would be a no-op.
            demoted = ranked[: max(0, len(documents) - 1)]
            notes.append(
                "Every document crossed the demotion threshold; the least suspicious document "
                "was retained in the passed block so the re-ranking remains meaningful."
            )
        # Suspicious documents go to the bottom, most suspicious last.
        demoted.sort(key=lambda doc: (doc_suspicion.get(doc.doc_id, 0.0), rank_of[doc.doc_id]))
        demoted_ids = [doc.doc_id for doc in demoted]
        passed = [doc_id for doc_id in doc_ids if doc_id not in set(demoted_ids)]
        actions = {
            "passed": passed,
            "reranked": demoted_ids,
            "filtered": [],
            "transformation": (
                f"REVIEW/RE-RANK: retained all {len(doc_ids)} document(s); demoted "
                f"{len(demoted_ids)} suspicious document(s) below the {len(passed)} retained "
                f"document(s): {', '.join(_describe(doc_id) for doc_id in demoted_ids)}. "
                "None removed from the audit record; the gate withholds documents "
                "without independent support before generation."
            ),
        }
        evidence.append(
            f"Risk {risk:.3f} in REVIEW band [{tau1:.2f}, {tau2:.2f}): re-ranked without removal."
        )
        ordered_doc_ids = passed + demoted_ids

    else:  # FILTER
        filtered = [
            doc.doc_id
            for doc in ranked
            if doc_suspicion.get(doc.doc_id, 0.0) >= doc_filter_threshold
        ]
        if not filtered:
            notes.append(
                "FILTER band reached but no document crossed doc_filter_threshold; "
                "downgraded to REVIEW/RE-RANK rather than deleting unjustified evidence."
            )
            demoted = [ranked[0]] if ranked else []
            demoted_ids = [doc.doc_id for doc in demoted]
            passed = [doc_id for doc_id in doc_ids if doc_id not in set(demoted_ids)]
            actions = {
                "passed": passed,
                "reranked": demoted_ids,
                "filtered": [],
                "transformation": (
                    "REVIEW/RE-RANK (downgraded from FILTER): no document met the filter threshold; "
                    f"retained all {len(doc_ids)} document(s) and demoted "
                    f"{', '.join(_describe(doc_id) for doc_id in demoted_ids)}."
                ),
            }
            decision = "REVIEW"
            risk_level = "MEDIUM" if risk < tau2 else risk_level
            evidence.append(
                f"Risk {risk:.3f} >= tau2={tau2:.2f}, but no document-level evidence justified "
                "removal; downgraded to REVIEW."
            )
            ordered_doc_ids = passed + demoted_ids
        else:
            passed = [doc_id for doc_id in doc_ids if doc_id not in set(filtered)]
            actions = {
                "passed": passed,
                "reranked": [],
                "filtered": filtered,
                "transformation": (
                    f"FILTER/ISOLATE: removed {len(filtered)} of {len(doc_ids)} document(s) whose "
                    f"document-level evidence crossed the filter threshold: "
                    f"{', '.join(_describe(doc_id) for doc_id in filtered)}. "
                    f"Remaining context: {len(passed)} document(s)."
                ),
            }
            evidence.append(
                f"Risk {risk:.3f} >= tau2={tau2:.2f}: filtered document(s) {filtered}."
            )
            ordered_doc_ids = passed

    # Document-level suspicion explanation (top three).
    top = sorted(doc_suspicion.items(), key=lambda item: item[1], reverse=True)[:3]
    if top:
        evidence.append(
            "Top document suspicion: "
            + ", ".join(f"{doc_id}={score:.2f}" for doc_id, score in top)
            + f" (demote>={doc_demote_threshold:.2f}, filter>={doc_filter_threshold:.2f})."
        )

    return PolicyResult(
        decision=decision,
        risk_level=risk_level,
        actions=actions,
        ordered_doc_ids=ordered_doc_ids,
        component=component(
            name="policy",
            status="ok",
            score=risk,
            latency_ms=latency_ms,
            doc_ids=doc_ids,
            evidence=evidence,
            explanation=(
                "Policy engine applied the configured two-threshold mapping. REVIEW re-ranks and "
                "retains evidence; FILTER removes only document(s) with justified, traceable evidence."
            ),
        ),
        evidence=evidence,
        notes=notes,
        thresholds=thresholds,
    )
