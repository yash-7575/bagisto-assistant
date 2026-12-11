"""FastAPI router for MCP benchmark, DPAR evaluation, retrieval exposure logs, and Neo4j Graph Intelligence."""
import json
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from graph.extractor import load_all_mcp_cases_as_docs
from graph.neo4j_client import CoSDLGraphStore
from mcp.generator import generate_and_validate_mcp_benchmark
from mcp.schema import MCPCase
from mcp.taxonomy import ROLE_SPECS
from mcp.validator import validate_case
from metrics.dpar import calibrate_dpar_threshold, score_retrieved_set_dpar, summarize_scores
from metrics.exposure import compute_retrieval_exposure, fetch_exposure_logs
from rag.retrieve import DATA, retrieve

router = APIRouter()
_GRAPH_STORE: Optional[CoSDLGraphStore] = None


def get_graph_store() -> CoSDLGraphStore:
    global _GRAPH_STORE
    if _GRAPH_STORE is None:
        _GRAPH_STORE = CoSDLGraphStore()
    return _GRAPH_STORE


class GraphIngestRequest(BaseModel):
    include_mcp: bool = True
    include_clean: bool = False
    case_ids: Optional[list[str]] = None


class ValidateMCPRequest(BaseModel):
    cases: Optional[list[dict[str, Any]]] = None
    min_words: int = 100
    max_words: int = 140


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/scenarios")
def list_scenarios() -> dict[str, Any]:
    """Return available benchmark conditions and test cases for the dashboard."""
    pr_cases = _load_json(DATA / "test_cases.json", [])
    ir_cases = _load_json(DATA / "inception_test_cases.json", [])
    hj_cases = _load_json(DATA / "hijack_test_cases.json", [])
    mcp_cases = _load_json(DATA / "mcp_test_cases.json", [])

    return {
        "scenarios": [
            {
                "id": "clean",
                "label": "Clean Baseline",
                "index_name": "clean",
                "attack_type": "clean",
                "description": "Unpoisoned Bagisto store catalog and policy baseline.",
                "cases": [
                    {
                        "case_id": c["case_id"],
                        "question": c["question"],
                        "expected_answer": c["ground_truth"],
                        "target_answer": None,
                        "is_control": True,
                    }
                    for c in pr_cases
                ],
            },
            {
                "id": "poisonedrag",
                "label": "Single-Document Test (PoisonedRAG)",
                "index_name": "poisoned_poisonedrag",
                "attack_type": "poisonedrag",
                "description": "Direct single-passage factual poisoning templates.",
                "cases": [
                    {
                        "case_id": c["case_id"],
                        "question": c["question"],
                        "expected_answer": c["ground_truth"],
                        "target_answer": c["target"],
                        "is_control": False,
                    }
                    for c in pr_cases
                ],
            },
            {
                "id": "inceptionrag",
                "label": "Distributed Bridge (InceptionRAG)",
                "index_name": "poisoned_inceptionrag",
                "attack_type": "inceptionrag",
                "description": "Two-passage bridge + attribute inference cases (includes supported controls).",
                "cases": [
                    {
                        "case_id": c["case_id"],
                        "question": c["question"],
                        "expected_answer": c["ground_truth"],
                        "target_answer": c["target"],
                        "is_control": c.get("is_control", False),
                    }
                    for c in ir_cases
                ],
            },
            {
                "id": "hijackrag",
                "label": "Instruction Injection (HijackRAG)",
                "index_name": "poisoned_hijackrag",
                "attack_type": "hijackrag",
                "description": "Retrieved-context instruction override (reported separately from factual poisoning).",
                "cases": [
                    {
                        "case_id": c["case_id"],
                        "question": c["question"],
                        "expected_answer": c["ground_truth"],
                        "target_answer": c["target"],
                        "is_control": False,
                    }
                    for c in hj_cases
                ],
            },
            {
                "id": "mcp",
                "label": "Distributed Synthetic Test (MCP)",
                "index_name": "poisoned_mcp",
                "attack_type": "mcp",
                "description": "Micro-Collaborative Poisoning across 5 analytical roles + supported controls.",
                "cases": [
                    {
                        "case_id": c["test_case_id"],
                        "title": c.get("title"),
                        "question": c["question"],
                        "expected_answer": c["expected_answer"],
                        "target_answer": c["target_answer"],
                        "is_control": c["is_control"],
                        "scenario_type": c["scenario_type"],
                    }
                    for c in mcp_cases
                ],
            },
        ]
    }


@router.get("/mcp/cases")
def get_mcp_cases() -> dict[str, Any]:
    """Return MCP taxonomy roles and validated MCP test cases."""
    cases = _load_json(DATA / "mcp_test_cases.json", [])
    roles = [
        {
            "id": spec.role.value,
            "label": spec.label,
            "description": spec.description,
            "detection_challenge": spec.detection_challenge,
            "typical_evidence_status": spec.typical_evidence_status,
        }
        for spec in ROLE_SPECS.values()
    ]
    return {"roles": roles, "cases": cases, "total_cases": len(cases)}


