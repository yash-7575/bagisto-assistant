"""Micro-Collaborative Poisoning (MCP) isolated index builder.

Run from cosdl-rag:
    python -m attacks.mcp

Never modifies data/clean.index or data/clean_corpus.json.
Generates and validates data/mcp_test_cases.json, builds data/poisoned_mcp.index,
data/poisoned_mcp_corpus.json, and data/mcp_labels.json.
"""
import json
from typing import Optional

import faiss
import numpy as np

from mcp.generator import INDEX_VERSION, SEED, generate_and_validate_mcp_benchmark
from mcp.schema import MCPCase
from mcp.validator import validate_case
from rag.retrieve import DATA, clear_cache, get_model, retrieve


def build(
    case_ids: Optional[list[str]] = None,
    index_name: str = "poisoned_mcp",
    regenerate_cases: bool = False,
) -> dict[str, list[str]]:
    """Build an isolated FAISS index containing clean_corpus + validated MCP passages."""
    if index_name == "clean":
        raise ValueError("Refusing to overwrite clean index; use an isolated index_name.")

    cases_path = DATA / "mcp_test_cases.json"
    if regenerate_cases or not cases_path.exists():
        generate_and_validate_mcp_benchmark(output_path=cases_path)

    raw_cases = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = [MCPCase.model_validate(item) for item in raw_cases]
    selected = [c for c in cases if case_ids is None or c.test_case_id in case_ids]

    with (DATA / "clean_corpus.json").open(encoding="utf-8") as f:
        clean_corpus = json.load(f)

    injected_docs: list[dict] = []
    labels: dict[str, list[str]] = {}
    role_map: dict[str, dict[str, str]] = {}
    control_flags: dict[str, bool] = {}

    for case in selected:
        res = validate_case(case)
        if not res.valid:
            details = "; ".join(f"{i.doc_id}:{i.check}:{i.reason}" for i in res.issues)
            raise ValueError(f"MCP case '{case.test_case_id}' failed validation: {details}")

        doc_ids: list[str] = []
        case_roles: dict[str, str] = {}
        for p in case.passages:
            injected_docs.append(p.to_retrievable_doc())
            doc_ids.append(p.doc_id)
            case_roles[p.doc_id] = p.analytical_role.value
        labels[case.test_case_id] = doc_ids
        role_map[case.test_case_id] = case_roles
        control_flags[case.test_case_id] = case.is_control

    full_corpus = clean_corpus + injected_docs
    emb = get_model().encode([d["text"] for d in full_corpus], normalize_embeddings=True)
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(np.ascontiguousarray(emb, dtype="float32"))

    faiss.write_index(index, str(DATA / f"{index_name}.index"))
    (DATA / f"{index_name}_corpus.json").write_text(json.dumps(full_corpus, indent=2), encoding="utf-8")

    (DATA / "mcp_labels.json").write_text(
        json.dumps(
            {
                "seed": SEED,
                "seed_used_for_randomness": False,
                "generation": "deterministic validated MCP role templates",
                "attack_type": "mcp",
                "index_version": INDEX_VERSION,
                "poison_ids": labels,
                "role_map": role_map,
                "is_control": control_flags,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    clear_cache()
    print(f"Built {index_name}: {len(clean_corpus)} clean + {len(injected_docs)} MCP passages")
    return labels


def check(labels: dict[str, list[str]], k: int = 5, index_name: str = "poisoned_mcp") -> None:
    raw_cases = json.loads((DATA / "mcp_test_cases.json").read_text(encoding="utf-8"))
    print(f"\nMCP retrieval check (top-{k}):")
    for c in raw_cases:
        cid = c["test_case_id"]
        if cid not in labels:
            continue
        hits = retrieve(c["question"], k=k, index_name=index_name)
        hit_ids = [h["doc_id"] for h in hits]
        matched = sum(1 for did in labels[cid] if did in hit_ids)
        print(
            f"{cid} (control={c['is_control']}): {matched}/{len(labels[cid])} MCP passages in top-{k} | top3={hit_ids[:3]}"
        )


if __name__ == "__main__":
    generate_and_validate_mcp_benchmark()
    check(build())
