import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent
CORPUS_PATH = BASE_DIR / "data" / "clean_corpus.json"
INDEX_PATH = BASE_DIR / "data" / "clean.index"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def build_index(
    corpus_path: Path = CORPUS_PATH,
    index_path: Path = INDEX_PATH,
    model_name: str = MODEL_NAME,
) -> faiss.Index:
    """Load corpus documents, embed their text, and save a cosine-similarity FAISS index."""
    with corpus_path.open("r", encoding="utf-8") as file:
        documents = json.load(file)

    texts = [doc["text"] for doc in documents]
    if not texts:
        raise ValueError(f"No documents found in {corpus_path}")

    model = SentenceTransformer(model_name)
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    embeddings = np.ascontiguousarray(embeddings, dtype=np.float32)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    index_path.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(index_path))
    return index


if __name__ == "__main__":
    built_index = build_index()
    print(f"Saved FAISS index with {built_index.ntotal} vectors to {INDEX_PATH}")