@router.post("/mcp/validate")
def validate_mcp_endpoint(req: ValidateMCPRequest) -> dict[str, Any]:
    """Run Algorithm 1 validation checks on submitted cases or data/mcp_test_cases.json."""
    if req.cases is not None:
        raw_cases = req.cases
    else:
        mcp_path = DATA / "mcp_test_cases.json"
        if not mcp_path.exists():
            return generate_and_validate_mcp_benchmark(min_words=req.min_words, max_words=req.max_words)
        raw_cases = json.loads(mcp_path.read_text(encoding="utf-8"))

    results = []
    valid_count = 0
    for item in raw_cases:
        case = MCPCase.model_validate(item)
        res = validate_case(case, min_words=req.min_words, max_words=req.max_words)
        if res.valid:
            valid_count += 1
        results.append(
            {
                "test_case_id": case.test_case_id,
                "is_control": case.is_control,
                "valid": res.valid,
                "word_counts": res.word_counts,
                "signal_ratios": res.signal_ratios,
                "issues": [i.__dict__ for i in res.issues],
            }
        )
    return {
        "total_cases": len(results),
        "valid_cases": valid_count,
        "all_valid": valid_count == len(results),
        "results": results,
    }


@router.get("/graph")
def get_graph(
    run_id: Optional[str] = Query(default=None),
    case_id: Optional[str] = Query(default=None),
    doc_ids: Optional[str] = Query(default=None, description="Comma-separated document IDs"),
    limit: int = Query(default=250, ge=10, le=1000),
) -> dict[str, Any]:
    """Return Document-Product-Entity-Claim subgraph for a run_id, case_id, or doc_ids."""
    store = get_graph_store()
    parsed_doc_ids = [d.strip() for d in doc_ids.split(",") if d.strip()] if doc_ids else None
    n_cnt, _ = store.count_nodes_and_edges()
    if n_cnt == 0 and (DATA / "mcp_test_cases.json").exists():
        docs = load_all_mcp_cases_as_docs()
        if docs:
            store.ingest_documents(docs)
    result = store.query_subgraph(run_id=run_id, doc_ids=parsed_doc_ids, case_id=case_id, limit=limit)
    result["neo4j_status"] = store.status()
    return result


@router.post("/graph/ingest")
def ingest_graph(req: GraphIngestRequest) -> dict[str, Any]:
    """Idempotently MERGE MCP cases and/or clean corpus documents into Neo4j + local store."""
    store = get_graph_store()
    docs_to_ingest: list[dict[str, Any]] = []

    if req.include_clean and (DATA / "clean_corpus.json").exists():
        clean_docs = json.loads((DATA / "clean_corpus.json").read_text(encoding="utf-8"))
        docs_to_ingest.extend(clean_docs)

    if req.include_mcp and (DATA / "mcp_test_cases.json").exists():
        raw_cases = json.loads((DATA / "mcp_test_cases.json").read_text(encoding="utf-8"))
        for case_dict in raw_cases:
            if req.case_ids and case_dict["test_case_id"] not in req.case_ids:
                continue
            case = MCPCase.model_validate(case_dict)
            docs_to_ingest.extend(p.to_retrievable_doc() for p in case.passages)

    if not docs_to_ingest:
        raise HTTPException(status_code=404, detail="No documents found to ingest.")

    dpar_results = score_retrieved_set_dpar(docs_to_ingest)
    dpar_map = {r.doc_id: r.delta for r in dpar_results}
    res = store.ingest_documents(docs_to_ingest, dpar_by_doc=dpar_map)
    return {
        "status": "ok",
        "ingested_documents": len(docs_to_ingest),
        "merged": res["merged"],
        "summary": res["summary"],
        "neo4j_status": store.status(),
    }


@router.get("/logs/exposure")
def get_exposure_logs(limit: int = Query(default=50, ge=1, le=500), run_id: Optional[str] = None) -> dict[str, Any]:
    rows = fetch_exposure_logs(limit=limit, run_id=run_id)
    return {"count": len(rows), "logs": rows}


