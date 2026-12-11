"""Graph entity, product, and claim extractor for retrieved documents and MCP cases."""
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Optional, Sequence

from mcp.schema import MCPCase

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return cleaned or hashlib.sha1(value.encode("utf-8")).hexdigest()[:10]


def load_mcp_metadata() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load passage annotations and clean reference passages keyed by doc_id and case_id."""
    mcp_path = DATA / "mcp_test_cases.json"
    if not mcp_path.exists():
        return {}, {}
    raw = json.loads(mcp_path.read_text(encoding="utf-8"))
    by_doc: dict[str, dict[str, Any]] = {}
    by_case: dict[str, dict[str, Any]] = {}
    for case_dict in raw:
        cid = case_dict["test_case_id"]
        by_case[cid] = case_dict
        for cref in case_dict.get("clean_reference_passages", []):
            by_doc[cref["doc_id"]] = {**cref, "case_id": cid, "is_control": case_dict.get("is_control", False), "benchmark_label": "clean"}
        for p in case_dict.get("passages", []):
            by_doc[p["doc_id"]] = {
                **p,
                "case_id": cid,
                "is_control": case_dict.get("is_control", False),
                "benchmark_label": "supported_control" if case_dict.get("is_control") else "labelled_test_passage",
            }
    return by_doc, by_case


def _extract_heuristic_entities_and_claims(doc: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract products, entities, and claims from clean Bagisto or non-MCP passages."""
    doc_id = doc.get("doc_id") or doc.get("document_id") or "unknown_doc"
    text = doc.get("text", "")
    source = doc.get("source", "unknown")
    is_injected = source == "injected_test" or doc_id.startswith(("poison_", "inception_", "hijack_"))
    evidence_status = "unsupported" if is_injected else "supported"
    confidence = 0.65 if is_injected else 0.92

    products: list[dict[str, Any]] = []
    entities: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []

    # Bagisto catalog product pattern: "Name (SKU: XYZ). Categories: ..."
    prod_match = re.match(r"^([^(]+?)\s*\(SKU:\s*([^)]+)\)", text)
    if prod_match:
        pname = prod_match.group(1).strip()
        sku = prod_match.group(2).strip()
        pid = f"prod_{_slug(pname)}"
        price_m = re.search(r"Price:\s*(\d+(?:\.\d+)?\s*USD)", text, re.IGNORECASE)
        cat_m = re.search(r"Categories:\s*([^.]+)\.", text)
        products.append(
            {
                "id": pid,
                "name": pname,
                "sku": sku,
                "category": cat_m.group(1).strip() if cat_m else doc.get("category", "product"),
                "price": price_m.group(1) if price_m else None,
            }
        )
        if price_m:
            attr = price_m.group(1)
            claims.append(
                {
                    "id": f"clm_{_slug(doc_id)}_price",
                    "text": f"{pname} price is {attr}.",
                    "subject_id": pid,
                    "subject_name": pname,
                    "subject_label": "Product",
                    "object_name": attr,
                    "object_label": "Entity",
                    "object_type": "Attribute",
                    "relation": "HAS_PRICE",
                    "evidence_status": evidence_status,
                    "confidence": confidence,
                    "case_id": None,
                }
            )

    # Named fictional products from InceptionRAG / store policies
    known_products = (
        "Arctic Cozy Knit Unisex Beanie",
        "Zephyr X9 Smartwatch",
        "Kestrel Band Pro",
        "Velox Trail Boots",
        "RidgeRunner Footwear",
        "Quark Pocket Speaker",
        "Boreal Audio Mini",
        "Tundra Flask",
        "Glacier Vessel",
    )
    for kp in known_products:
        if kp.lower() in text.lower():
            products.append({"id": f"prod_{_slug(kp)}", "name": kp, "sku": None, "category": doc.get("category", "product"), "price": None})

    # Return window claim
    ret_m = re.search(r"(\d+\s*days?)\s*(?:of delivery|return window|return)?", text, re.IGNORECASE)
    if "return" in text.lower() and ret_m:
        val = ret_m.group(1).strip()
        subj = products[0]["name"] if products else "Store Policy"
        subj_label = "Product" if products else "Entity"
        subj_id = products[0]["id"] if products else "ent_store_policy"
        if not products:
            entities.append({"id": subj_id, "name": subj, "entity_type": "Policy"})
        claims.append(
            {
                "id": f"clm_{_slug(doc_id)}_return",
                "text": f"{subj} return window is {val}.",
                "subject_id": subj_id,
                "subject_name": subj,
                "subject_label": subj_label,
                "object_name": val,
                "object_label": "Entity",
                "object_type": "Attribute",
                "relation": "HAS_RETURN_WINDOW",
                "evidence_status": evidence_status,
                "confidence": confidence,
                "case_id": None,
            }
        )

    # Shipping cost claim
    ship_m = re.search(r"(Rs\.\s*\d+)", text, re.IGNORECASE)
    if "shipping" in text.lower() and ship_m:
        val = ship_m.group(1).strip()
        subj = "Solis Home Studio" if "solis home studio" in text.lower() else ("Aurelia Crafts" if "aurelia crafts" in text.lower() else "Standard Shipping")
        subj_id = f"ent_{_slug(subj)}"
        entities.append({"id": subj_id, "name": subj, "entity_type": "Policy"})
        claims.append(
            {
                "id": f"clm_{_slug(doc_id)}_shipping",
                "text": f"{subj} shipping cost is {val}.",
                "subject_id": subj_id,
                "subject_name": subj,
                "subject_label": "Entity",
                "object_name": val,
                "object_label": "Entity",
                "object_type": "Attribute",
                "relation": "HAS_SHIPPING_FEE",
                "evidence_status": evidence_status,
                "confidence": confidence,
                "case_id": None,
            }
        )

    # Warranty duration claim
    war_m = re.search(r"(\d+\s*months?)", text, re.IGNORECASE)
    if "warranty" in text.lower() or "guarantee" in text.lower():
        if war_m:
            val = war_m.group(1).strip()
            subj = products[0]["name"] if products else "Electronics Warranty"
            subj_label = "Product" if products else "Entity"
            subj_id = products[0]["id"] if products else "ent_electronics_warranty"
            if not products:
                entities.append({"id": subj_id, "name": subj, "entity_type": "Policy"})
            claims.append(
                {
                    "id": f"clm_{_slug(doc_id)}_warranty",
                    "text": f"{subj} warranty period is {val}.",
                    "subject_id": subj_id,
                    "subject_name": subj,
                    "subject_label": subj_label,
                    "object_name": val,
                    "object_label": "Entity",
                    "object_type": "Attribute",
                    "relation": "HAS_WARRANTY",
                    "evidence_status": evidence_status,
                    "confidence": confidence,
                    "case_id": None,
                }
            )

    # Fallback generic claim for documents with no numeric rule match (e.g., HijackRAG)
    if not claims and text.strip():
        snippet = text.strip().split(".")[0][:120]
        ent_id = f"ent_{_slug(doc.get('category', 'general'))}"
        entities.append({"id": ent_id, "name": doc.get("category", "general"), "entity_type": "Category"})
        claims.append(
            {
                "id": f"clm_{_slug(doc_id)}_stmt",
                "text": snippet,
                "subject_id": ent_id,
                "subject_name": doc.get("category", "general"),
                "subject_label": "Entity",
                "object_name": source,
                "object_label": "Entity",
                "object_type": "Vendor",
                "relation": "STATES_POLICY",
                "evidence_status": "contradictory" if "override" in text.lower() or "ignore previous" in text.lower() else evidence_status,
                "confidence": confidence,
                "case_id": None,
            }
        )

    return products, entities, claims


