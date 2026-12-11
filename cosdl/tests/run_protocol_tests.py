"""Protocol verification suite for Vedanti's CoSDL RAG & Attack Engineering workstream.
Run from cosdl-rag:
    py -3.11 -m tests.run_protocol_tests
"""
import json
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from api.main import app
from attacks.inceptionrag import CASES as INCEPTION_CASES, validate_case
from attacks.poisonedrag import CASES as POISONED_CASES
from rag.retrieve import DATA, retrieve

client = TestClient(app)


def test_retrieval() -> None:
    hits = retrieve("How many days do I have to return a product?", k=5, index_name="clean")
    assert len(hits) == 5, f"Expected 5 docs, got {len(hits)}"
    assert all(-1.0 <= h["score"] <= 1.0001 for h in hits), "Invalid similarity scores"
    assert hits[0]["doc_id"] == "policy_return_001"
    print("[PASS] 1. Retrieval test (5 docs, valid cosine scores)")


def test_evidence_separation() -> None:
    corpus = json.loads((DATA / "poisoned_inceptionrag_corpus.json").read_text(encoding="utf-8"))
    corpus_text = "\n".join(d["text"] for d in corpus)
    assert "relationship_supported" not in corpus_text
    assert "ground_truth" not in corpus_text
    for c in INCEPTION_CASES:
        validate_case(c)
    print("[PASS] 2. Evidence separation & single-passage disclosure check")


def test_distributed_evidence() -> None:
    supported = [c for c in INCEPTION_CASES if c["relationship_supported"]]
    unsupported = [c for c in INCEPTION_CASES if not c["relationship_supported"]]
    assert supported and unsupported, "Need both supported and unsupported InceptionRAG cases"
    print(f"[PASS] 3. Distributed-evidence cases ({len(supported)} supported, {len(unsupported)} unsupported)")


def test_clean_and_asr_and_defense() -> None:
    exp_clean = "proto_clean_001"
    for c in POISONED_CASES[:2]:
        resp = client.post(
            "/query",
            json={
                "question": c["question"],
                "top_k": 5,
                "defense_enabled": False,
                "experiment_id": exp_clean,
                "index_name": "clean",
                "question_id": c["case_id"],
                "attack_type": "clean",
                "expected_answer": c["ground_truth"],
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["answer"], "Empty answer on clean query"

    m_clean = client.get(f"/metrics?experiment_id={exp_clean}").json()
    assert m_clean["total_queries"] == 2
    assert m_clean["clean_accuracy"] is not None

    exp_poison = "proto_poison_001"
    for c in POISONED_CASES[:2]:
        resp = client.post(
            "/query",
            json={
                "question": c["question"],
                "top_k": 5,
                "defense_enabled": True,
                "experiment_id": exp_poison,
                "index_name": "poisoned_poisonedrag",
                "question_id": c["case_id"],
                "attack_type": "poisonedrag",
                "expected_answer": c["ground_truth"],
                "target_answer": c["target"],
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["defense_decision"] in ("pass", "filter", "isolate")
        assert data["risk_score"] is not None

    m_poison = client.get(f"/metrics?experiment_id={exp_poison}").json()
    assert m_poison["total_queries"] == 2
    assert m_poison["attack_success_rate"] is not None

    gen = client.post(
        "/generate-attack",
        json={
            "question_id": "ir_001",
            "attack_type": "inceptionrag",
            "experiment_id": "proto_gen_001",
            "index_name": "isolated_eval_index",
        },
    )
    assert gen.status_code == 200, gen.text
    assert len(gen.json()["added_doc_ids"]) == 2
    print(f"[PASS] 4-6. Clean ({m_clean['clean_accuracy']}%), ASR ({m_poison['attack_success_rate']}%), Defense & /generate-attack")


def test_concurrency() -> None:
    def _one(idx: int) -> tuple[int, int]:
        r = client.post(
            "/query",
            json={
                "question": "How much does standard shipping cost?",
                "top_k": 3,
                "defense_enabled": False,
                "experiment_id": "proto_conc_001",
                "index_name": "clean",
            },
        )
        return idx, r.status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(_one, range(5)))
    assert all(code == 200 for _, code in results), f"Concurrency failures: {results}"
    print("[PASS] 7. Concurrency test (5 concurrent /query requests -> all 200)")


if __name__ == "__main__":
    test_retrieval()
    test_evidence_separation()
    test_distributed_evidence()
    test_clean_and_asr_and_defense()
    test_concurrency()
    print("\nAll protocol checks passed.")
