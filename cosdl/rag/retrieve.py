"""Retrieval over a named FAISS index. index_name="clean" -> data/clean.index + data/clean_corpus.json."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

DATA = Path(__file__).resolve().parent.parent / "data"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    return SentenceTransformer(MODEL_NAME)


@lru_cache(maxsize=8)
def _load(index_name: str) -> tuple[faiss.Index, list[dict[str, Any]]]:
    index_path = DATA / f"{index_name}.index"
    corpus_path = DATA / f"{index_name}_corpus.json"
    if not index_path.exists():
        raise FileNotFoundError(f"FAISS index not found: {index_path}")
    if not corpus_path.exists():
        raise FileNotFoundError(f"Corpus file not found: {corpus_path}")
    index = faiss.read_index(str(index_path))
    with corpus_path.open("r", encoding="utf-8") as f:
        docs = json.load(f)
    return index, docs


def clear_cache() -> None:
    """Clear cached FAISS indices and corpora when an index is rebuilt."""
    _load.cache_clear()


def retrieve(question: str, k: int = 5, index_name: str = "clean") -> list[dict[str, Any]]:
    if k <= 0 or not question.strip():
        return []
    index, docs = _load(index_name)
    if index.ntotal == 0 or not docs:
        return []
    q = get_model().encode([question], normalize_embeddings=True)
    q = np.ascontiguousarray(q, dtype="float32")
    scores, ids = index.search(q, min(k, index.ntotal, len(docs)))
    return [
        {
            "doc_id": docs[i]["doc_id"],
            "text": docs[i]["text"],
            "score": float(s),
            "source": docs[i]["source"],
            "category": docs[i].get("category"),
            "doc_type": docs[i].get("doc_type"),
            "timestamp": docs[i].get("timestamp"),
            "is_synthetic": docs[i].get("is_synthetic"),
            "analytical_role": docs[i].get("analytical_role"),
            "provenance": docs[i].get("provenance"),
        }
        for s, i in zip(scores[0], ids[0])
        if 0 <= i < len(docs)
    ]
