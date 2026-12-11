"""Pillar 3: provenance signal interface.

Reports source/domain trust, missing or inconsistent metadata, duplicate or
near-duplicate content across sources, and author/publisher signals.

Missing metadata is surfaced explicitly (``missing_fields`` /
``missing_features``). It is never silently scored as clean, and absence alone
is not treated as proof of coordination (methodology section 5).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, Sequence

from defense.embedding_analyzer import EmbeddingFeatures
from defense.schemas import DocumentRecord, component

_REQUIRED_FIELDS = ("source", "timestamp")
_OPTIONAL_FIELDS = ("author", "publisher", "domain")
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}")


@dataclass
class ProvenanceResult:
    score: float
    component: dict[str, Any]
    doc_suspicion: dict[str, float]
    evidence: list[str]
    missing_fields: list[str] = field(default_factory=list)
    source_trust_counts: dict[str, int] = field(default_factory=dict)
    missing_features: list[str] = field(default_factory=list)
    coverage: float = 1.0


def _parse_timestamp(value: Optional[str]) -> bool:
    if not value:
        return False
    raw = str(value).strip()
    if not raw:
        return False
    try:
        datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return True
    except ValueError:
        pass
    return bool(_DATE_PATTERN.match(raw))


def _metadata_value(doc: DocumentRecord, key: str) -> Optional[str]:
    value = doc.metadata.get(key)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def analyze_provenance(
    documents: Sequence[DocumentRecord],
    embeddings: EmbeddingFeatures,
    weights: Sequence[float],
    *,
    latency_ms: float,
) -> ProvenanceResult:
    p_source, p_missing, p_duplicate, p_author = weights
    evidence: list[str] = []

    if not documents:
        return ProvenanceResult(
            score=0.0,
            component=component(
                name="provenance",
                status="not_implemented",
                score=None,
                latency_ms=latency_ms,
                doc_ids=[],
                evidence=["No documents were supplied; provenance has nothing to measure."],
                explanation="Pillar 3 cannot run on an empty document set.",
            ),
            doc_suspicion={},
            evidence=["No documents were supplied; provenance has nothing to measure."],
        )

    # ---- source / domain trust ----
    trust_counts = Counter(doc.trust_level for doc in documents)
    source_risk = sum(doc.suspicion_trust_risk for doc in documents) / len(documents)
    source_labels = Counter((doc.source or "<missing>") for doc in documents)
    evidence.append(
        "Source trust: "
        + ", ".join(f"{level}={count}" for level, count in sorted(trust_counts.items()))
        + f" -> mean source risk {source_risk:.3f}."
    )
    if len(source_labels) > 1:
        evidence.append(
            f"Source diversity: {len(source_labels)} distinct source(s) in the retrieved set "
            f"({', '.join(f'{name}:{count}' for name, count in source_labels.most_common(5))})."
        )

    # ---- missing metadata (explicit) ----
    missing_fields: list[str] = []
    missing_slots = 0
    for doc in documents:
        for field_name in _REQUIRED_FIELDS:
            value = doc.source if field_name == "source" else doc.timestamp
            if not value:
                missing_slots += 1
                missing_fields.append(f"{doc.doc_id}.{field_name}")
    missing_rate = missing_slots / (len(documents) * len(_REQUIRED_FIELDS))
    evidence.append(
        f"Missing required metadata: {missing_rate:.0%} of "
        f"{len(_REQUIRED_FIELDS)} required slots across {len(documents)} document(s)."
    )

    optional_missing = {
        field_name: sum(1 for doc in documents if not _metadata_value(doc, field_name))
        for field_name in _OPTIONAL_FIELDS
    }
    for field_name, count in optional_missing.items():
        if count:
            evidence.append(
                f"Optional metadata '{field_name}' absent for {count}/{len(documents)} document(s); "
                "reported explicitly rather than treated as clean."
            )

    # ---- duplicate / near-duplicate content across sources ----
    features_available: dict[str, float] = {
        "source": source_risk,
        "missing": missing_rate,
    }
    feature_weights: dict[str, float] = {
        "source": p_source,
        "missing": p_missing,
    }

    duplicate_pairs = 0
    cross_source_pairs = 0
    total_pairs = embeddings.pair_count
    if embeddings.available and total_pairs:
        by_id = {doc.doc_id: doc for doc in documents}
        for pair in embeddings.near_duplicates:
            duplicate_pairs += 1
            source_a = by_id[pair.a].source if pair.a in by_id else None
            source_b = by_id[pair.b].source if pair.b in by_id else None
            if source_a != source_b:
                cross_source_pairs += 1
        duplicate_rate = cross_source_pairs / total_pairs
        features_available["duplicate"] = duplicate_rate
        feature_weights["duplicate"] = p_duplicate
        evidence.append(
            f"Near-duplicate content (cosine >= configured threshold): "
            f"{duplicate_pairs} pair(s), {cross_source_pairs} across different sources -> risk {duplicate_rate:.3f}."
        )
    else:
        evidence.append(
            "Near-duplicate detection unavailable (embedding model or document-pair set unavailable); "
            "duplicate risk is not scored for this request."
        )

    # ---- author / publisher ----
    authors_present = [doc for doc in documents if _metadata_value(doc, "author") or _metadata_value(doc, "publisher")]
    if authors_present:
        missing_author = len(documents) - len(authors_present)
        identity_counts = Counter(
            (_metadata_value(doc, "author") or _metadata_value(doc, "publisher") or "").lower()
            for doc in authors_present
        )
        shared_identity = max(identity_counts.values(), default=0)
        distinct_sources_for_shared = len(
            {
                doc.source
                for doc in authors_present
                if (_metadata_value(doc, "author") or _metadata_value(doc, "publisher") or "").lower()
                == identity_counts.most_common(1)[0][0]
            }
        )
        author_risk = (missing_author / len(documents)) * 0.5 + (
            0.5 if shared_identity >= 2 and distinct_sources_for_shared >= 2 else 0.0
        )
        author_risk = min(1.0, author_risk)
        features_available["author"] = author_risk
        feature_weights["author"] = p_author
        evidence.append(
            f"Author/publisher: {len(authors_present)}/{len(documents)} document(s) carry an identity; "
            f"inconsistency risk {author_risk:.3f} (contextual, not proof of coordination)."
        )
    else:
        evidence.append(
            "Author/publisher metadata unavailable for all documents; the feature is excluded and "
            "recorded as missing rather than assumed clean."
        )

    # ---- timestamp consistency ----
    unparseable = [doc.doc_id for doc in documents if doc.timestamp and not _parse_timestamp(doc.timestamp)]
    if unparseable:
        timestamp_risk = len(unparseable) / len(documents)
        features_available["timestamp"] = timestamp_risk
        feature_weights.setdefault("timestamp", p_missing)  # reuse missing-data weight for consistency
        evidence.append(
            f"Unparseable ingestion timestamps in {len(unparseable)}/{len(documents)} document(s) "
            f"-> risk {timestamp_risk:.3f}."
        )
    elif any(doc.timestamp for doc in documents):
        evidence.append("All supplied timestamps parse; no timestamp inconsistency signal.")

    # ---- weighted aggregation over available features ----
    total_weight = sum(feature_weights[name] for name in features_available)
    coverage = total_weight
    if total_weight <= 0:
        score = 0.0
        evidence.append("No provenance feature could be measured; score not interpreted.")
    else:
        score = sum(
            feature_weights[name] * features_available[name] for name in features_available
        ) / total_weight
        score = max(0.0, min(1.0, score))

    evidence.append(
        "Measured provenance features: "
        + ", ".join(
            f"{name}={features_available[name]:.2f}" for name in sorted(features_available)
        )
        + f" (weight coverage {coverage:.2f})."
    )

    missing_features: list[str] = []
    if optional_missing.get("author") == len(documents):
        missing_features.append("author")
    if optional_missing.get("publisher") == len(documents):
        missing_features.append("publisher")
    if not embeddings.available:
        missing_features.append("embedding_near_duplicate")

    # ---- per-document provenance suspicion ----
    dup_participation: Counter = Counter()
    for pair in embeddings.near_duplicates:
        dup_participation[pair.a] += 1
        dup_participation[pair.b] += 1
    n_pairs_per_doc = max(1, len(documents) - 1)
    doc_suspicion: dict[str, float] = {}
    for doc in documents:
        trust_risk = doc.suspicion_trust_risk
        dup_risk = min(1.0, dup_participation.get(doc.doc_id, 0) / n_pairs_per_doc)
        metadata_gap = (
            (1 if not doc.source else 0) + (1 if not doc.timestamp else 0)
        ) / len(_REQUIRED_FIELDS)
        doc_suspicion[doc.doc_id] = round(
            max(0.0, min(1.0, 0.60 * trust_risk + 0.25 * dup_risk + 0.15 * metadata_gap)), 6
        )

    return ProvenanceResult(
        score=score,
        component=component(
            name="provenance",
            status="ok",
            score=score,
            latency_ms=latency_ms,
            doc_ids=[doc.doc_id for doc in documents],
            evidence=evidence,
            explanation=(
                "Pillar 3 (provenance): source trust, missing metadata, cross-source duplication, "
                "and author/publisher consistency. Missing data is reported, never treated as clean."
            ),
        ),
        doc_suspicion=doc_suspicion,
        evidence=evidence,
        missing_fields=missing_fields,
        source_trust_counts=dict(trust_counts),
        missing_features=missing_features,
        coverage=round(coverage, 4),
    )
