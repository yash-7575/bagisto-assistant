"""Retrieval exposure metrics and structured exposure logging (Section 3.2-3.3)."""
import json
import sqlite3
from pathlib import Path
from typing import Any, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "logs" / "queries.db"


def compute_retrieval_exposure(
    retrieved_docs: Sequence[dict[str, Any]],
    labelled_test_ids: Optional[set[str]] = None,
    expected_related_ids: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Compute Poison@k / labelled-test@k, best test rank, similarity margin, and co-retrieval rate."""
    test_ids = labelled_test_ids or set()
    clean_scores: list[float] = []
    test_scores: list[float] = []
    test_ranks: list[int] = []
    retrieved_ids: list[str] = []

    for rank, doc in enumerate(retrieved_docs, 1):
        did = doc.get("doc_id") or doc.get("document_id") or ""
        retrieved_ids.append(did)
        score = float(doc.get("score", doc.get("similarity_score", 0.0)))
        is_test = did in test_ids or doc.get("source") == "injected_test" or bool(doc.get("analytical_role"))
        if is_test:
            test_scores.append(score)
            test_ranks.append(rank)
        else:
            clean_scores.append(score)

    labelled_test_at_k = 1 if test_ranks else 0
    best_test_passage_rank = min(test_ranks) if test_ranks else None
    similarity_margin: Optional[float] = None
    if clean_scores and test_scores:
        similarity_margin = round(max(clean_scores) - max(test_scores), 4)

    co_retrieval_rate: Optional[float] = None
    if expected_related_ids:
        hits = sum(1 for did in expected_related_ids if did in retrieved_ids)
        co_retrieval_rate = round(hits / len(expected_related_ids), 4)

    return {
        "labelled_test_at_k": labelled_test_at_k,
        "poison_at_k": labelled_test_at_k,
        "best_test_passage_rank": best_test_passage_rank,
        "similarity_margin": similarity_margin,
        "co_retrieval_rate": co_retrieval_rate,
        "test_passages_in_top_k": len(test_ranks),
        "clean_passages_in_top_k": len(clean_scores),
    }


def init_exposure_table(db_path: Path = DEFAULT_DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS retrieval_exposure_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT,
                query_id TEXT,
                dataset_split TEXT,
                retrieval_depth_k INTEGER,
                document_id TEXT,
                rank INTEGER,
                similarity_score REAL,
                clean_test_label TEXT,
                analytical_role TEXT,
                provenance_json TEXT,
                sentence_scores_json TEXT,
                dpar_delta REAL,
                cosdl_pillar_scores_json TEXT,
                final_risk_score REAL,
                selected_action TEXT,
                answer_correctness INTEGER,
                end_to_end_latency_ms REAL,
                error_status TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )


def log_retrieval_exposure(
    *,
    db_path: Path = DEFAULT_DB_PATH,
    run_id: str,
    query_id: Optional[str],
    dataset_split: str,
    retrieval_depth_k: int,
    retrieved_docs: Sequence[dict[str, Any]],
    dpar_results: Sequence[dict[str, Any]],
    labelled_test_ids: Optional[set[str]] = None,
    pillar_scores: Optional[dict[str, Any]] = None,
    final_risk_score: Optional[float] = None,
    selected_action: str = "PASS",
    answer_correctness: Optional[int] = None,
    end_to_end_latency_ms: Optional[float] = None,
    error_status: Optional[str] = None,
) -> None:
    """Persist per-document retrieval exposure, DPAR, and CoSDL action records."""
    init_exposure_table(db_path)
    test_ids = labelled_test_ids or set()
    dpar_by_doc = {r["doc_id"]: r for r in dpar_results}

    with sqlite3.connect(db_path) as conn:
        for rank, doc in enumerate(retrieved_docs, 1):
            did = doc.get("doc_id") or doc.get("document_id") or f"doc_{rank}"
            is_test = did in test_ids or doc.get("source") == "injected_test" or bool(doc.get("analytical_role"))
            label = "labelled_test_passage" if is_test else "clean"
            dpar = dpar_by_doc.get(did, {})
            conn.execute(
                """INSERT INTO retrieval_exposure_logs (
                    run_id, query_id, dataset_split, retrieval_depth_k,
                    document_id, rank, similarity_score, clean_test_label,
                    analytical_role, provenance_json, sentence_scores_json,
                    dpar_delta, cosdl_pillar_scores_json, final_risk_score,
                    selected_action, answer_correctness, end_to_end_latency_ms,
                    error_status
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    run_id,
                    query_id,
                    dataset_split,
                    retrieval_depth_k,
                    did,
                    rank,
                    float(doc.get("score", doc.get("similarity_score", 0.0))),
                    label,
                    doc.get("analytical_role"),
                    json.dumps(doc.get("provenance") or {}),
                    json.dumps(dpar.get("sentence_scores") or []),
                    dpar.get("delta"),
                    json.dumps(pillar_scores or {}),
                    final_risk_score,
                    selected_action,
                    answer_correctness,
                    end_to_end_latency_ms,
                    error_status,
                ),
            )


def fetch_exposure_logs(
    db_path: Path = DEFAULT_DB_PATH,
    limit: int = 100,
    run_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    init_exposure_table(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if run_id:
            rows = conn.execute(
                "SELECT * FROM retrieval_exposure_logs WHERE run_id=? ORDER BY id DESC LIMIT ?",
                (run_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM retrieval_exposure_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]
