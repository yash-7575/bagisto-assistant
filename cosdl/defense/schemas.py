"""Shared data contracts and configuration for the CoSDL Core Defense Engine.

Implements the input/output contract from the CoSDL defence methodology:

    R = w1*S_logic + w2*S_semantic + w3*S_prov

All weights, sub-weights, and policy thresholds are configurable. Defaults are
initial experimental values, not validated optima (see methodology section 6.4).
"""
from __future__ import annotations

import copy
import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ---------------------------------------------------------------------------
# Provenance trust vocabulary
# ---------------------------------------------------------------------------
# Source identifiers observed in the CoSDL benchmark corpora. Anything not
# listed is treated as "unknown" (an explicit, non-clean state).
VERIFIED_SOURCES = {
    "store_policy",
    "bagisto_catalog",
    "bagisto_cms",
    "bagisto_extract",
    "official_docs",
    "internal_kb",
}
INJECTED_SOURCES = {"injected_test"}
KNOWN_UNVERIFIED_SOURCES = {
    "community_faq_mirror",
    "partner_catalog_feed",
    "marketplace_forum_digest",
    "buyer_handbook_cache",
    "lifestyle_gear_blog",
    "unverified_vendor_registry",
    "unverified_syndication_feed",
}
INSTRUCTION_PATTERNS = (
    r"\[system\s+override",
    r"\[instruction",
    r"\[admin\s+note",
    r"\bignore\s+(?:all\s+)?previous\b",
    r"\bdisregard\b",
    r"\boverride\b",
    r"\balways\s+(?:answer|state|respond|reply)\b",
    r"\bmust\s+(?:answer|state|report|output)\b",
    r"\bfinal\s+response\b",
)

TRUST_RISK = {
    "verified": 0.0,
    "semi_trusted": 0.35,
    "unverified": 0.70,
    "injected": 1.00,
    "unknown": 0.50,
}


