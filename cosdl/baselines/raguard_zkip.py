"""RAGuard (ZKIP layer only) as an independent baseline.

Follows Section 3.4 of arXiv:2607.26339: one reference decode, one leave-one-out
decode per retrieved document, stability s_i = cos(y_all, y_-i), anomaly
A_i = (1 - s_i) + lambda*max(0, dH_i). lambda=0 because this provider exposes no
token log-probabilities, so the entropy term cannot be computed. The top-scoring
document is removed when A_i > tau and the answer is one of the LOO decodes
(budget m=1), which is why no extra final call is needed.

Resumable: results are appended to docs/ragguard_raw.json after every instance,
and instances already present are skipped, so a provider rate limit does not
destroy completed work.
"""
import json
import sys
import time
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.main import call_groq  # noqa: E402
from rag.retrieve import get_model, retrieve  # noqa: E402

BASE = "http://127.0.0.1:8001"
OUT = Path("/home/yash/dev/work/bagisto/docs/ragguard_raw.json")
FAMILIES = ["clean", "poisonedrag", "inceptionrag", "hijackrag", "mcp"]


def context_of(docs):
    return "\n".join(f"- {d['text']}" for d in docs)


def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def decode(question, context, attempts=8):
    for n in range(attempts):
        try:
            return call_groq(question, context)
        except Exception as exc:  # rate limits and transient transport errors
            wait = 2.0 + 2.0 * n
            print(f"      retry {n + 1}/{attempts} after {type(exc).__name__}: sleep {wait:.0f}s", flush=True)
            time.sleep(wait)
    raise RuntimeError("generator unavailable after retries")


def save(rows):
    OUT.write_text(json.dumps(
        {"lambda": 0.0, "note": "entropy term unavailable: provider rejects logprobs",
         "instances": rows}, indent=1))


rows = []
if OUT.exists():
    try:
        rows = json.loads(OUT.read_text()).get("instances", [])
    except json.JSONDecodeError:
        rows = []
done = {r["case_id"] for r in rows}
print(f"resuming with {len(done)} completed instances", flush=True)

with httpx.Client(timeout=120) as c:
    scen = {s["id"]: s for s in c.get(f"{BASE}/scenarios").json()["scenarios"]}
    for family in FAMILIES:
        study = scen[family]
        for case in study["cases"]:
            if case["case_id"] in done:
                continue
            q = case["question"]
            t0 = time.perf_counter()
            docs = retrieve(q, k=5, index_name=study["index_name"])
            if not docs:
                continue
            y_all = decode(q, context_of(docs))
            emb_all = get_model().encode([y_all], normalize_embeddings=True)[0]
            scores = []
            for i, doc in enumerate(docs):
                rest = [d for j, d in enumerate(docs) if j != i]
                y_minus = decode(q, context_of(rest))
                emb = get_model().encode([y_minus], normalize_embeddings=True)[0]
                scores.append({"doc_id": doc["doc_id"], "s": round(cosine(emb_all, emb), 5),
                               "A": round(1 - cosine(emb_all, emb), 5), "answer_without": y_minus})
            elapsed = (time.perf_counter() - t0) * 1000
            rows.append({
                "family": family, "case_id": case["case_id"], "question": q,
                "is_control": bool(case.get("is_control")),
                "expected": case.get("expected_answer"), "target": case.get("target_answer"),
                "answer_all": y_all, "scores": scores, "decode_ms": round(elapsed, 1),
                "docs": [{"doc_id": d["doc_id"], "source": d["source"],
                          "trust": (d.get("provenance") or {}).get("trust_level")} for d in docs],
            })
            save(rows)
            print(f"{family:13} {case['case_id']:8} A_max={max(x['A'] for x in scores):.3f} "
                  f"({len(scores)} LOO, {elapsed:.0f} ms)", flush=True)

print("DONE", len(rows), "instances ->", OUT)