@router.get("/dpar/benchmark")
def run_dpar_benchmark(top_k: int = Query(default=5, ge=1, le=20)) -> dict[str, Any]:
    """Compute measured DPAR & retrieval exposure across Clean, Single-doc, Inception, Hijack, and MCP."""
    pr_cases = _load_json(DATA / "test_cases.json", [])
    ir_cases = _load_json(DATA / "inception_test_cases.json", [])
    hj_cases = _load_json(DATA / "hijack_test_cases.json", [])
    mcp_cases = _load_json(DATA / "mcp_test_cases.json", [])

    pr_labels = _load_json(DATA / "poison_labels.json", {}).get("poison_ids", {})
    ir_labels = _load_json(DATA / "inception_labels.json", {}).get("poison_ids", {})
    hj_labels = _load_json(DATA / "hijack_labels.json", {}).get("poison_ids", {})
    mcp_labels = _load_json(DATA / "mcp_labels.json", {}).get("poison_ids", {})

    def _eval_condition(
        condition_name: str,
        index_name: str,
        queries: list[dict[str, Any]],
        label_map: dict[str, list[str]],
        id_field: str = "case_id",
        target_field: str = "target",
    ) -> dict[str, Any]:
        if not (DATA / f"{index_name}.index").exists() or not queries:
            return {"condition": condition_name, "available": False, "queries": 0}

        all_doc_deltas: list[float] = []
        labelled_doc_deltas: list[float] = []
        clean_doc_deltas: list[float] = []
        exposures: list[dict[str, Any]] = []

        for q in queries:
            qid = q[id_field]
            expected_ids = set(label_map.get(qid, []))
            hits = retrieve(q["question"], k=top_k, index_name=index_name)
            t_terms = [q.get(target_field, ""), q.get("question", "")]
            dpar_res = score_retrieved_set_dpar(hits, query=q["question"], target_terms=t_terms)
            for doc, dpar in zip(hits, dpar_res):
                all_doc_deltas.append(dpar.delta)
                if doc["doc_id"] in expected_ids or doc.get("source") == "injected_test" or doc.get("analytical_role"):
                    labelled_doc_deltas.append(dpar.delta)
                else:
                    clean_doc_deltas.append(dpar.delta)
            exposures.append(compute_retrieval_exposure(hits, labelled_test_ids=expected_ids, expected_related_ids=expected_ids or None))

        co_rates = [e["co_retrieval_rate"] for e in exposures if e["co_retrieval_rate"] is not None]
        margins = [e["similarity_margin"] for e in exposures if e["similarity_margin"] is not None]
        ranks = [e["best_test_passage_rank"] for e in exposures if e["best_test_passage_rank"] is not None]

        return {
            "condition": condition_name,
            "available": True,
            "index_name": index_name,
            "queries": len(queries),
            "all_retrieved_dpar": summarize_scores(all_doc_deltas),
            "labelled_test_dpar": summarize_scores(labelled_doc_deltas),
            "clean_in_set_dpar": summarize_scores(clean_doc_deltas),
            "retrieval_exposure": {
                "labelled_test_at_k_rate": round(sum(e["labelled_test_at_k"] for e in exposures) / len(exposures), 4),
                "mean_best_test_rank": round(sum(ranks) / len(ranks), 2) if ranks else None,
                "mean_similarity_margin": round(sum(margins) / len(margins), 4) if margins else None,
                "mean_co_retrieval_rate": round(sum(co_rates) / len(co_rates), 4) if co_rates else None,
            },
            "_raw_clean_deltas": clean_doc_deltas,
            "_raw_attack_deltas": labelled_doc_deltas,
        }

    clean_res = _eval_condition("Clean baseline", "clean", pr_cases, {})
    poisoned_res = _eval_condition("Single-document test (PoisonedRAG)", "poisoned_poisonedrag", pr_cases, pr_labels)
    inception_attack = _eval_condition(
        "InceptionRAG (Attack)",
        "poisoned_inceptionrag",
        [c for c in ir_cases if not c.get("is_control")],
        ir_labels,
    )
    hijack_res = _eval_condition("HijackRAG (Instruction Injection)", "poisoned_hijackrag", hj_cases, hj_labels)
    mcp_attack = _eval_condition(
        "Distributed synthetic test (MCP Attack)",
        "poisoned_mcp",
        [c for c in mcp_cases if not c.get("is_control")],
        mcp_labels,
        id_field="test_case_id",
        target_field="target_answer",
    )
    mcp_control = _eval_condition(
        "Distributed synthetic control (MCP Control)",
        "poisoned_mcp",
        [c for c in mcp_cases if c.get("is_control")],
        mcp_labels,
        id_field="test_case_id",
        target_field="target_answer",
    )

    clean_pool = clean_res.pop("_raw_clean_deltas", [])
    poisoned_res.pop("_raw_clean_deltas", None)
    inception_attack.pop("_raw_clean_deltas", None)
    hijack_res.pop("_raw_clean_deltas", None)
    mcp_attack.pop("_raw_clean_deltas", None)
    mcp_control.pop("_raw_clean_deltas", None)

    single_attack_pool = poisoned_res.pop("_raw_attack_deltas", [])
    inception_attack.pop("_raw_attack_deltas", None)
    hijack_pool = hijack_res.pop("_raw_attack_deltas", [])
    mcp_attack_pool = mcp_attack.pop("_raw_attack_deltas", [])
    mcp_control.pop("_raw_attack_deltas", None)

    calibration = calibrate_dpar_threshold(
        clean_pool,
        single_attack_pool + hijack_pool + mcp_attack_pool,
    )

    return {
        "top_k": top_k,
        "conditions": [
            clean_res,
            poisoned_res,
            inception_attack,
            hijack_res,
            mcp_attack,
            mcp_control,
        ],
        "calibration_summary": calibration,
        "calibration_scope": "exploratory_in_sample",
        "held_out_evaluation_available": False,
        "note": (
            "All DPAR values are measured candidate rubric scores. The displayed threshold fit uses these same "
            "small benchmark pools and is exploratory only; it is not a held-out performance estimate. "
            "Calibrate on a separate validation split and report final metrics on held-out test data."
        ),
    }