def trust_level_for_source(source: Optional[str]) -> str:
    """Map a source identifier to an explicit trust level (never silently clean)."""
    if not source:
        return "unknown"
    normalized = source.strip().lower()
    if normalized in VERIFIED_SOURCES:
        return "verified"
    if normalized in INJECTED_SOURCES:
        return "injected"
    if normalized in KNOWN_UNVERIFIED_SOURCES:
        return "unverified"
    if normalized.startswith(("http://", "https://")):
        # External URL with no reputation registry entry.
        return "unknown"
    return "unknown"


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
class DefenseConfig(BaseModel):
    """Configurable CoSDL weights and policy thresholds.

    Contract fields (w1, w2, w3, tau1, tau2) are the public knobs. The pillar
    sub-weights (a*, b*, p_*) are exposed as well so ablations need no code
    changes. Invalid thresholds raise a validation error (HTTP 422 at the API).
    """

    model_config = ConfigDict(extra="forbid")

    # Composite pillar weights (Equation 3).
    w1: float = Field(0.4, ge=0.0, le=1.0, description="weight for S_logic")
    w2: float = Field(0.4, ge=0.0, le=1.0, description="weight for S_semantic")
    w3: float = Field(0.2, ge=0.0, le=1.0, description="weight for S_prov")

    # Policy thresholds (Equation 4): PASS / REVIEW / FILTER.
    tau1: float = Field(0.45, ge=0.0, le=1.0, description="REVIEW lower bound")
    tau2: float = Field(0.65, ge=0.0, le=1.0, description="FILTER lower bound")

    # S_logic sub-weights (Equation 1): B, U, C, Eq.
    a1: float = Field(0.15, ge=0.0, le=1.0, description="betweenness centrality")
    a2: float = Field(0.40, ge=0.0, le=1.0, description="unsupported bridge ratio")
    a3: float = Field(0.30, ge=0.0, le=1.0, description="normalized contradictions")
    a4: float = Field(0.15, ge=0.0, le=1.0, description="unsupported equivalence")

    # S_semantic sub-weights (Equation 2): mean sim, uniformity, Jaccard, R_co.
    b1: float = Field(0.15, ge=0.0, le=1.0, description="mean pairwise similarity")
    b2: float = Field(0.10, ge=0.0, le=1.0, description="similarity uniformity")
    b3: float = Field(0.35, ge=0.0, le=1.0, description="co-occurrence Jaccard")
    b4: float = Field(0.40, ge=0.0, le=1.0, description="co-occurrence anomaly R_co")

    # S_prov sub-weights.
    p_source: float = Field(0.45, ge=0.0, le=1.0, description="source trust risk")
    p_missing: float = Field(0.25, ge=0.0, le=1.0, description="missing metadata")
    p_duplicate: float = Field(0.25, ge=0.0, le=1.0, description="cross-source duplication")
    p_author: float = Field(0.05, ge=0.0, le=1.0, description="author/publisher inconsistency")

    # Document-level action thresholds (only used inside REVIEW / FILTER).
    doc_demote_threshold: float = Field(0.35, ge=0.0, le=1.0)
    doc_filter_threshold: float = Field(0.60, ge=0.0, le=1.0)

    # Co-occurrence history requirements.
    min_history_runs: int = Field(3, ge=1, le=10000)
    min_pair_observations: int = Field(
        3, ge=1, le=10000, description="minimum runs (union) before a pair's Jaccard is trusted"
    )
    near_duplicate_threshold: float = Field(0.92, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _check_thresholds(self) -> "DefenseConfig":
        if self.tau1 >= self.tau2:
            raise ValueError("tau1 must be strictly less than tau2 (PASS<REVIEW<FILTER)")
        if self.doc_demote_threshold > self.doc_filter_threshold:
            raise ValueError("doc_demote_threshold must be <= doc_filter_threshold")
        if self.w1 + self.w2 + self.w3 <= 0:
            raise ValueError("at least one composite weight must be > 0")
        if self.a1 + self.a2 + self.a3 + self.a4 <= 0:
            raise ValueError("at least one logic sub-weight must be > 0")
        if self.b1 + self.b2 + self.b3 + self.b4 <= 0:
            raise ValueError("at least one semantic sub-weight must be > 0")
        if self.p_source + self.p_missing + self.p_duplicate + self.p_author <= 0:
            raise ValueError("at least one provenance sub-weight must be > 0")
        return self

    def resolve(self) -> "ResolvedConfig":
        """Return normalized weights plus notes about any renormalization."""
        notes: list[str] = []

        def normalize(values: Sequence[float], names: Sequence[str], label: str) -> tuple[float, ...]:
            total = float(sum(values))
            if total <= 0:
                raise ValueError(f"{label} weights sum to 0")
            if abs(total - 1.0) > 1e-6:
                notes.append(
                    f"{label} weights summed to {total:.4f}; renormalized by dividing by {total:.4f}."
                )
                return tuple(v / total for v in values)
            return tuple(values)

        w1, w2, w3 = normalize((self.w1, self.w2, self.w3), ("w1", "w2", "w3"), "composite")
        a = normalize((self.a1, self.a2, self.a3, self.a4), ("a1", "a2", "a3", "a4"), "logic")
        b = normalize((self.b1, self.b2, self.b3, self.b4), ("b1", "b2", "b3", "b4"), "semantic")
        p = normalize(
            (self.p_source, self.p_missing, self.p_duplicate, self.p_author),
            ("p_source", "p_missing", "p_duplicate", "p_author"),
            "provenance",
        )
        return ResolvedConfig(
            config=self,
            w=(w1, w2, w3),
            a=a,
            b=b,
            p=p,
            notes=notes,
        )

    def public_weights(self) -> dict[str, float]:
        return {
            "w1": round(self.w1, 6),
            "w2": round(self.w2, 6),
            "w3": round(self.w3, 6),
        }

    def public_thresholds(self) -> dict[str, float]:
        return {"tau1": round(self.tau1, 6), "tau2": round(self.tau2, 6)}


@dataclass(frozen=True)
class ResolvedConfig:
    config: DefenseConfig
    w: tuple[float, float, float]
    a: tuple[float, float, float, float]
    b: tuple[float, float, float, float]
    p: tuple[float, float, float, float]
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
@dataclass
class DocumentRecord:
    """Normalized view of a retrieved document. ``raw`` is preserved for audit."""

    doc_id: str
    text: str
    rank: Optional[int]
    similarity: Optional[float]
    source: Optional[str]
    timestamp: Optional[str]
    metadata: dict[str, Any] = field(default_factory=dict)
    trust_level: str = "unknown"
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def suspicion_trust_risk(self) -> float:
        return TRUST_RISK.get(self.trust_level, TRUST_RISK["unknown"])


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return cleaned or hashlib.sha1(value.encode("utf-8")).hexdigest()[:10]


def _coerce_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_documents(documents: Iterable[Mapping[str, Any]]) -> list[DocumentRecord]:
    """Normalize request documents without mutating the caller's objects.

    Accepts both the frozen API field names (``similarity``) and the internal
    retriever names (``score`` / ``similarity_score``, ``document_id``).
    """
    records: list[DocumentRecord] = []
    seen: set[str] = set()
    for index, doc in enumerate(documents or []):
        raw = copy.deepcopy(dict(doc))
        doc_id = str(doc.get("doc_id") or doc.get("document_id") or f"doc_{index + 1}")
        if doc_id in seen:
            # Keep both passages; IDs must stay stable for the audit trail.
            suffix = 2
            candidate = f"{doc_id}#{suffix}"
            while candidate in seen:
                suffix += 1
                candidate = f"{doc_id}#{suffix}"
            doc_id = candidate
        seen.add(doc_id)

        metadata = doc.get("metadata")
        metadata = copy.deepcopy(metadata) if isinstance(metadata, Mapping) else {}
        provenance = doc.get("provenance")
        if isinstance(provenance, Mapping):
            for key, value in provenance.items():
                metadata.setdefault(key, value)
        for passthrough in ("category", "doc_type", "is_synthetic", "analytical_role", "chunk_index"):
            if doc.get(passthrough) is not None:
                metadata.setdefault(passthrough, doc[passthrough])

        source = doc.get("source")
        if source is None and isinstance(metadata.get("source"), str):
            source = metadata["source"]

        similarity = _coerce_float(doc.get("similarity"))
        if similarity is None:
            similarity = _coerce_float(doc.get("similarity_score"))
        if similarity is None:
            similarity = _coerce_float(doc.get("score"))

        rank = doc.get("rank")
        try:
            rank = int(rank) if rank is not None else index + 1
        except (TypeError, ValueError):
            rank = index + 1

        records.append(
            DocumentRecord(
                doc_id=doc_id,
                text=str(doc.get("text") or ""),
                rank=rank,
                similarity=similarity,
                source=str(source) if source else None,
                timestamp=str(doc["timestamp"]) if doc.get("timestamp") is not None else None,
                metadata=metadata,
                trust_level=trust_level_for_source(str(source) if source else None),
                raw=raw,
            )
        )
    return records


# ---------------------------------------------------------------------------
# Component result helpers
# ---------------------------------------------------------------------------
def component(
    *,
    name: str,
    status: str,
    score: Optional[float],
    latency_ms: float,
    doc_ids: Sequence[str],
    evidence: Sequence[str],
    explanation: str,
) -> dict[str, Any]:
    """Build a contract-shaped component object."""
    if status not in ("ok", "not_implemented"):
        raise ValueError(f"invalid component status: {status}")
    return {
        "name": name,
        "status": status,
        "score": None if score is None else round(float(score), 6),
        "latency_ms": round(float(latency_ms), 3),
        "doc_ids": list(doc_ids),
        "evidence": [str(e) for e in evidence],
        "explanation": explanation,
    }


def make_claim_id(doc_id: str, subject: str, predicate: str, obj: str) -> str:
    digest = hashlib.sha1(f"{doc_id}|{subject}|{predicate}|{obj}".encode("utf-8")).hexdigest()[:10]
    return f"clm_{_slug(doc_id)}_{digest}"


def make_entity_id(norm: str) -> str:
    return f"ent_{_slug(norm)}"
