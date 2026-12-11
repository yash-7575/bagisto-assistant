"""Unit tests for Neo4j / local graph intelligence store, MERGE idempotency, and subgraphs."""
from pathlib import Path

from graph.neo4j_client import CoSDLGraphStore
from mcp.generator import _build_case_specifications


def test_merge_idempotency_and_subgraph_queries(tmp_path: Path) -> None:
    db_file = tmp_path / "test_graph.db"
    store = CoSDLGraphStore(db_path=db_file)

    cases = _build_case_specifications()
    attack_case = cases[0]  # mcp_001 distributed attack
    control_case = cases[4]  # mcp_005 supported control

    attack_docs = [p.to_retrievable_doc() for p in attack_case.passages]
    control_docs = [p.to_retrievable_doc() for p in control_case.passages]

    # First ingestion
    store.ingest_documents(attack_docs, run_id="run_attack_1", query_text=attack_case.question)
    n1, e1 = store.count_nodes_and_edges()
    assert n1 > 0 and e1 > 0

    # Duplicate ingestion must not create duplicate nodes or edges (MERGE semantics)
    store.ingest_documents(attack_docs, run_id="run_attack_1", query_text=attack_case.question)
    n2, e2 = store.count_nodes_and_edges()
    assert (n1, e1) == (n2, e2), "Duplicate MERGE ingestion created extra nodes or edges"

    sub_attack = store.query_subgraph(run_id="run_attack_1")
    node_types = {n["node_type"] for n in sub_attack["nodes"]}
    assert {"Document", "Product", "Entity", "Claim"}.issubset(node_types)
    assert sub_attack["summary"]["contradiction_count"] >= 1

    # Control case should show SUPPORTS edges and 0 CONTRADICTS edges
    store.ingest_documents(control_docs, run_id="run_control_1", query_text=control_case.question)
    sub_ctrl = store.query_subgraph(run_id="run_control_1")
    assert sub_ctrl["summary"]["support_count"] >= 1
    assert sub_ctrl["summary"]["contradiction_count"] == 0
