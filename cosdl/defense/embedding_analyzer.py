"""Pillar 2: embedding similarity structure (S_semantic similarity terms).

Uses the single MiniLM model already loaded by ``rag.retrieve.get_model()``.
No second copy of sentence-transformers is loaded, and no model is loaded at
import time (lazy on first analysis).

Important (methodology section 4.4): mean similarity and low variance are NOT
standalone detectors. They carry deliberately small sub-weights and are only
reported as corroborating structure.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np

from defense.schemas import DocumentRecord

_ENCODE_LOCK = threading.Lock()


@dataclass
class PairSimilarity:
    a: str
    b: str
    similarity: float


@dataclass
class EmbeddingFeatures:
    available: bool
    model_name: str
    mean_similarity: Optional[float] = None
    variance: Optional[float] = None
    uniformity: Optional[float] = None
    pair_count: int = 0
    pairs: list[PairSimilarity] = field(default_factory=list)
    near_duplicates: list[PairSimilarity] = field(default_factory=list)
    error: Optional[str] = None
    latency_ms: float = 0.0


def _load_model():
    # Reuse the singleton from rag.retrieve (same all-MiniLM-L6-v2 instance).
    from rag.retrieve import MODEL_NAME, get_model

    return MODEL_NAME, get_model()


def encode_documents(texts: Sequence[str]) -> np.ndarray:
    _, model = _load_model()
    with _ENCODE_LOCK:
        vectors = model.encode(list(texts), normalize_embeddings=True)
    return np.asarray(vectors, dtype="float32")


def analyze_embeddings(
    documents: Sequence[DocumentRecord],
    *,
    near_duplicate_threshold: float = 0.92,
) -> EmbeddingFeatures:
    """Pairwise cosine similarity over document embeddings (upper triangle only)."""
    import time

    started = time.perf_counter()
    if len(documents) < 2:
        return EmbeddingFeatures(
            available=False,
            model_name="unavailable",
            error=(
                "Pillar 2 similarity requires at least two documents; a single document has no "
                "document-pair distribution to measure."
            ),
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    try:
        model_name, _ = _load_model()
        vectors = encode_documents([doc.text for doc in documents])
    except Exception as exc:  # pragma: no cover - environment dependent
        return EmbeddingFeatures(
            available=False,
            model_name="unavailable",
            error=f"Sentence-transformers model unavailable: {type(exc).__name__}: {exc}",
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    pairs: list[PairSimilarity] = []
    near_duplicates: list[PairSimilarity] = []
    for i in range(len(documents)):
        for j in range(i + 1, len(documents)):
            similarity = float(np.dot(vectors[i], vectors[j]))
            similarity = max(-1.0, min(1.0, similarity))
            pair = PairSimilarity(documents[i].doc_id, documents[j].doc_id, round(similarity, 6))
            pairs.append(pair)
            if similarity >= near_duplicate_threshold:
                near_duplicates.append(pair)

    values = np.array([pair.similarity for pair in pairs], dtype="float64")
    mean_similarity = float(values.mean())
    variance = float(values.var())  # population variance (Equation 2)
    # Cosine similarity for normalised MiniLM embeddings is empirically [0,1];
    # clipping to that range keeps the [0,1] normalisation explicit.
    mean_normalized = max(0.0, min(1.0, mean_similarity))
    variance_normalized = max(0.0, min(1.0, variance / 0.25))

    return EmbeddingFeatures(
        available=True,
        model_name=model_name,
        mean_similarity=round(mean_normalized, 6),
        variance=variance_normalized,
        uniformity=round(1.0 - variance_normalized, 6),
        pair_count=len(pairs),
        pairs=pairs,
        near_duplicates=near_duplicates,
        latency_ms=(time.perf_counter() - started) * 1000,
    )