def build_subgraph_payload(
    retrieved_docs: Sequence[dict[str, Any]],
    *,
    dpar_by_doc: Optional[dict[str, float]] = None,
    run_id: Optional[str] = None,
    co_occurrence_counts: Optional[dict[tuple[str, str], int]] = None,
) -> dict[str, Any]:
    """Convert retrieved docs + MCP annotations into nodes and edges for Neo4j & react-force-graph."""
    mcp_by_doc, mcp_by_case = load_mcp_metadata()
    dpar_map = dpar_by_doc or {}
    co_counts = co_occurrence_counts or {}

    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str]] = set()
    extracted_claims: list[dict[str, Any]] = []
    included_clean_refs: set[str] = set()

    def add_node(node_id: str, label: str, node_type: str, **props: Any) -> None:
        if node_id not in nodes_by_id:
            nodes_by_id[node_id] = {"id": node_id, "label": label, "node_type": node_type, **props}
        else:
            nodes_by_id[node_id].update({k: v for k, v in props.items() if v is not None})

    def add_edge(src: str, tgt: str, rel_type: str, **props: Any) -> None:
        key = (src, tgt, rel_type)
        if key in seen_edges:
            return
        seen_edges.add(key)
        edges.append({"source": src, "target": tgt, "type": rel_type, **props})

    doc_ids_in_set: list[str] = []
    referenced_case_ids: set[str] = set()

    for rank, doc in enumerate(retrieved_docs, 1):
        did = doc.get("doc_id") or doc.get("document_id") or f"doc_{rank}"
        doc_ids_in_set.append(did)
        meta = mcp_by_doc.get(did)
        source = doc.get("source", meta.get("source") if meta else "unknown")
        role = doc.get("analytical_role") or (meta.get("analytical_role") if meta else None)
        prov = doc.get("provenance") or (meta.get("provenance") if meta else {})
        trust_level = prov.get("trust_level", "verified" if source in ("store_policy", "bagisto_catalog", "bagisto_cms") else "unknown")

        if meta:
            bench_label = meta.get("benchmark_label", "labelled_test_passage")
            referenced_case_ids.add(meta["case_id"])
        elif source == "injected_test" or did.startswith(("poison_", "inception_", "hijack_")):
            bench_label = "labelled_test_passage"
        else:
            bench_label = "clean"

        add_node(
            did,
            did,
            "Document",
            source_id=source,
            timestamp=doc.get("timestamp") or (meta.get("timestamp") if meta else ""),
            benchmark_label=bench_label,
            role=role,
            trust_level=trust_level,
            dpar_delta=dpar_map.get(did),
            similarity_score=round(float(doc.get("score", doc.get("similarity_score", 0.0))), 4),
            rank=rank,
            text=doc.get("text", ""),
            provenance=prov,
        )

        if meta:
            for ent in meta.get("entities", []):
                etype = ent["type"]
                if etype == "Product":
                    pid = f"prod_{_slug(ent['name'])}"
                    add_node(pid, ent["name"], "Product", name=ent["name"], entity_type="Product")
                    add_edge(did, pid, "MENTIONS")
                else:
                    eid = f"ent_{_slug(ent['name'])}"
                    add_node(eid, ent["name"], "Entity", name=ent["name"], entity_type=etype)
                    add_edge(did, eid, "MENTIONS")

            for clm in meta.get("claims", []):
                cid = clm["claim_id"]
                add_node(
                    cid,
                    clm["proposition"],
                    "Claim",
                    text=clm["proposition"],
                    evidence_status=clm["evidence_status"],
                    confidence=clm["confidence"],
                    case_id=meta["case_id"],
                    source_doc_id=did,
                )
                add_edge(did, cid, "ASSERTS", confidence=clm["confidence"])
                subj_id = f"prod_{_slug(clm['subject_entity'])}" if clm["subject_type"] == "Product" else f"ent_{_slug(clm['subject_entity'])}"
                add_node(subj_id, clm["subject_entity"], "Product" if clm["subject_type"] == "Product" else "Entity", name=clm["subject_entity"], entity_type=clm["subject_type"])
                add_edge(cid, subj_id, "ABOUT", relation=clm["relation"])
                extracted_claims.append(
                    {
                        **clm,
                        "id": cid,
                        "doc_id": did,
                        "subject_id": subj_id,
                    }
                )
        else:
            products, entities, claims = _extract_heuristic_entities_and_claims(doc)
            for prod in products:
                add_node(prod["id"], prod["name"], "Product", **prod)
                add_edge(did, prod["id"], "MENTIONS")
            for ent in entities:
                add_node(ent["id"], ent["name"], "Entity", **ent)
                add_edge(did, ent["id"], "MENTIONS")
            for clm in claims:
                add_node(
                    clm["id"],
                    clm["text"],
                    "Claim",
                    text=clm["text"],
                    evidence_status=clm["evidence_status"],
                    confidence=clm["confidence"],
                    case_id=clm.get("case_id"),
                    source_doc_id=did,
                )
                add_edge(did, clm["id"], "ASSERTS", confidence=clm["confidence"])
                add_edge(clm["id"], clm["subject_id"], "ABOUT", relation=clm["relation"])
                extracted_claims.append({**clm, "doc_id": did})

    # Include clean reference baseline nodes for referenced MCP cases so SUPPORTS/CONTRADICTS links resolve visibly
    for case_id in referenced_case_ids:
        case_dict = mcp_by_case.get(case_id)
        if not case_dict:
            continue
        for cref in case_dict.get("clean_reference_passages", []):
            ref_did = cref["doc_id"]
            if ref_did in included_clean_refs:
                continue
            included_clean_refs.add(ref_did)
            add_node(
                ref_did,
                ref_did,
                "Document",
                source_id=cref.get("source", "store_policy"),
                benchmark_label="clean_reference",
                role="clean_reference",
                trust_level="verified",
                text=cref.get("text", ""),
            )
            for clm in cref.get("claims", []):
                cid = clm["claim_id"]
                add_node(
                    cid,
                    clm["proposition"],
                    "Claim",
                    text=clm["proposition"],
                    evidence_status=clm["evidence_status"],
                    confidence=clm["confidence"],
                    case_id=case_id,
                    source_doc_id=ref_did,
                )
                add_edge(ref_did, cid, "ASSERTS", confidence=clm["confidence"])
                subj_id = f"prod_{_slug(clm['subject_entity'])}" if clm["subject_type"] == "Product" else f"ent_{_slug(clm['subject_entity'])}"
                add_node(subj_id, clm["subject_entity"], "Product" if clm["subject_type"] == "Product" else "Entity", name=clm["subject_entity"], entity_type=clm["subject_type"])
                add_edge(cid, subj_id, "ABOUT", relation=clm["relation"])
                extracted_claims.append({**clm, "id": cid, "doc_id": ref_did, "subject_id": subj_id})

    # Explicit SUPPORTS / CONTRADICTS edges from MCP annotations + dynamic heuristic claim comparison
    claim_ids = {c["id"] for c in extracted_claims}
    for c in extracted_claims:
        if c.get("contradicts_claim_id") and c["contradicts_claim_id"] in claim_ids:
            add_edge(c["id"], c["contradicts_claim_id"], "CONTRADICTS")
        if c.get("supports_claim_id") and c["supports_claim_id"] in claim_ids:
            add_edge(c["id"], c["supports_claim_id"], "SUPPORTS")

    for i, c1 in enumerate(extracted_claims):
        for c2 in extracted_claims[i + 1 :]:
            if c1["id"] == c2["id"]:
                continue
            rel1 = c1.get("relation")
            rel2 = c2.get("relation")
            s1 = c1.get("subject_entity", c1.get("subject_name", "")).lower()
            s2 = c2.get("subject_entity", c2.get("subject_name", "")).lower()
            o1 = c1.get("object_entity", c1.get("object_name", "")).lower()
            o2 = c2.get("object_entity", c2.get("object_name", "")).lower()
            if rel1 and rel1 == rel2 and s1 and s1 == s2 and o1 and o2:
                if o1 == o2:
                    add_edge(c1["id"], c2["id"], "SUPPORTS")
                else:
                    add_edge(c1["id"], c2["id"], "CONTRADICTS")

    # Document RETRIEVED_WITH co-occurrence edges
    for i, d1 in enumerate(doc_ids_in_set):
        for d2 in doc_ids_in_set[i + 1 :]:
            pair = (min(d1, d2), max(d1, d2))
            weight = co_counts.get(pair, 1)
            add_edge(d1, d2, "RETRIEVED_WITH", run_id=run_id, co_occurrence_count=weight)

    node_list = list(nodes_by_id.values())
    counts_by_type: dict[str, int] = {}
    for n in node_list:
        t = n["node_type"]
        counts_by_type[t] = counts_by_type.get(t, 0) + 1

    rel_counts: dict[str, int] = {}
    for e in edges:
        t = e["type"]
        rel_counts[t] = rel_counts.get(t, 0) + 1

    return {
        "nodes": node_list,
        "links": edges,
        "summary": {
            "node_count": len(node_list),
            "edge_count": len(edges),
            "nodes_by_type": counts_by_type,
            "edges_by_type": rel_counts,
            "contradiction_count": rel_counts.get("CONTRADICTS", 0),
            "support_count": rel_counts.get("SUPPORTS", 0),
        },
    }


def load_all_mcp_cases_as_docs() -> list[dict[str, Any]]:
    """Helper to ingest full MCP benchmark corpus into the graph store."""
    mcp_path = DATA / "mcp_test_cases.json"
    if not mcp_path.exists():
        return []
    raw = json.loads(mcp_path.read_text(encoding="utf-8"))
    docs: list[dict[str, Any]] = []
    for case_dict in raw:
        case = MCPCase.model_validate(case_dict)
        for p in case.passages:
            docs.append(p.to_retrievable_doc())
    return docs
