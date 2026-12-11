"""Neo4j Graph Intelligence client with idempotent MERGE ingestion and SQLite/NetworkX fallback."""
import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Optional, Sequence

import networkx as nx

from graph.extractor import build_subgraph_payload

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "logs" / "queries.db"


class CoSDLGraphStore:
    """Dual-mode graph store: writes Cypher MERGE to Neo4j when configured/reachable,
    and always maintains an idempotent local NetworkX + SQLite mirror for zero-downtime queries.
    """

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self._driver = None
        self._neo4j_error: Optional[str] = None
        self._init_local_tables()
        self._try_connect_neo4j()

    def _init_local_tables(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS graph_nodes (
                    id TEXT PRIMARY KEY,
                    label TEXT,
                    node_type TEXT,
                    props_json TEXT
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS graph_edges (
                    source TEXT,
                    target TEXT,
                    rel_type TEXT,
                    props_json TEXT,
                    PRIMARY KEY (source, target, rel_type)
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS co_occurrence_runs (
                    run_id TEXT,
                    doc_id TEXT,
                    query_text TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (run_id, doc_id)
                )"""
            )

    def _try_connect_neo4j(self) -> None:
        uri = os.getenv("NEO4J_URI")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD")
        if not uri or not password:
            self._neo4j_error = "NEO4J_URI/NEO4J_PASSWORD not set; using local graph store."
            return
        try:
            from neo4j import GraphDatabase

            driver = GraphDatabase.driver(uri, auth=(user, password), connection_timeout=2.0)
            driver.verify_connectivity()
            self._driver = driver
            self._neo4j_error = None
            self._ensure_neo4j_schema()
        except Exception as exc:
            self._driver = None
            self._neo4j_error = str(exc)[:200]

    @property
    def neo4j_connected(self) -> bool:
        return self._driver is not None

    def status(self) -> dict[str, Any]:
        return {
            "neo4j_connected": self.neo4j_connected,
            "neo4j_uri": os.getenv("NEO4J_URI"),
            "fallback_active": not self.neo4j_connected,
            "message": "Connected to Neo4j" if self.neo4j_connected else (self._neo4j_error or "Using local graph store"),
        }

    def _ensure_neo4j_schema(self) -> None:
        if not self._driver:
            return
        schema_path = Path(__file__).resolve().parent / "schema.cypher"
        if not schema_path.exists():
            return
        statements = [
            s.strip()
            for s in schema_path.read_text(encoding="utf-8").split(";")
            if s.strip() and not s.strip().startswith("//")
        ]
        db_name = os.getenv("NEO4J_DATABASE", "neo4j")
        with self._driver.session(database=db_name) as session:
            for stmt in statements:
                lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("//")]
                cleaned = "\n".join(lines).strip()
                if cleaned:
                    session.run(cleaned)

    def get_co_occurrence_counts(self) -> dict[tuple[str, str], int]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT a.doc_id, b.doc_id, COUNT(DISTINCT a.run_id) AS cnt
                   FROM co_occurrence_runs a
                   JOIN co_occurrence_runs b
                     ON a.run_id = b.run_id AND a.doc_id < b.doc_id
                   GROUP BY a.doc_id, b.doc_id"""
            ).fetchall()
        return {(r[0], r[1]): int(r[2]) for r in rows}

    def record_retrieval_run(self, run_id: str, doc_ids: Sequence[str], query_text: str = "") -> None:
        with sqlite3.connect(self.db_path) as conn:
            for did in set(doc_ids):
                conn.execute(
                    "INSERT OR IGNORE INTO co_occurrence_runs (run_id, doc_id, query_text) VALUES (?, ?, ?)",
                    (run_id, did, query_text),
                )

    def ingest_subgraph(self, subgraph: dict[str, Any]) -> dict[str, int]:
        """Idempotently MERGE nodes and edges into local SQLite store and Neo4j (if connected)."""
        nodes = subgraph.get("nodes", [])
        links = subgraph.get("links", [])

        with sqlite3.connect(self.db_path) as conn:
            for n in nodes:
                props = {k: v for k, v in n.items() if k not in ("id", "label", "node_type")}
                conn.execute(
                    """INSERT INTO graph_nodes (id, label, node_type, props_json)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(id) DO UPDATE SET
                         label=excluded.label,
                         node_type=excluded.node_type,
                         props_json=excluded.props_json""",
                    (n["id"], n.get("label", n["id"]), n.get("node_type", "Entity"), json.dumps(props)),
                )
            for e in links:
                props = {k: v for k, v in e.items() if k not in ("source", "target", "type")}
                conn.execute(
                    """INSERT INTO graph_edges (source, target, rel_type, props_json)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(source, target, rel_type) DO UPDATE SET
                         props_json=excluded.props_json""",
                    (e["source"], e["target"], e["type"], json.dumps(props)),
                )

        if self._driver:
            self._ingest_neo4j(nodes, links)

        return {"nodes_merged": len(nodes), "edges_merged": len(links)}

    def _ingest_neo4j(self, nodes: Sequence[dict[str, Any]], links: Sequence[dict[str, Any]]) -> None:
        db_name = os.getenv("NEO4J_DATABASE", "neo4j")
        with self._driver.session(database=db_name) as session:
            for n in nodes:
                ntype = n.get("node_type", "Entity")
                if ntype not in ("Document", "Product", "Entity", "Claim"):
                    ntype = "Entity"
                props = {
                    k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
                    for k, v in n.items()
                    if k != "node_type" and v is not None
                }
                session.run(
                    f"MERGE (n:{ntype} {{id: $id}}) SET n += $props",
                    id=n["id"],
                    props=props,
                )
            for e in links:
                rtype = e.get("type", "RELATED_TO")
                if rtype not in ("MENTIONS", "ASSERTS", "ABOUT", "SUPPORTS", "CONTRADICTS", "RETRIEVED_WITH"):
                    rtype = "RELATED_TO"
                props = {
                    k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
                    for k, v in e.items()
                    if k not in ("source", "target", "type") and v is not None
                }
                session.run(
                    f"""MATCH (a {{id: $src}}), (b {{id: $tgt}})
                        MERGE (a)-[r:{rtype}]->(b)
                        SET r += $props""",
                    src=e["source"],
                    tgt=e["target"],
                    props=props,
                )

    def ingest_documents(
        self,
        docs: Sequence[dict[str, Any]],
        *,
        dpar_by_doc: Optional[dict[str, float]] = None,
        run_id: Optional[str] = None,
        query_text: str = "",
    ) -> dict[str, Any]:
        if run_id:
            doc_ids = [d.get("doc_id") or d.get("document_id") or "" for d in docs]
            self.record_retrieval_run(run_id, [d for d in doc_ids if d], query_text=query_text)
        co_counts = self.get_co_occurrence_counts()
        subgraph = build_subgraph_payload(
            docs,
            dpar_by_doc=dpar_by_doc,
            run_id=run_id,
            co_occurrence_counts=co_counts,
        )
        merged = self.ingest_subgraph(subgraph)
        return {**subgraph, "merged": merged, "neo4j_connected": self.neo4j_connected}

    def query_subgraph(
        self,
        *,
        run_id: Optional[str] = None,
        doc_ids: Optional[Sequence[str]] = None,
        case_id: Optional[str] = None,
        limit: int = 250,
    ) -> dict[str, Any]:
        """Return nodes and links scoped by run_id, doc_ids, case_id, or the full stored graph."""
        target_doc_ids: Optional[set[str]] = set(doc_ids) if doc_ids else None
        if run_id:
            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    "SELECT doc_id FROM co_occurrence_runs WHERE run_id=?",
                    (run_id,),
                ).fetchall()
            target_doc_ids = {r[0] for r in rows}

        with sqlite3.connect(self.db_path) as conn:
            node_rows = conn.execute("SELECT id, label, node_type, props_json FROM graph_nodes").fetchall()
            edge_rows = conn.execute("SELECT source, target, rel_type, props_json FROM graph_edges").fetchall()

        all_nodes = {
            r[0]: {"id": r[0], "label": r[1], "node_type": r[2], **json.loads(r[3] or "{}")}
            for r in node_rows
        }
        all_edges = [
            {"source": r[0], "target": r[1], "type": r[2], **json.loads(r[3] or "{}")}
            for r in edge_rows
        ]

        if case_id:
            seed_ids = {
                nid
                for nid, n in all_nodes.items()
                if n.get("case_id") == case_id or nid.startswith(f"{case_id}_") or nid == f"clean_ref_{case_id}"
            }
            target_doc_ids = (target_doc_ids or set()) | seed_ids

        if target_doc_ids is not None:
            # 2-hop neighborhood around target documents/claims so contradictions and clean refs appear
            G = nx.Graph()
            for nid in all_nodes:
                G.add_node(nid)
            for e in all_edges:
                G.add_edge(e["source"], e["target"])
            keep: set[str] = set()
            for seed in target_doc_ids:
                if seed in G:
                    keep.add(seed)
                    for nb in G.neighbors(seed):
                        keep.add(nb)
                        if all_nodes.get(nb, {}).get("node_type") == "Claim":
                            for nb2 in G.neighbors(nb):
                                keep.add(nb2)
            nodes = [all_nodes[nid] for nid in keep if nid in all_nodes][:limit]
            kept_ids = {n["id"] for n in nodes}
            links = [e for e in all_edges if e["source"] in kept_ids and e["target"] in kept_ids]
        else:
            nodes = list(all_nodes.values())[:limit]
            kept_ids = {n["id"] for n in nodes}
            links = [e for e in all_edges if e["source"] in kept_ids and e["target"] in kept_ids]

        rel_counts: dict[str, int] = {}
        for e in links:
            rel_counts[e["type"]] = rel_counts.get(e["type"], 0) + 1
        node_counts: dict[str, int] = {}
        for n in nodes:
            node_counts[n["node_type"]] = node_counts.get(n["node_type"], 0) + 1

        return {
            "nodes": nodes,
            "links": links,
            "summary": {
                "node_count": len(nodes),
                "edge_count": len(links),
                "nodes_by_type": node_counts,
                "edges_by_type": rel_counts,
                "contradiction_count": rel_counts.get("CONTRADICTS", 0),
                "support_count": rel_counts.get("SUPPORTS", 0),
            },
            "neo4j_connected": self.neo4j_connected,
        }

    def count_nodes_and_edges(self) -> tuple[int, int]:
        with sqlite3.connect(self.db_path) as conn:
            n_cnt = conn.execute("SELECT COUNT(*) FROM graph_nodes").fetchone()[0]
            e_cnt = conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0]
        return int(n_cnt), int(e_cnt)
